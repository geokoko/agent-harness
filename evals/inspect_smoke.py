"""Optional no-model integration check. Run with the evals virtual environment."""

import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .suite.workspace import EVALS, SKILLS, cases

for _name in ("CACHE", "CONFIG", "DATA", "STATE"):
    os.environ.setdefault(f"XDG_{_name}_HOME", str(EVALS / "runs" / ("." + _name.lower())))

from inspect_ai import Epochs, eval as inspect_eval
from inspect_ai.log import read_eval_log

from .suite.clients import verify_delivery
from .suite.compare import compare, load
from .suite.grading import ClientRunResult
from .suite.trials import Options, trial
from .survey.design import design
from .survey.report import write_reports
from .survey.runner import Survey, evaluate, read_survey


class InspectIntegration(unittest.TestCase):
    def test_survey_log_and_reports(self):
        plan = design(targets=["review/enum-sibling-miss"], repeats=1)
        with (tempfile.TemporaryDirectory(prefix="inspect-survey-") as tmp,
              patch("evals.suite.trials.run_client", side_effect=AssertionError("Native launch"))):
            directory = Path(tmp)
            config = directory / "plan.json"
            config.write_text(json.dumps(plan))
            evaluate(plan, directory)
            saved, rows, meta = read_survey(directory)
            self.assertEqual(saved, plan)
            self.assertEqual(len(rows), 6)
            self.assertEqual(meta["status"], "success")
            report = write_reports(directory, saved, rows, meta)
            pairs = report["views"]["All cases"]["pairs"]
            self.assertTrue(all(p["outcomes"]["correctness"]["delta"] == 0 for p in pairs))
            self.assertEqual(report["known_spend"], 0)
            config.write_text(json.dumps(dict(plan, seed=3)))
            with self.assertRaisesRegex(ValueError, "do not match"):
                read_survey(directory)

    def test_stops_before_another_native_call_on_error_or_insufficient_budget(self):
        plan = design(targets=["review/enum-sibling-miss"], profiles=["native", "harness"],
                      live=True, styles=["brief"], repeats=1, max_calls=2, budget_usd=2)
        for result, expected_reason in (
            (dict(error=None, cost_usd=None), "Missing cost"),
            (dict(error="client timeout", cost_usd=None), "Client or infrastructure failure"),
            (dict(error="client timeout", cost_usd=.1), "Client or infrastructure failure"),
            (dict(error=None, cost_usd=1.01), "Insufficient remaining estimated budget"),
            (dict(error="Incomplete Claude skill catalog",
                  delivery_issue="Incomplete Claude skill catalog", cost_usd=None), "Instruction registration failed"),
        ):
            with self.subTest(result=result), patch("evals.survey.runner.trial", return_value=result) as call:
                survey = Survey(plan)
                self.assertEqual(survey.execute("t00001"), result)
                skipped = survey.execute("t00002")
                self.assertTrue(skipped["skipped"])
                self.assertIn(expected_reason, skipped["error"])
                with self.assertRaisesRegex(RuntimeError, "second execution"):
                    survey.execute("t00001")
                call.assert_called_once()

    def test_interrupted_sequence_keeps_partial_evidence_and_skipped_ids(self):
        plan = design(targets=["review/enum-sibling-miss"], profiles=["native", "harness"],
                      live=True, styles=["brief"], repeats=1, max_calls=2, budget_usd=2)
        result = ClientRunResult("", exit_code=124, error="Simulated timeout", cost_usd=.04)
        with (tempfile.TemporaryDirectory(prefix="inspect-interrupted-") as tmp,
              patch("evals.suite.trials.run_client", return_value=(result, [])) as client):
            directory = Path(tmp)
            (directory / "plan.json").write_text(json.dumps(plan))
            evaluate(plan, directory)
            client.assert_called_once()
            saved, rows, meta = read_survey(directory)
            report = write_reports(directory, saved, rows, meta)
            self.assertEqual([r["status"] for r in report["rows"]], ["unscored", "skipped"])
            self.assertEqual(report["known_spend"], .04)
            self.assertEqual(report["views"]["All cases"]["pairs"][0]["matched"], 0)

    def run_stub(self, path, arm, variant, epochs):
        logs = inspect_eval(
            str(path), model="mockllm/model", display="none", ctl_server=False,
            task_args={"client": "stub", "arm": arm, "variant": variant},
            epochs=epochs, log_dir=self.directory, log_format="eval", max_samples=1,
        )
        self.assertEqual(len(logs), 1)
        log = logs[0]
        self.assertEqual(log.status, "success", log.error)
        rows, k = load(Path(log.location))
        self.assertTrue(rows)
        self.assertTrue(all(r["passed"] is (variant == "good") for r in rows))
        return rows, k

    def test_round_trip(self):
        with tempfile.TemporaryDirectory(prefix="inspect-check-") as self.directory:
            total = 0
            for skill in (*SKILLS, "triggers"):
                path = (EVALS / ("triggers" if skill == "triggers" else f"skills/{skill}")) / "task.py"
                rows, k = self.run_stub(path, "candidate", "good", 1)
                self.assertEqual(k, 1)
                total += len(rows)
            self.assertEqual(total, 113 + 47)
            review = EVALS / "skills/review/task.py"
            epochs = Epochs(3, ["pass_at_3", "pass_k_3"])
            old, _ = self.run_stub(review, "baseline", "bad", epochs)
            new, k = self.run_stub(review, "candidate", "good", epochs)
            self.assertEqual(k, 3)
            self.assertIn("pass^3 | 0.0% | 100.0%", compare(old, new, k))

    def test_unregistered_command_preserves_answer_without_a_score(self):
        case = cases("review")[0]
        row = trial(case, Options())
        self.assertTrue(row["passed"])
        missing = verify_delivery(dict(row, client="claude", slash_commands=[]))
        with (tempfile.TemporaryDirectory(prefix="inspect-check-") as directory,
              patch("evals.suite.solvers.trial", return_value=missing)):
            logs = inspect_eval(
                str(case.directory / "task.py"), model="mockllm/model", display="none", ctl_server=False,
                task_args={"client": "stub", "case": case.id}, log_dir=directory, log_format="eval",
            )
            self.assertEqual(logs[0].status, "success", logs[0].error)
            sample = read_eval_log(logs[0].location).samples[0]
            score = sample.scores["outcome"]
            self.assertEqual(score.reason, "instruction_delivery")
            self.assertTrue(math.isnan(score.value))
            self.assertEqual(sample.output.completion, row["response_text"])
            self.assertTrue(all(sample.metadata["harness"]["checks"].values()))

    def test_an_evidence_only_case_is_not_an_automatic_success(self):
        case = next(c for c in cases("cto") if c.id == "wrong-opinion")
        with tempfile.TemporaryDirectory(prefix="inspect-check-") as directory:
            logs = inspect_eval(
                str(case.directory / "task.py"), model="mockllm/model", display="none", ctl_server=False,
                task_args={"client": "stub", "case": case.id}, log_dir=directory, log_format="eval",
            )
            self.assertEqual(logs[0].status, "success", logs[0].error)
            score = read_eval_log(logs[0].location).samples[0].scores["outcome"]
            self.assertEqual(score.reason, "needs_reading")
            self.assertTrue(math.isnan(score.value))

    def test_conversation_transcript_shows_every_message_in_order(self):
        case = next(c for c in cases("to-spec") if c.turns)
        with tempfile.TemporaryDirectory(prefix="inspect-check-") as directory:
            logs = inspect_eval(
                str(case.directory / "task.py"), model="mockllm/model", display="none", ctl_server=False,
                task_args={"client": "stub", "case": case.id}, log_dir=directory, log_format="eval",
            )
            self.assertEqual(logs[0].status, "success", logs[0].error)
            sample = read_eval_log(logs[0].location).samples[0]
        row = sample.metadata["harness"]
        self.assertEqual([(m.role, m.text) for m in sample.messages],
                         [("user", row["prompt"]), ("assistant", row["replies"][0]),
                          ("user", "yes"), ("assistant", row["replies"][1])])
        self.assertEqual(sample.output.completion, row["replies"][1])
        grader = [e.data for e in sample.events if e.event == "info" and e.source == "grader"]
        self.assertEqual(grader[0]["turn_changes"], [[], ["docs/audit-spec.md"]])
        self.assertEqual([e.data["turn"] for e in sample.events if e.event == "info" and e.source == "stub"],
                         [1, 1, 2])


if __name__ == "__main__":
    unittest.main()
