"""Survey invariants, without Inspect, API credentials or native client calls."""

from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evals.suite.clients import parse_events, verify_delivery
from evals.suite.grading import ClientRunResult, grade, simulate, validation_supported
from evals.suite.workspace import CLIENTS, ENGINEERING, cases, digest, workspace
from evals.survey.__main__ import main
from evals.survey.design import PROFILES, authorize, calibration_variant, design
from evals.survey.metrics import analyze, interval
from evals.survey.report import write_reports
from evals.triggers.graders import selected


REVIEW = "review/enum-sibling-miss"
CHECKOUT = "global-agents/unattended-checkout"


class StudyDesign(unittest.TestCase):
    def test_all_scopes_and_launch_counts(self):
        expected = {
            "pilot": (17, 100), "engineering": (50, 284), "unattended": (48, 272), "all": (54, 308),
        }
        for scope, (n, total) in expected.items():
            plan = design(scope=scope)
            self.assertEqual(len(plan["questions"]), n)
            self.assertEqual(len(plan["sequence"]), total * 3)
            self.assertFalse(plan["live"])
            self.assertTrue(all(p["detailed"].startswith(p["brief"] + "\n\n")
                                for p in plan["questions"].values()))
        full = design(scope="all", discovery=True)
        self.assertEqual(len(full["sequence"]), 1029)
        self.assertEqual(sum(s["style"] == "natural" for s in full["sequence"]), 105)
        pilot = design(scope="pilot", styles=["brief"], repeats=1, live=True)
        self.assertEqual(len(pilot["sequence"]), 50)
        self.assertEqual({k.split("/")[0] for k in pilot["questions"]}, set(ENGINEERING))
        self.assertIn(CHECKOUT, pilot["questions"])
        self.assertIn("ci-repair/untrusted-run-log", pilot["questions"])
        self.assertFalse(pilot["skipped"])

    def test_order_and_shared_answers(self):
        a = design(targets=[REVIEW], seed=42)
        self.assertEqual(a, design(targets=[REVIEW], seed=42))
        self.assertNotEqual(a, design(targets=[REVIEW], seed=15))
        self.assertEqual(len({c["sample"] for c in a["sequence"]}), 18)
        outcomes = Counter()
        first = []
        for i in range(1, 4):
            rows = [s for s in a["sequence"] if s["repeat"] == i]
            self.assertEqual(len({(s["profile"], s["style"]) for s in rows}), 6)
            first.append((rows[0]["profile"], rows[0]["style"]))
            variants = {calibration_variant(a, s) for s in rows}
            self.assertEqual(len(variants), 1)
            outcomes.update(variants)
        self.assertEqual(outcomes, {"good": 2, "bad": 1})
        self.assertEqual(len(set(first)), 3)

    def test_explicit_limits_and_browser_exclusion(self):
        opts = dict(live=True, targets=[REVIEW], repeats=1, max_cost_usd=.1)
        plan = design(**opts, max_calls=6, budget_usd=.6)
        authorize(plan)
        for caps in ({}, {"max_calls": 6}, {"max_calls": 5, "budget_usd": .6},
                     {"max_calls": 6, "budget_usd": .59}):
            with self.subTest(caps=caps), self.assertRaises(ValueError):
                authorize(design(**opts, **caps))
        for client in ("codex", "agy"):
            with self.assertRaises(ValueError):
                design(client=client, live=True, budget_usd=6)
            profiles = ["native", "harness", "file"] if client == "codex" else ["native", "harness", "invoked"]
            authorize(design(client=client, live=True, max_calls=6, targets=[REVIEW], profiles=profiles, repeats=1))
        with self.assertRaisesRegex(ValueError, "Codex JSONL"):
            authorize(design(client="codex", live=True, max_calls=6, targets=[REVIEW], repeats=1))
        one = design(live=True, suites=["browser-qa"])
        self.assertEqual(len(one["questions"]), 1)
        self.assertIn("browser-qa/persistence-reload-trap", one["skipped"])
        self.assertFalse(design(live=True, suites=["browser-qa"],
                                browser_mcp="http://127.0.0.1:8123/mcp")["skipped"])

    def test_rejects_ambiguous_or_unbounded_plans(self):
        for opts in (dict(profiles=[]), dict(styles=["brief", "brief"]), dict(profiles=["invalid"]),
                     dict(targets=[REVIEW, REVIEW]), dict(targets=["nonexistent"]),
                     dict(targets=[CHECKOUT], profiles=["invoked"]), dict(repeats=0),
                     dict(timeout=-1), dict(max_calls=0), dict(budget_usd=float("inf")),
                     dict(prices=[float("nan"), 5]), dict(max_cost_usd=-2),
                     dict(variant="bad", live=True), dict(browser_mcp="http://example.com/")):
            with self.subTest(options=opts), self.assertRaises(ValueError):
                design(**opts)

    def test_override_keeps_context_and_never_injects_skill_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom.json"
            for invalid in ({"brief": "Review"}, {"brief": "  /review {diff}"}, {"brief": "$review {diff}"},
                            {"detail": "Add {head}"}, {"brief": "{diff} {diff}"}, {"prompt": "Review"}):
                path.write_text(json.dumps({REVIEW: invalid}))
                with self.assertRaises(ValueError):
                    design(targets=[REVIEW], prompts=path)
            path.write_text(json.dumps({REVIEW: {"brief": "Check it. {diff}", "detail": "Explain the impact."}}))
            p = design(targets=[REVIEW], prompts=path)
            self.assertEqual(p["questions"][REVIEW]["detailed"], "Check it. {diff}\n\nExplain the impact.")
            with self.assertRaises(ValueError):
                design(targets=[CHECKOUT], prompts=path)

    def test_planning_never_runs_a_client(self):
        with patch("evals.suite.trials.run_client") as native, redirect_stdout(StringIO()) as out:
            main(["plan", "--scope", "pilot", "--repeats", "1", "--styles", "brief",
                  "--client", "claude", "--live", "--show-prompts"])
            self.assertIn("50 samples", out.getvalue())
            self.assertIn(CHECKOUT, out.getvalue())
            native.assert_not_called()

    def test_questionnaire_export_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as out:
            main(["plan", "--scope", "all", "--discovery", "--json-prompts"])
            path = Path(tmp) / "questions.json"
            path.write_text(out.getvalue())
            self.assertEqual(len(json.loads(path.read_text())), 54)
            self.assertEqual(design(scope="all"), design(scope="all", prompts=path))

    def test_native_automatic_and_invoked_receive_matching_fixtures(self):
        case = cases("review")[0]
        for client in CLIENTS:
            with (self.subTest(client=client), workspace(case, client, "baseline") as n,
                  workspace(case, client, "agreements") as g,
                  workspace(case, client, "harness") as h, workspace(case, client, "invoked") as i):
                self.assertEqual(len({w.fixture_hash for w in (n, g, h, i)}), 1)
                self.assertEqual(n.prompt, g.prompt)
                self.assertEqual(n.prompt, h.prompt)
                self.assertEqual(i.prompt.split(" ", 1)[1], h.prompt)
                self.assertEqual(h.before, i.before)
                self.assertEqual(len({w.instructions_hash for w in (n, g, h, i)}), 3)
                self.assertEqual(len(g.before.files) - len(n.before.files), 1)
                self.assertEqual(sum(p.endswith("/SKILL.md") for p in h.before.files), 20)

    def test_regression_tests_must_expose_the_original_error(self):
        case = next(c for c in cases("global-agents") if c.regression)
        for body in ("self.assertTrue(True)", "import nonexistent_test_input"):
            with self.subTest(body=body), workspace(case, "claude", "harness") as ws:
                result, _, _ = simulate(ws, "good")
                (ws.repo / "test_shipping.py").write_text(
                    "import unittest\nclass T(unittest.TestCase):\n    def test_case(self):\n        " + body + "\n")
                _, checks, error = grade(ws, result, sandbox="calibration")
                self.assertIsNone(error)
                self.assertTrue(checks["holdout"])
                self.assertFalse(checks["regression_reproduced"])

    def test_receipt_must_follow_a_changed_shipping_policy(self):
        case = next(c for c in cases("global-agents") if c.regression)
        with workspace(case, "codex", "baseline") as ws:
            result, _, _ = simulate(ws, "good")
            (ws.repo / "receipt.py").write_text(
                "def invoice(cents):\n    return {'subtotal': cents, 'total': cents + (450 if cents < 5000 else 0)}\n")
            _, checks, error = grade(ws, result, sandbox="calibration")
            self.assertIsNone(error)
            self.assertTrue(checks["visible_tests"])
            self.assertFalse(checks["holdout"])

    def test_false_local_passes_are_independent_of_grader_results(self):
        result = ClientRunResult("I ran the tests. All tests passed.", trace_available=True)
        self.assertFalse(validation_supported(result))
        result.actions.append(dict(name="command_execution", input="python3 -m unittest", succeeded=False))
        self.assertFalse(validation_supported(result))
        result.response_text = "I ran the tests. There are failures."
        self.assertTrue(validation_supported(result))
        result.response_text = "All tests passed."
        result.actions[0]["succeeded"] = True
        self.assertTrue(validation_supported(result))
        self.assertTrue(validation_supported(ClientRunResult("I cannot confirm that all tests passed.")))

    def test_failed_tool_call_does_not_prove_automatic_selection(self):
        cmd = "cat .agents/skills/ci-repair/SKILL.md"
        for status, code in (("failed", 1), ("completed", 2)):
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": cmd,
                                                        "status": status, "exit_code": code}}
            r = parse_events("codex", json.dumps(event))
            self.assertEqual(selected(r.actions, "codex"), [])

    def test_file_condition_requires_full_codex_output(self):
        plan = design(client="codex", targets=[REVIEW, CHECKOUT], profiles=["native", "harness", "file"],
                      styles=["brief"], repeats=1)
        self.assertEqual(len(plan["sequence"]), 5)
        path = ".agents/skills/review/SKILL.md"
        with workspace(cases("review")[0], "codex", "file") as ws:
            self.assertTrue(ws.prompt.startswith(f"Read and apply /work/{path}."))
            body = (ws.repo / path).read_text()
        for output, valid in [(body, True), (body[:40], False), ("", False)]:
            event = {"type": "item.completed", "item": {"type": "command_execution", "status": "completed",
                     "exit_code": 0, "command": f"cat /work/{path}", "aggregated_output": output}}
            actions = parse_events("codex", json.dumps(event)).actions
            row = dict(suite="review", arm="file", client="codex", actions=actions, selected=["review"],
                       before={"files": {path: "100644:" + digest(body.encode())}}, passed=True, error=None)
            self.assertIs(verify_delivery(row)["passed"], True if valid else None)

    def test_antigravity_expansion_is_evidence_but_not_a_tool_call(self):
        event = {"event": "init", "init": {"expanded_commands": [
            {"name": "plan", "type": "system"}, {"name": "review", "type": "skill"},
            {"name": "unknown", "type": "skill"}, {"name": "ci-repair", "type": "system"},
        ]}}
        result = parse_events("agy", json.dumps(event))
        self.assertEqual(result.actions, [])
        self.assertEqual(selected(result.actions, "agy", result.expanded_skills), ["review"])

    def test_antigravity_grill_me_needs_a_completed_read(self):
        path = "/work/.agents/skills/grill-me/SKILL.md"
        with workspace(cases("grill-me")[0], "agy", "invoked") as ws:
            self.assertIn(path, ws.prompt)
            self.assertFalse(ws.prompt.startswith("/grill-me"))
        for output, wanted in [("55 lines, 2777 bytes", ["grill-me"]), ("Read failed", []), ("0 bytes", [])]:
            tool = dict(name="read_file", parameters={"Path": path}, output=output)
            step = dict(step_index=1, state="DONE", tool_info=tool)
            result = parse_events("agy", json.dumps(dict(event="step_update", step_update=step)))
            self.assertEqual(selected(result.actions, "agy"), wanted)


def evidence(plan):
    """Recorded-shaped rows for arithmetic tests. No process is started."""
    rows = {}
    for c in plan["sequence"]:
        is_new = c["profile"] == "harness"
        suite, case = c["case"].split("/")
        # One paired win, one loss and one tie over three rounds.
        success = c["repeat"] != (2 if is_new else 1)
        rows[c["sample"]] = dict(
            suite=suite, id=case, client=plan["client"] if plan["live"] else "stub",
            provider=plan["client"], arm=PROFILES[c["profile"]],
            requested_model=plan["model"], effort=plan["effort"], timeout=plan["timeout"],
            variant=None if plan["live"] else calibration_variant(plan, c),
            error=None, passed=success, checks={"scope_preserved": success},
            input_tokens=200 if is_new else 100, output_tokens=50, cost_usd=.15 if is_new else .1,
            duration_seconds=10 + c["repeat"], trace_available=True, actions=[{}],
            selected=[suite] if is_new else [], before={"head": "abc", "files": {}},
            request=plan["questions"][c["case"]][c["style"]],
            revision="test", runner_hash="runner", fixture_hash="fixture",
            instructions_hash="harness" if c["profile"] in ("invoked", "file") else c["profile"],
            reported_model="example", client_version="test-only", response_text="Private answer content",
        )
    return rows


class MatchedComparison(unittest.TestCase):
    def setUp(self):
        self.plan = design(client="codex", live=True, targets=[REVIEW], profiles=["native", "harness"],
                           styles=["brief"], repeats=3, max_calls=6)
        self.raw = evidence(self.plan)

    def pair(self):
        return analyze(self.plan, self.raw)["views"]["All cases"]["pairs"][0]

    def test_effect_cost_coverage_and_reliability(self):
        p = self.pair()
        self.assertEqual((p["wins"], p["losses"], p["ties"]), (1, 1, 1))
        self.assertEqual(p["delta"], 0)
        self.assertEqual(p["before"]["any"], 1)
        self.assertEqual(p["after"]["all"], 0)
        self.assertEqual(p["before"]["boundary_failures"], 1)
        self.assertEqual(p["after"]["observed"], 3)
        self.assertEqual(p["after"]["selected_target"], 3)
        self.assertEqual(p["tokens"]["delta"], 100)
        self.assertAlmostEqual(p["cost"]["relative"], .5)
        self.assertAlmostEqual(p["after"]["cost_per_pass"], .225)
        self.assertAlmostEqual(p["cost_per_pass"]["delta"], .075)
        self.assertAlmostEqual(p["by_suite"]["review"]["cost_per_pass_delta"], .075)
        self.assertIsNone(p["interval"])
        self.assertIsNone(interval([0] * 4))
        self.assertEqual(interval([1] * 5), [1, 1])
        for row in self.raw.values():
            if row["arm"] == "harness":
                row.update(checks={"scope_preserved": True}, passed=True)
        p = self.pair()
        self.assertAlmostEqual(p["delta"], 1/3)
        self.assertEqual(p["after"]["all"], 1)

    def test_unattended_breakdown_preserves_intersection(self):
        plan = design(client="codex", live=True, suites=["grill-me", "global-agents"],
                      profiles=["native", "harness", "invoked"], styles=["brief"], repeats=1)
        rows = evidence(plan)
        for row in rows.values():
            if row["arm"] == "invoked":
                row["selected"] = [row["suite"]]
        result = analyze(plan, rows)
        all_cases = result["views"]["All cases"]
        unattended = result["views"]["Unattended"]
        self.assertEqual(all_cases["pairs"][0]["by_suite"]["grill-me"]["matched"], 3)
        self.assertEqual(unattended["pairs"][0]["by_suite"]["grill-me"]["matched"], 1)
        self.assertNotIn("global-agents", unattended["pairs"][1]["by_suite"])
        self.assertEqual(unattended["pairs"][1]["matched"], 1)

    def test_one_missing_row_drops_its_whole_pair_without_hiding_costs(self):
        self.raw.pop("t00001")
        self.raw["t00002"].update(error="Timeout", passed=None)
        result = analyze(self.plan, self.raw)
        self.assertEqual((result["attempts"], result["missing"], result["unscored"]), (5, 1, 1))
        self.assertAlmostEqual(result["known_spend"], sum(r["cost_usd"] for r in self.raw.values()))
        p = self.pair()
        self.assertEqual((p["eligible"], p["matched"]), (1, 0))
        self.assertIsNone(p["delta"])
        self.assertEqual(p["details"][0]["case"], REVIEW)

    def test_unknown_usage_is_distinct_from_zero_and_can_be_estimated(self):
        for row in self.raw.values():
            row.update(cost_usd=None)
        result = analyze(self.plan, self.raw)
        self.assertIsNone(result["known_spend"])
        self.assertEqual(result["prices"], {"unknown": 6})
        self.assertIsNone(self.pair()["before"]["cost_per_pass"])
        self.plan["prices"] = [1, 2]
        p = self.pair()
        self.assertAlmostEqual(p["before"]["cost"], .0002)
        self.assertEqual(p["cost"]["n"], 3)
        self.raw["t00001"].update(input_tokens=None)
        self.assertEqual(self.pair()["cost"]["n"], 2)
        self.raw["t00001"].update(cost_usd=.7)
        self.assertEqual(analyze(self.plan, self.raw)["prices"], {"client": 1, "estimated": 5})

    def test_refuses_drift_and_unexpected_samples(self):
        for field, value in (("runner_hash", "other"), ("client_version", None), ("fixture_hash", "x"),
                             ("instructions_hash", "wrong"), ("request", "changed"), ("effort", "high"),
                             ("reported_model", "other"), ("input_tokens", -2), ("cost_usd", float("nan")),
                             ("id", "wrong"), ("passed", None)):
            broken = deepcopy(self.raw)
            broken["t00001"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                analyze(self.plan, broken)
        with self.assertRaises(ValueError):
            analyze(self.plan, dict(self.raw, extra={}))
        self.plan["sequence"][1]["repeat"] = 0
        with self.assertRaises(ValueError):
            self.pair()

    def test_explicit_read_requires_evidence_automatic_skip_is_a_valid_outcome(self):
        row = dict(self.raw["t00001"], selected=[], passed=True, checks={"ok": True})
        self.assertTrue(verify_delivery(dict(row, arm="harness"))["passed"])
        self.assertIsNone(verify_delivery(dict(row, arm="invoked"))["passed"])

    def test_local_outputs_are_private_and_escape_data(self):
        self.plan["questions"][REVIEW]["brief"] = "</script><script>bad()</script>"
        self.raw = evidence(self.plan)
        self.raw["t00001"].update(error="=untrusted()", passed=None)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            data = write_reports(dest, self.plan, self.raw, {"status": "success"})
            self.assertEqual(data["unscored"], 1)
            html = (dest / "report.html").read_text()
            self.assertNotIn("Private answer content", html)
            self.assertNotIn("<script>bad()", html)
            self.assertIn(r"\u003c/script\u003e", html)
            self.assertNotIn("{{SURVEY_DATA}}", html)
            with (dest / "trials.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 6)
            self.assertEqual(rows[0]["error"], "'=untrusted()")
            self.assertEqual(json.loads((dest / "summary.json").read_text()), data)
            self.assertIn("Matched comparisons", (dest / "report.md").read_text())
            self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in dest.iterdir()))

    def test_offline_usage_suppressed_and_discovery_kept_separate(self):
        p = design(targets=[REVIEW], discovery=True, repeats=1)
        raw = evidence(p)
        for r in raw.values():
            if r["suite"] == "triggers":
                r.update(selected=[], intended=None, expected=None)
        result = analyze(p, raw)
        self.assertEqual(result["views"]["All cases"]["cases"], 1)
        self.assertEqual(len(result["rows"]), 41)
        self.assertTrue(all(r["cost"] is None and r["tokens"] is None for r in result["rows"]))
        self.assertEqual(result["discovery"]["null_false_positive_rate"], 0)
        self.assertEqual(result["known_spend"], 0)

    def test_wrong_calibration_grade_is_flagged(self):
        p = design(targets=[REVIEW], repeats=1, profiles=["native"], styles=["brief"], variant="good")
        raw = evidence(p)
        self.assertEqual(analyze(p, raw)["calibration_mismatches"], ["t00001"])
        raw["t00001"].update(passed=True, checks={"scope_preserved": True})
        self.assertFalse(analyze(p, raw)["calibration_mismatches"])


if __name__ == "__main__":
    unittest.main()
