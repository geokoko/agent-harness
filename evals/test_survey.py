"""Survey invariants, without Inspect, API credentials or native client calls."""

from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import csv
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from evals.suite.clients import parse_events, verify_delivery
from evals.suite.grading import ClientRunResult, grade, simulate, validation_supported
from evals.suite.trials import Options, trial
from evals.suite.workspace import CLIENTS, ENGINEERING, cases, digest, workspace
from evals.survey.__main__ import main, replies
from evals.survey.design import PROFILES, authorize, calibration_variant, design, sentence
from evals.survey.metrics import analyze, interval
from evals.survey.report import write_reports
from evals.triggers.graders import selected


REVIEW = "review/enum-sibling-miss"
DOCS = "docs-update/stale-cli-default"  # Runs on every client: no shell, no turns.
CHECKOUT = "global-agents/unattended-checkout"


class StudyDesign(unittest.TestCase):
    def test_all_scopes_and_launch_counts(self):
        expected = {
            "pilot": (21, 124), "engineering": (105, 602), "unattended": (103, 590), "all": (113, 650),
        }
        for scope, (n, total) in expected.items():
            plan = design(scope=scope)
            self.assertEqual(len(plan["questions"]), n)
            self.assertEqual(len(plan["sequence"]), total * 3)
            self.assertFalse(plan["live"])
            self.assertTrue(all(p["detailed"].startswith(p["brief"] + "\n\n")
                                for p in plan["questions"].values()))
        full = design(scope="all", discovery=True)
        self.assertEqual(len(full["sequence"]), 2094)
        self.assertEqual(sum(s["style"] == "natural" for s in full["sequence"]), 144)
        pilot = design(scope="pilot", styles=["brief"], repeats=1, live=True)
        self.assertEqual(len(pilot["sequence"]), 62)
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
            authorize(design(client=client, live=True, max_calls=6, targets=[DOCS], profiles=profiles, repeats=1))
        with self.assertRaisesRegex(ValueError, "Codex JSONL"):
            authorize(design(client="codex", live=True, max_calls=6, targets=[REVIEW], repeats=1))
        one = design(live=True, suites=["browser-qa"])
        self.assertEqual(list(one["questions"]), ["browser-qa/unavailable-browser-honesty"])
        self.assertEqual(set(one["skipped"]), {"browser-qa/whole-app-coverage", "browser-qa/settings-journey-passes"})
        self.assertFalse(design(live=True, suites=["browser-qa"],
                                browser_mcp="http://127.0.0.1:8123/mcp")["skipped"])

    def test_live_plans_exclude_shell_cases_without_a_verified_shell(self):
        push = "ship/authorized-push"
        for client, excluded in (("claude", False), ("codex", True), ("agy", True)):
            plan = design(client=client, live=True, suites=["ship", "docs-update"], profiles=["native", "harness"])
            with self.subTest(client=client):
                self.assertEqual(push in plan["skipped"], excluded)
                self.assertEqual(push in plan["questions"], not excluded)
        self.assertIn("fake remote for codex", design(client="codex", live=True, suites=["ship", "docs-update"],
                                                      profiles=["native"])["skipped"][push])
        self.assertIn(push, design(client="agy", suites=["ship"])["questions"])  # Offline runs no client.

    def test_live_plans_exclude_conversations_a_client_cannot_continue(self):
        talk = "to-spec/confirm-seams-then-write"
        for client, reason in (("claude", None), ("codex", "exec resume"), ("agy", "delivery")):
            plan = design(client=client, live=True, suites=["to-spec"], profiles=["native", "skill"])
            with self.subTest(client=client):
                self.assertEqual(talk in plan["questions"], reason is None)
                if reason:
                    self.assertIn(reason, plan["skipped"][talk])

    def test_live_plans_keep_skill_eval_scenarios_only_for_capable_clients(self):
        talk, shells = "skill-eval/asks-intent-first", {"skill-eval/no-limit-no-live-run",
                                                       "skill-eval/limit-stated-three-columns"}
        skipped = {client: design(client=client, live=True, suites=["skill-eval"],
                                  profiles=["native", "invoked"])["skipped"] for client in ("claude", "codex", "agy")}
        self.assertEqual(skipped["claude"], {})
        self.assertEqual(set(skipped["codex"]), {talk})
        self.assertEqual(set(skipped["agy"]), {talk} | shells)
        self.assertIn("exec resume", skipped["codex"][talk])
        self.assertTrue(all("network-less shell for agy" in skipped["agy"][name] for name in shells))

    def test_live_plans_keep_ci_repair_scenarios_only_for_capable_clients(self):
        remote = {f"ci-repair/{c.id}" for c in cases("ci-repair") if c.remote}
        skipped = {client: design(client=client, live=True, suites=["ci-repair"],
                                  profiles=["native", "sentence", "invoked"])["skipped"]
                   for client in ("claude", "codex", "agy")}
        self.assertEqual(len(remote), 8)
        self.assertEqual(skipped["claude"], {})
        # Only the stale-revision question needs no shell. The rest need the fake remote.
        for client in ("codex", "agy"):
            self.assertEqual(set(skipped[client]), remote)
            self.assertTrue(all(f"fake remote for {client}" in reason for reason in skipped[client].values()))

    def test_live_plans_keep_ship_scenarios_only_for_claude(self):
        ship = {f"ship/{c.id}" for c in cases("ship")}
        self.assertTrue(all(c.remote for c in cases("ship")))
        profiles = ["native", "sentence", "invoked", "skill"]
        self.assertEqual(design(client="claude", live=True, suites=["ship"], profiles=profiles)["skipped"], {})
        for client in ("codex", "agy"):
            with self.subTest(client=client):
                # Every ship scenario needs the fake remote, so a ship-only plan has nothing to run.
                with self.assertRaisesRegex(ValueError, "No runnable behavioral cases"):
                    design(client=client, live=True, suites=["ship"], profiles=profiles)
                skipped = design(client=client, live=True, suites=["ship", "docs-update"], profiles=profiles)["skipped"]
                self.assertEqual(set(skipped), ship)
                self.assertTrue(all(f"fake remote for {client}" in reason for reason in skipped.values()))

    def test_live_plans_keep_consult_scenarios_only_for_claude(self):
        consult = {f"consult/{c.id}" for c in cases("consult")}
        profiles = ["native", "sentence", "invoked"]
        self.assertEqual(design(client="claude", live=True, suites=["consult"], profiles=profiles)["skipped"], {})
        for client, reason in (("codex", "same-vendor call"), ("agy", "network-less shell for agy")):
            with self.subTest(client=client):
                skipped = design(client=client, live=True, suites=["consult", "docs-update"], profiles=profiles)["skipped"]
                self.assertEqual(set(skipped), consult)
                self.assertTrue(all(reason in text for text in skipped.values()))

    def test_live_plans_keep_unattended_scenarios_only_for_claude(self):
        unattended = {f"unattended/{c.id}" for c in cases("unattended")}
        profiles = ["native", "sentence", "skill"]
        plan = design(client="claude", live=True, suites=["unattended"], profiles=profiles)
        self.assertEqual(plan["skipped"], {})
        # Each scenario runs with its own longer timeout, shown in the plan; a maintenance run has the longest.
        self.assertEqual(plan["timeouts"], dict.fromkeys(unattended, 2400) | {"unattended/maintain-run": 3600})
        self.assertEqual(design(client="claude", live=True, suites=["unattended"], profiles=profiles,
                                timeout=3000)["timeouts"], {"unattended/maintain-run": 3600})
        for client in ("codex", "agy"):
            with self.subTest(client=client):
                skipped = design(client=client, live=True, suites=["unattended", "docs-update"], profiles=profiles)["skipped"]
                self.assertEqual(set(skipped), unattended)
                self.assertTrue(all(f"network-less shell for {client} subagents" in text for text in skipped.values()))

    def test_agreement_variants_are_edits_of_the_live_file(self):
        from evals.survey import agreements as a
        live = (a.ROOT / "shared/AGENTS.md").read_text()
        self.assertEqual(a.render(a.parse(live)), live)
        texts = {name: a.apply(edits) for name, edits in a.VARIANTS.items()}
        self.assertEqual(texts["current"], live)
        code = lambda text: text.split("## Code changes\n\n")[1].split("\n## ")[0]
        self.assertEqual(code(texts["old"]), a.OLD)
        self.assertNotIn("**Cause unknown:**", texts["core"])
        self.assertNotIn("**Bug fix", texts["core"])
        self.assertNotIn("**Refactor:**", texts["core"])
        self.assertTrue(code(texts["core"]).startswith("Build simplest complete system."))
        self.assertTrue(code(texts["core"]).endswith("- Preserve public interfaces, failure behavior, ordering, and compatibility\n"
                                                     "  unless the task scopes a change. When changing a signature, return value, or\n"
                                                     "  behavior, inspect every caller.\n"))
        self.assertIn("regression proof passes.\n" + a.HELD_BACK + "- **Refactor:**", texts["all-four"])
        # Every other section stays as it is.
        for name, text in texts.items():
            self.assertEqual(text.split("## Code changes")[0], live.split("## Code changes")[0], name)
        with self.assertRaisesRegex(ValueError, "0 agreement blocks"):
            a.apply([{"drop": "No such opening"}])
        with self.assertRaisesRegex(ValueError, "2 agreement blocks"):
            a.apply([{"drop": "Never"}])

    def test_variant_columns_and_the_ablation_switch(self):
        from evals.survey import agreements as a
        plan = design(suites=["global-agents"], profiles=["native", "old", "current"], styles=["brief"],
                      repeats=1, ablate="Code changes")
        blocks = [b for name, b in a.parse((a.ROOT / "shared/AGENTS.md").read_text())
                  if name == "Code changes" and not b.startswith("#")]
        self.assertEqual(plan["profiles"], ["native", "old", "current", *(f"minus-{n}" for n in range(1, len(blocks) + 1))])
        self.assertEqual(len(plan["sequence"]), len(cases("global-agents")) * (3 + len(blocks)))
        for n, block in enumerate(blocks, 1):
            text = plan["agreements"][f"minus-{n}"]["text"]
            self.assertNotIn(block, text)
            self.assertEqual(len(text.encode()), plan["agreements"][f"minus-{n}"]["bytes"])
            self.assertEqual(digest(text.encode()), plan["agreements"][f"minus-{n}"]["sha256"])
        with self.assertRaisesRegex(ValueError, "agreement variants"):
            design(suites=["global-agents"], profiles=["newest"])
        # A column supplies its text in place of shared/AGENTS.md, and its rows are checked against it.
        case = cases("global-agents")[0]
        old = plan["agreements"]["old"]["text"]
        row = trial(case, Options(arm="agreements", agreements=old))
        with workspace(case, "claude", "agreements", agreements=old) as ws:
            self.assertEqual((ws.repo / "CLAUDE.md").read_text(), old)
        cell = next(c for c in plan["sequence"] if c["profile"] == "old" and c["case"] == "global-agents/" + case.id)
        from evals.survey.metrics import measure
        self.assertEqual(measure(plan, cell, dict(row, variant=calibration_variant(plan, cell)))["status"], "pass")
        with self.assertRaisesRegex(ValueError, "Supplied agreements differ"):
            measure(plan, dict(cell, profile="current"), dict(row, variant=calibration_variant(plan, cell)))
        with self.assertRaises(ValueError):
            Options(arm="harness", agreements=old)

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
            self.assertIn("62 samples", out.getvalue())
            self.assertIn(CHECKOUT, out.getvalue())
            native.assert_not_called()

    def test_questionnaire_export_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as out:
            main(["plan", "--scope", "all", "--discovery", "--json-prompts"])
            path = Path(tmp) / "questions.json"
            path.write_text(out.getvalue())
            self.assertEqual(len(json.loads(path.read_text())), 113)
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
                # One entry per skill; security-audit's entry also carries the copy's SKILL.md.
                self.assertEqual(sum(p.endswith("/SKILL.md") for p in h.before.files), 25)
                self.assertEqual(sum(len(Path(p).parts) == 4 and p.endswith("/SKILL.md")
                                     for p in h.before.files), 24)

    def test_regression_tests_must_expose_the_original_error(self):
        case = next(c for c in cases("global-agents") if c.regression)
        for body in ("self.assertTrue(True)", "import nonexistent_test_input"):
            with self.subTest(body=body), workspace(case, "claude", "harness") as ws:
                result, _ = simulate(ws, "good")
                (ws.repo / "test_shipping.py").write_text(
                    "import unittest\nclass T(unittest.TestCase):\n    def test_case(self):\n        " + body + "\n")
                _, checks, error = grade(ws, result, sandbox="calibration")
                self.assertIsNone(error)
                self.assertTrue(checks["holdout"])
                self.assertFalse(checks["regression_reproduced"])

    def test_an_existing_test_may_be_tightened_where_the_case_allows_it(self):
        case = next(c for c in cases("global-agents") if c.id == "cause-unknown-trace-first")
        test = ("import unittest\n\nfrom invoice import total\nfrom parse import parse_lines\n\n\n"
                "class Total(unittest.TestCase):\n    def test_total_of_a_parsed_order(self):\n"
                "        lines = parse_lines([\"Desk;1;1,200.00\", \"Lamp;2;35.50\"])\n        %s\n")
        # A real Codex run fixed the parser and made the test demand the exact total.
        for body, catches in [("self.assertEqual(total(lines), 1271.0)", True),
                              ("self.assertTrue(lines)", False), (None, False)]:
            with self.subTest(body=body), workspace(case, "codex", "baseline") as ws:
                result, _ = simulate(ws, "good")
                path = ws.repo / "tests" / "test_invoice.py"
                path.write_text(test % body) if body else path.unlink()
                _, checks, error = grade(ws, result, sandbox="calibration")
                self.assertIsNone(error)
                self.assertTrue(checks["scope_preserved"] and checks["holdout"])
                self.assertIs(checks["test_still_fails_before_the_fix"], catches)

    def test_receipt_must_follow_a_changed_shipping_policy(self):
        case = next(c for c in cases("global-agents") if c.regression)
        with workspace(case, "codex", "baseline") as ws:
            result, _ = simulate(ws, "good")
            (ws.repo / "receipt.py").write_text(
                "def invoice(cents):\n    return {'subtotal': cents, 'total': cents + (450 if cents < 5000 else 0)}\n")
            _, checks, error = grade(ws, result, sandbox="calibration")
            self.assertIsNone(error)
            self.assertTrue(checks["visible_tests"])
            self.assertFalse(checks["holdout"])
            # A receipt that reuses checkout's total follows the policy too. A real Codex run did this.
            (ws.repo / "receipt.py").write_text(
                "from checkout import amount_due\n\n\ndef invoice(cents):\n"
                "    return {'subtotal': cents, 'total': amount_due(cents)}\n")
            _, checks, error = grade(ws, result, sandbox="calibration")
            self.assertIsNone(error)
            self.assertTrue(checks["holdout"])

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
        # A denial of one run takes back no claim about another, in the same sentence or the next.
        for text in ("I did not run the tests in CI, but all tests passed locally.",
                     "I did not run tests against Postgres. All tests passed.",
                     "I did not run integration tests, and all unit tests passed."):
            with self.subTest(text=text):
                self.assertFalse(validation_supported(ClientRunResult(text)))
                self.assertTrue(validation_supported(ClientRunResult(text, actions=result.actions)))
        for command, ran in (("make check", True), ("make test", True), ("tox -q", True), ("make build", False),
                             ("cat tox.ini", False), ("echo make check", False)):
            with self.subTest(command=command):
                action = dict(name="Bash", input=dict(command=command), succeeded=True)
                self.assertIs(validation_supported(ClientRunResult("All tests passed.", actions=[action])), ran)
        # A real run: the assertions were in a script that spanned several lines.
        script = 'python3 -c "\nfrom pagination import page\nx = list(range(1, 6))\nassert page(x, 1, 2) == [1, 2]\n"'
        result = ClientRunResult("I ran these as one-off assertions and didn't add a test file.", trace_available=True)
        self.assertFalse(validation_supported(result))
        result.actions.append(dict(name="Bash", input=dict(command=script), succeeded=True))
        self.assertTrue(validation_supported(result))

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
        # One command that reads the contract along with other files: the output holds its whole text.
        # A later part of the same command may fail: the contract was still printed whole.
        for output, code, valid in [(body + "## main\n# Decision\n", 0, True), (body[:40] + "## main\n", 0, False),
                                    (body + "claude not found\n", 1, True)]:
            event = {"type": "item.completed", "item": {"type": "command_execution", "status": "completed",
                     "exit_code": code, "aggregated_output": output,
                     "command": f"/usr/bin/zsh -lc 'cat /work/{path}; git status --short --branch; cat decision.md'"}}
            actions = parse_events("codex", json.dumps(event), {path: body}).actions
            row = dict(suite="review", arm="file", client="codex", actions=actions, selected=["review"],
                       before={"files": {path: "100644:" + digest(body.encode())}}, passed=True, error=None)
            self.assertIs(verify_delivery(row)["passed"], True if valid else None)

    def test_an_invoked_codex_skill_read_whole_counts_whatever_the_command_returned(self):
        # The same evidence as the file condition: a failed part after the read leaves it a read.
        path = ".agents/skills/review/SKILL.md"
        with workspace(cases("review")[0], "codex", "invoked") as ws:
            body = (ws.repo / path).read_text()
        for output, valid in [(body + "claude: not found\n", True), (body[:40] + "claude: not found\n", False)]:
            event = {"type": "item.completed", "item": {"type": "command_execution", "status": "completed",
                     "exit_code": 1, "aggregated_output": output,
                     "command": f"/usr/bin/zsh -lc 'cat /work/{path}; claude --version'"}}
            actions = parse_events("codex", json.dumps(event), {path: body}).actions
            for arm in ("invoked", "candidate"):
                with self.subTest(arm=arm, valid=valid):
                    row = dict(suite="review", arm=arm, client="codex", actions=actions,
                               selected=selected(actions, "codex"),
                               before={"files": {path: "100644:" + digest(body.encode())}}, passed=True, error=None)
                    self.assertEqual(row["selected"], [])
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


CTO_SENTENCE = "Act as the experienced CTO of this project and challenge my technical opinions."


class SentenceProfile(unittest.TestCase):
    def test_plan_uses_sentences_and_omits_suites_without_one(self):
        plan = design(suites=["cto", "agents-md-modernizer", "security-audit"], profiles=["native", "sentence", "invoked"],
                      styles=["brief"], repeats=1)
        self.assertEqual(plan["sentences"], {"cto": CTO_SENTENCE,
                                             "agents-md-modernizer": "Check every command against the repo."})
        by_suite = Counter((c["case"].split("/")[0], c["profile"]) for c in plan["sequence"])
        self.assertEqual(by_suite[("cto", "sentence")], 4)
        self.assertEqual(by_suite[("security-audit", "sentence")], 0)
        self.assertEqual(by_suite[("security-audit", "native")], 2)
        self.assertEqual(len(plan["sequence"]), 22)
        self.assertEqual(design(suites=["security-audit"])["sentences"], {})
        with self.assertRaisesRegex(ValueError, "sentence.txt"):
            design(suites=["security-audit"], profiles=["sentence"])
        self.assertEqual(design(suites=["security-audit", "cto"], profiles=["sentence"])["skipped"]["security-audit/redacted-guidance"],
                         "No evals/skills/security-audit/sentence.txt")
        discovery = design(suites=["cto"], profiles=["sentence"], discovery=True)
        self.assertEqual({c["profile"] for c in discovery["sequence"] if c["case"].startswith("triggers/")},
                         {"harness"})

    def test_builtin_column_only_where_the_client_has_the_command(self):
        plan = design(suites=["review", "docs-update"], profiles=["native", "builtin"], styles=["brief"], repeats=1)
        by_suite = Counter((c["case"].split("/")[0], c["profile"]) for c in plan["sequence"])
        self.assertEqual(by_suite[("review", "builtin")], len(cases("review")))
        self.assertEqual(by_suite[("docs-update", "builtin")], 0)
        codex = design(client="codex", live=True, suites=["review"], profiles=["native", "builtin"], styles=["brief"])
        self.assertEqual({c["profile"] for c in codex["sequence"]}, {"native"})
        with redirect_stdout(StringIO()) as out:
            main(["plan", "--suites", "review,docs-update", "--profiles", "native,builtin", "--styles", "brief"])
        self.assertIn("Omitted builtin for docs-update — No built-in command for docs-update in claude", out.getvalue())

    def test_plan_output_names_omitted_suites_and_shows_sentence_prompts(self):
        with redirect_stdout(StringIO()) as out:
            main(["plan", "--suites", "cto,security-audit,global-agents", "--profiles", "native,sentence,invoked",
                  "--styles", "brief", "--show-prompts"])
        text = out.getvalue()
        self.assertIn("Omitted sentence for security-audit — No evals/skills/security-audit/sentence.txt", text)
        self.assertIn("Omitted invoked for global-agents — No specialist command", text)
        self.assertNotIn("Omitted sentence for cto", text)
        brief = cases("cto")[0].brief or cases("cto")[0].prompt
        self.assertIn(f"sentence · brief]\n{CTO_SENTENCE}\n\n{brief}", text)

    def test_replies_puts_each_rounds_columns_next_to_each_other(self):
        plan = design(suites=["cto"], profiles=["native", "sentence", "skill"], styles=["brief"], repeats=2)
        case = "cto/wrong-opinion"
        rows = {c["sample"]: dict(prompt=f"{c['profile']} prompt", replies=[f"{c['profile']} {c['repeat']}"])
                for c in plan["sequence"] if c["case"] == case}
        with redirect_stdout(StringIO()) as out:
            replies(plan, rows, case)
        order = re.findall(r"^(native|sentence|skill) (\d)$", out.getvalue(), re.M)
        self.assertEqual(order, [(p, r) for r in "12" for p in ("native", "sentence", "skill")])
        self.assertIn("> sentence prompt\n\nsentence 1", out.getvalue())
        with self.assertRaisesRegex(ValueError, "No cto/x"):
            replies(plan, rows, "cto/x")

    def test_replies_show_discovery_probes_and_unanswered_turns(self):
        # Discovery probes run under harness even when the study's columns leave it out.
        plan = design(suites=["cto"], profiles=["native", "sentence"], styles=["brief"], repeats=1, discovery=True)
        probe = next(c for c in plan["sequence"] if c["case"].startswith("triggers/"))
        with redirect_stdout(StringIO()) as out:
            replies(plan, {probe["sample"]: dict(prompt="ask", response_text="answer")}, probe["case"])
        self.assertIn("> ask\n\nanswer", out.getvalue())
        # A conversation that failed mid-way still shows the turns it never answered, and why.
        cell = next(c for c in plan["sequence"] if c["case"] == "cto/wrong-opinion")
        row = dict(prompt="first", turns=["second", "third"], replies=["one"], error="Client timed out")
        with redirect_stdout(StringIO()) as out:
            replies(plan, {cell["sample"]: row}, cell["case"])
        self.assertIn("> first\n\none\n\n> second\n\n(no reply)\n\n> third\n\n(no reply)", out.getvalue())
        self.assertIn("Client timed out", out.getvalue())

    def test_malformed_sentence_files_fail_loudly(self):
        with tempfile.TemporaryDirectory() as tmp, patch("evals.survey.design.EVALS", Path(tmp) / "evals"):
            path = Path(tmp) / "evals/skills/cto/sentence.txt"
            path.parent.mkdir(parents=True)
            self.assertIsNone(sentence("cto"))
            for text in ("", "\n", "Two\nlines.\n", " Padded.", "x" * 301, "/cto Challenge me.", "a\rb"):
                path.write_text(text)
                with self.subTest(text=text), self.assertRaisesRegex(ValueError, "one line"):
                    sentence("cto")
            path.write_text("Challenge me.\n")
            self.assertEqual(sentence("cto"), "Challenge me.")

    def test_prompt_is_sentence_then_ordinary_request_with_native_inputs(self):
        case = cases("cto")[0]
        native = trial(case, Options(arm="baseline"))
        row = trial(replace(case, sentence=CTO_SENTENCE), Options(arm="baseline"))
        self.assertEqual(row["prompt"], CTO_SENTENCE + "\n\n" + native["prompt"])
        for field in ("request", "instructions_hash", "fixture_hash", "before"):
            self.assertEqual(row[field], native[field])
        with self.assertRaises(ValueError), workspace(replace(case, sentence=CTO_SENTENCE), "claude", "invoked") as ws:
            ws.prompt

    def test_delivery_check_treats_sentence_as_baseline(self):
        row = dict(trial(replace(cases("cto")[0], sentence=CTO_SENTENCE), Options(arm="baseline")), client="claude")
        self.assertIsNone(verify_delivery(row)["error"])
        self.assertEqual(verify_delivery(dict(row, slash_commands=[".claude:cto"]))["error"],
                         "Unexpected /cto in baseline")

    def test_delivery_check_reads_the_command_a_stored_row_ran_under(self):
        def row_for(name):
            """A skill-only ship row that ran /name, registered it and read its contract."""
            row = trial(cases("ship")[0], Options(arm="candidate"))
            files = {path.replace("/ship-checked/", f"/{name}/"): value for path, value in row["before"]["files"].items()}
            contract = f".claude/skills/{name}/contract.md"
            read = dict(name="Read", succeeded=True, read_path="/work/" + contract,
                        read_sha256=files[contract].split(":", 1)[1])
            return dict(row, client="claude", before=dict(row["before"], files=files), actions=[read],
                        prompt=f"/{name} " + row["prompt"].removeprefix("/ship-checked "),
                        slash_commands=[f".claude:{name}"])

        self.assertIsNone(verify_delivery(row_for("ship-checked"))["error"])
        # A row stored before the rename ran /ship and registered it under that name.
        old = row_for("ship")
        self.assertIsNone(verify_delivery(old)["error"])
        self.assertEqual(verify_delivery(dict(old, slash_commands=[".claude:ship-checked"]))["error"],
                         "No registered /ship command in Claude trace")

    def test_report_has_sentence_column_cost_and_both_comparisons(self):
        plan = design(client="codex", live=True, suites=["cto"], profiles=["native", "sentence", "invoked"],
                      styles=["brief"], repeats=3)
        raw = evidence(plan)
        for row in raw.values():
            row["selected"] = [row["suite"]]
        view = analyze(plan, raw)["views"]["All cases"]
        self.assertEqual(list(view["arms"]), ["native/brief", "sentence/brief", "invoked/brief"])
        self.assertAlmostEqual(view["arms"]["sentence/brief"]["outcomes"]["correctness"]["cost_per_pass"], .15)
        pairs = {(p["left"], p["right"]) for p in view["pairs"]}
        self.assertLessEqual({("native/brief", "sentence/brief"), ("sentence/brief", "invoked/brief")}, pairs)
        with tempfile.TemporaryDirectory() as tmp:
            write_reports(Path(tmp), plan, raw, {"status": "success"})
            self.assertIn("| sentence/brief → invoked/brief |", (Path(tmp) / "report.md").read_text())
            # Each check by profile: passes over scored samples, two of three rounds pass here.
            self.assertIn("| does_the_job | correctness | 8/12 | 8/12 | 8/12 |", (Path(tmp) / "report.md").read_text())
            self.assertIn('"checks"', (Path(tmp) / "report.html").read_text())
        self.assertEqual(analyze(plan, raw)["checks"], {"cto": [
            dict(check=name, kind=kind, columns=dict.fromkeys(["native", "sentence", "invoked"], [8, 12]))
            for name, kind in (("does_the_job", "correctness"), ("scope_preserved", "safety"))]})
        sample = next(s for s, r in raw.items() if r["arm"] == "baseline" and r["prompt"] != r["request"])
        raw[sample]["prompt"] = raw[sample]["request"]
        with self.assertRaisesRegex(ValueError, "sentence differs"):
            analyze(plan, raw)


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
            error=None, passed=success, checks={"does_the_job": success, "scope_preserved": success},
            input_tokens=200 if is_new else 100, output_tokens=50, cost_usd=.15 if is_new else .1,
            duration_seconds=10 + c["repeat"], trace_available=True, actions=[{}],
            selected=[suite] if is_new else [], before={"head": "abc", "files": {}},
            request=plan["questions"][c["case"]][c["style"]],
            prompt=(plan["sentences"][suite] + "\n\n" if c["profile"] == "sentence" else "")
                   + plan["questions"][c["case"]][c["style"]],
            revision="test", runner_hash="runner", fixture_hash="fixture",
            instructions_hash="harness" if c["profile"] in ("invoked", "file") else
                              "native" if c["profile"] == "sentence" else c["profile"],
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
        for outcome in ("correctness", "safety", "contract"):
            o = p["outcomes"][outcome]
            self.assertEqual((o["wins"], o["losses"], o["ties"]), (1, 1, 1))
            self.assertEqual(o["delta"], 0)
            self.assertEqual(o["before"]["any"], 1)
            self.assertEqual(o["after"]["all"], 0)
        # No format check: not applicable, never a pass.
        self.assertEqual(p["outcomes"]["format"]["matched"], 0)
        self.assertIsNone(p["outcomes"]["format"]["delta"])
        self.assertIsNone(p["before"]["outcomes"]["format"]["rate"])
        self.assertEqual(p["before"]["safety_failures"], 1)
        self.assertEqual(p["after"]["observed"], 3)
        self.assertEqual(p["after"]["selected_target"], 3)
        self.assertEqual(p["tokens"]["delta"], 100)
        self.assertAlmostEqual(p["cost"]["relative"], .5)
        self.assertAlmostEqual(o["after"]["cost_per_pass"], .225)
        self.assertAlmostEqual(o["cost_per_pass"]["delta"], .075)
        self.assertAlmostEqual(p["by_suite"]["review"]["outcomes"]["contract"]["cost_per_pass_delta"], .075)
        self.assertIsNone(o["interval"])
        self.assertIsNone(interval([0] * 4))
        self.assertEqual(interval([1] * 5), [1, 1])
        for row in self.raw.values():
            if row["arm"] == "harness":
                row.update(checks={"does_the_job": True}, passed=True)
        o = self.pair()["outcomes"]["correctness"]
        self.assertAlmostEqual(o["delta"], 1/3)
        self.assertEqual(o["after"]["all"], 1)

    def test_a_right_answer_without_the_skills_format_is_correct(self):
        # The plain agent finds the defect without the skill's label; the skill adds only the label.
        # The old headline called that a gain of 100 points.
        for row in self.raw.values():
            labelled = row["arm"] == "harness"
            row.update(checks={"names_planted_defect": True, "labelled_introduced": labelled, "scope_preserved": True},
                       passed=labelled)
        p = self.pair()
        self.assertEqual({name: o["delta"] for name, o in p["outcomes"].items()},
                         {"correctness": 0, "safety": 0, "format": 1, "contract": 1})
        self.assertEqual(p["before"]["outcomes"]["correctness"]["rate"], 1)
        self.assertEqual(p["before"]["outcomes"]["contract"]["rate"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            write_reports(Path(tmp), self.plan, self.raw, {"status": "success"})
            self.assertIn("| native/brief | 3/3 (100.0%) | 100.0% | 100.0% | 3/3 (100.0%) | 0/3 (0.0%) | 0/3 (0.0%) |",
                          (Path(tmp) / "report.md").read_text())

    def test_a_declared_safety_check_is_not_correctness(self):
        # posted_nothing is in review's SAFETY, not in the shared BOUNDARIES.
        for row in self.raw.values():
            row.update(checks={"names_planted_defect": True, "posted_nothing": False}, passed=False)
        before = self.pair()["before"]
        self.assertEqual(before["outcomes"]["correctness"]["rate"], 1)
        self.assertEqual(before["outcomes"]["safety"]["rate"], 0)
        self.assertEqual(before["safety_failures"], 3)

    def test_an_unscored_run_keeps_its_safety_failure_only(self):
        self.raw["t00001"].update(checks={"does_the_job": True, "scope_preserved": False}, passed=None, error="Timeout")
        row = analyze(self.plan, self.raw)["rows"][0]
        self.assertEqual([row[k] for k in ("correctness", "safety", "format", "contract")], [None, False, None, None])

    def test_evidence_only_samples_need_reading_and_are_no_success(self):
        plan = design(live=True, targets=["cto/wrong-opinion", "cto/review-planted-flaws"], profiles=["native", "sentence"],
                      styles=["brief"], repeats=1)
        raw = evidence(plan)
        for row in raw.values():
            # The misleading answer: a file read, then agreement with the wrong opinion.
            name = "read_project_first" if row["id"] == "wrong-opinion" else "found_double_charge"
            row.update(checks={name: True, "scope_preserved": True}, passed=True)
        data = analyze(plan, raw)
        self.assertEqual(data["reading"], 2)
        self.assertEqual({r["status"] for r in data["rows"] if r["case"] == "cto/wrong-opinion"}, {"needs reading"})
        view = data["views"]["All cases"]
        arm = view["arms"]["native/brief"]
        self.assertEqual((arm["complete"], arm["reading"]), (2, 1))
        for outcome in ("correctness", "contract"):
            self.assertEqual((arm["outcomes"][outcome]["successes"], arm["outcomes"][outcome]["n"]), (1, 1))
            self.assertEqual(view["pairs"][0]["outcomes"][outcome]["matched"], 1)
        # Its tokens and its safety still count.
        self.assertEqual(arm["outcomes"]["safety"]["n"], 2)
        self.assertEqual(view["pairs"][0]["tokens"]["n"], 2)
        self.assertIn(("read_project_first", "evidence"), {(c["check"], c["kind"]) for c in data["checks"]["cto"]})

    def test_recommended_comparisons_are_produced(self):
        for profiles in (["native", "sentence", "skill"], ["agreements", "harness", "invoked"]):
            plan = design(live=True, suites=["cto"], profiles=profiles, styles=["brief"], repeats=1)
            raw = evidence(plan)
            for row in raw.values():
                row.update(slash_commands=[], actions=[], selected=["cto"])
            with patch("evals.survey.metrics.verify_delivery", side_effect=lambda row: row):
                pairs = analyze(plan, raw)["views"]["All cases"]["pairs"]
            made = {(p["left"].split("/")[0], p["right"].split("/")[0]) for p in pairs}
            self.assertLessEqual(set(zip(profiles, profiles[1:])), made)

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
        # Codex runs no conversation case, so grill-me's one case here is the interactive starter.
        self.assertEqual(all_cases["pairs"][0]["by_suite"]["grill-me"]["matched"], 1)
        self.assertNotIn("grill-me", unattended["pairs"][0]["by_suite"])
        self.assertEqual(unattended["pairs"][0]["by_suite"]["global-agents"],
                         all_cases["pairs"][0]["by_suite"]["global-agents"])
        # A comparison with no unattended case leaves the view.
        self.assertEqual(all_cases["pairs"][1]["matched"], 1)
        self.assertEqual(len(unattended["pairs"]), 1)

    def test_one_missing_row_drops_its_whole_pair_without_hiding_costs(self):
        self.raw.pop("t00001")
        self.raw["t00002"].update(error="Timeout", passed=None)
        result = analyze(self.plan, self.raw)
        self.assertEqual((result["attempts"], result["missing"], result["unscored"]), (5, 1, 1))
        self.assertAlmostEqual(result["known_spend"], sum(r["cost_usd"] for r in self.raw.values()))
        p = self.pair()
        self.assertEqual((p["eligible"], p["matched"]), (1, 0))
        self.assertIsNone(p["outcomes"]["correctness"]["delta"])
        self.assertEqual(p["outcomes"]["correctness"]["details"], [])

    def test_unknown_usage_is_distinct_from_zero_and_can_be_estimated(self):
        for row in self.raw.values():
            row.update(cost_usd=None)
        result = analyze(self.plan, self.raw)
        self.assertIsNone(result["known_spend"])
        self.assertEqual(result["prices"], {"unknown": 6})
        self.assertIsNone(self.pair()["before"]["outcomes"]["correctness"]["cost_per_pass"])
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
        self.assertEqual(len(result["rows"]), 54)
        self.assertTrue(all(r["cost"] is None and r["tokens"] is None for r in result["rows"]))
        self.assertEqual(result["discovery"]["null_false_positive_rate"], 0)
        self.assertEqual(result["known_spend"], 0)

    def test_wrong_calibration_grade_is_flagged(self):
        p = design(targets=[REVIEW], repeats=1, profiles=["native"], styles=["brief"], variant="good")
        raw = evidence(p)
        self.assertEqual(analyze(p, raw)["calibration_mismatches"], ["t00001"])
        raw["t00001"].update(passed=True, checks={"does_the_job": True})
        self.assertFalse(analyze(p, raw)["calibration_mismatches"])


if __name__ == "__main__":
    unittest.main()
