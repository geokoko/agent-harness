"""Run a fixed sequence as one Inspect task. One sample means at most one native CLI invocation."""

from dataclasses import replace
from decimal import Decimal
import json
import math
from pathlib import Path

from anyio import to_thread
from inspect_ai import Task, eval as inspect_eval
from inspect_ai.dataset import Sample
from inspect_ai.log import read_eval_log
from inspect_ai.solver import Generate, Solver, TaskState, solver

from evals.suite.clients import verify_delivery
from evals.suite.scorers import outcome
from evals.suite.solvers import record_output
from evals.suite.trials import Options, trial
from evals.suite.workspace import cases, digest, fingerprint
from .design import arm, authorize, calibration_variant, case_timeout, key


class Survey:
    def __init__(self, plan, browser_mcp=None):
        authorize(plan)
        if bool(browser_mcp) != plan["browser_bridge"]:
            raise ValueError("Browser configuration does not match plan")
        self.plan = plan
        self.browser_mcp = browser_mcp
        self.by_id = {s["sample"]: s for s in plan["sequence"]}
        if len(self.by_id) != len(plan["sequence"]):
            raise ValueError("Duplicate sample ID")
        suites = {c["case"].split("/")[0] for c in plan["sequence"]}
        self.items = {key(c): c for suite in suites for c in cases(suite)}
        self.seen = set()
        self.spent = Decimal(0)
        self.halt = None

    def request(self, cell):
        return self.plan["questions"][cell["case"]][cell["style"]]

    def execute(self, sample):
        plan, cell = self.plan, self.by_id[sample]
        if sample in self.seen:
            raise RuntimeError(f"Refusing a second execution of {sample}")
        self.seen.add(sample)
        if self.halt:
            return dict(skipped=True, error=self.halt, passed=None, client=plan["client"],
                        prompt=self.request(cell), response_text="", reported_model=None, actions=[],
                        checks={}, changed=[], artifacts={}, test_output={})
        options = Options(
            client=plan["client"] if plan["live"] else "stub", as_client=plan["client"],
            live=plan["live"], arm=arm(plan, cell["profile"]), variant=calibration_variant(plan, cell),
            agreements=plan.get("agreements", {}).get(cell["profile"], {}).get("text"),
            client_model=plan["model"], effort=plan["effort"], max_cost_usd=plan["max_cost_usd"] or 1,
            timeout=case_timeout(plan, cell), browser_mcp=self.browser_mcp,
        )
        # The plan's copy of the sentence is what its fingerprint covers.
        sentence = self.plan["sentences"][cell["case"].split("/")[0]] if cell["profile"] == "sentence" else ""
        item = replace(self.items[cell["case"]], prompt=self.request(cell), sentence=sentence)
        row = trial(item, options)
        if plan["live"]:
            if row["error"] and not row.get("delivery_issue"):
                self.halt = f"Client or infrastructure failure in {sample}"
            elif row.get("delivery_issue", "").startswith(("Incomplete", "No registered", "No evidence of supplied")):
                self.halt = f"Instruction registration failed in {sample}"
            if plan["client"] == "claude":
                cost = row["cost_usd"]
                valid_cost = cost is not None and math.isfinite(cost) and cost >= 0
                if valid_cost:
                    self.spent += Decimal(str(cost))
                if not self.halt:
                    if not valid_cost:
                        self.halt = f"Missing cost in {sample}"
                    elif self.spent + Decimal(str(plan["max_cost_usd"])) > Decimal(str(plan["budget_usd"])):
                        self.halt = f"Insufficient remaining estimated budget after {sample}"
        return row


def evaluate(plan, directory, browser_mcp=None):
    survey = Survey(plan, browser_mcp)
    study_id = fingerprint(plan)
    sources = {p.name: digest(p.read_bytes()) for p in Path(__file__).parent.glob("*.py")}
    samples = [Sample(id=s["sample"], input=survey.request(s), metadata={"condition": s})
               for s in plan["sequence"]]

    @solver(name="survey_trial")
    def survey_trial() -> Solver:
        async def solve(state: TaskState, generate: Generate) -> TaskState:
            row = await to_thread.run_sync(survey.execute, state.sample_id)
            return record_output(state, row)
        return solve

    task = Task(name="harness_survey", dataset=samples, solver=survey_trial(), scorer=outcome(),
                model="mockllm/model", max_samples=1, epochs=1,
                metadata={"study": study_id, "survey_code": fingerprint(sources)})
    logs = inspect_eval(task, model="mockllm/model", display="none", ctl_server=False, epochs=1,
                        sample_shuffle=False, retry_on_error=0, max_samples=1, fail_on_error=True,
                        log_dir=str(directory), log_format="eval", log_buffer=1)
    if len(logs) != 1 or logs[0].status != "success":
        raise RuntimeError(f"Inspect did not complete. Keep the partial evidence in {directory}")
    return Path(logs[0].location)


def read_survey(directory):
    """Rebuild reports from private evidence without launching a client or reading live fixtures."""
    plan = json.loads((directory / "plan.json").read_text())
    files = list(directory.glob("*.eval"))
    if len(files) != 1:
        raise ValueError("Expected one Inspect survey log in the study directory")
    log = read_eval_log(str(files[0]))
    metadata = log.eval.metadata or {}
    if metadata.get("study") != fingerprint(plan) or plan.get("schema") != 1:
        raise ValueError("The Inspect log and plan do not match")
    expected = {s["sample"]: s for s in plan["sequence"]}
    rows = {}
    for sample in log.samples or []:
        if sample.id not in expected or sample.id in rows or sample.epoch != 1:
            raise ValueError(f"Unexpected or duplicate Inspect sample {sample.id}")
        if sample.metadata.get("condition") != expected[sample.id]:
            raise ValueError(f"Changed survey condition for {sample.id}")
        row = sample.metadata.get("harness")
        if sample.error or not row:
            rows[sample.id] = dict(skipped=True, error="Incomplete Inspect sample")
        else:
            rows[sample.id] = verify_delivery(row)
    if not rows:
        raise ValueError("No readable survey samples")
    return plan, rows, dict(log=files[0].name, status=log.status, survey_code=metadata["survey_code"])
