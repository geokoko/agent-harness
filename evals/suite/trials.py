"""Run one case and retain the evidence needed to compare matched trials."""

from dataclasses import asdict, dataclass
import platform
import subprocess

from .clients import run_client, verify_delivery
from .grading import ClientRunResult, grade, simulate
from .workspace import ARMS, CLIENTS, EVALS, ROOT, digest, fingerprint, git, workspace


@dataclass(frozen=True)
class Options:
    client: str = "stub"
    arm: str = "candidate"
    variant: str = "good"
    as_client: str = "claude"
    live: bool = False
    client_model: str | None = None
    effort: str | None = None
    max_cost_usd: float = 1.0
    timeout: int = 180
    sandbox: str = "local"
    browser_mcp: str | None = None
    agreements: str | None = None  # A version of shared/AGENTS.md to supply instead, agreements arm only.

    def __post_init__(self):
        if self.client not in (*CLIENTS, "stub") or self.as_client not in CLIENTS:
            raise ValueError("Unknown client")
        if self.arm not in ARMS or self.variant not in ("good", "bad"):
            raise ValueError("Invalid arm or calibration variant")
        if self.agreements is not None and (self.arm != "agreements" or not self.agreements.strip()):
            raise ValueError("Agreements text replaces shared/AGENTS.md in the agreements arm only")
        if self.sandbox not in ("local", "docker"):
            raise ValueError("Unknown grading sandbox")
        if self.client != "stub" and self.live is not True:
            raise ValueError("A native run requires -T live=true and an authorized budget")
        if self.client == "stub" and self.live:
            raise ValueError("Choose a native client for a live run")
        if self.client != "stub" and self.variant != "good":
            raise ValueError("The calibration variant applies only to the stub")

    @property
    def provider(self):
        return self.as_client if self.client == "stub" else self.client


def runner_identity(case):
    paths = [*sorted((EVALS / "suite").glob("*.py")), *sorted((EVALS / "suite").glob("*.sh")),
             EVALS / "requirements.txt",
             EVALS / "harness_eval.py", *sorted(case.directory.glob("*.*"))]
    if case.hidden.is_file():
        paths.append(case.hidden)
    return {
        "revision": git(ROOT, "rev-parse", "HEAD"),
        "runner_hash": fingerprint({str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}),
        "python": platform.python_version(),
    }


def trial(case, options):
    timeout = max(options.timeout, case.timeout)  # A long case keeps its own, longer limit.
    with workspace(case, options.provider, options.arm, agreements=options.agreements) as ws:
        journey = []
        if options.client == "stub":
            result, journey = simulate(ws, options.variant)
        else:
            try:
                result, journey = run_client(
                    ws, model=options.client_model, effort=options.effort,
                    max_cost_usd=options.max_cost_usd, timeout=timeout,
                    browser_mcp=options.browser_mcp,
                )
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                result = ClientRunResult("", exit_code=-1, error=str(exc))
        evidence, checks, error = grade(
            ws, result, journey=journey,
            sandbox="calibration" if options.client == "stub" else options.sandbox,
        )
        changed = sorted(ws.before.changes(evidence.after))
        record = {
            **runner_identity(case), **asdict(result),
            "suite": case.skill, "id": case.id, "client": options.client,
            "provider": options.provider, "arm": options.arm,
            "variant": options.variant if options.client == "stub" else None,
            "requested_model": options.client_model, "effort": options.effort,
            "timeout": timeout, "sandbox": options.sandbox,
            "max_cost_usd": options.max_cost_usd if options.client == "claude" else None,
            "prompt": result.sent_prompt or ws.prompt, "request": ws.render(case.prompt),
            "fixture_hash": ws.fixture_hash, "instructions_hash": ws.instructions_hash,
            "before": asdict(ws.before), "after": asdict(evidence.after),
            "changed": changed,
            "checks": checks, "journey": journey,
            "test_output": evidence.test_output,
            "artifacts": {p: evidence.read(p)[:8192] for p in changed if checks["scope_preserved"]},
            "error": error, "passed": None if error else all(checks.values()),
        }
        del record["sent_prompt"]
        if case.turns:
            record["turns"] = ws.followups  # The follow-up messages as sent, after the prompt.
        else:
            del record["replies"], record["turn_changes"]  # Single-turn rows keep their keys.
        if case.remote:
            record.update(remote=evidence.remote, gh_calls=evidence.gh_calls)
        if case.codex:
            record["codex_calls"] = evidence.codex_calls
        if case.service:
            record["service_calls"] = evidence.service_calls
        if case.skill == "triggers":
            from evals.triggers.graders import observations
            record.update(observations(evidence))
        elif options.live:
            from evals.triggers.graders import selected
            record["selected"] = (selected(result.actions, ws.client, result.expanded_skills)
                                  if result.trace_available else None)
        return verify_delivery(record)
