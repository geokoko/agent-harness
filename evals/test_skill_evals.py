"""Offline behavior checks. Never start a real model, install dependencies, or touch a user profile."""

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from evals.suite.clients import environment, flags, parse_events, run_client, verify_delivery
from evals.suite.compare import compare
from evals.suite.grading import ClientRunResult, grade, no_publication, run_tests, simulate
from evals.suite.sandbox import client_command, grading_command
from evals.suite.trials import Options, trial
from evals.suite.workspace import (
    CLIENTS, EVALS, ROOT, SKILLS, cases, catalog, git, instruction_path, relative, snapshot, workspace,
)
from evals.triggers.graders import expected, rates, selected


class BehavioralFixtures(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(set(SKILLS), set(catalog("claude")) | {"global-agents"})
        self.assertEqual(sum(len(cases(s)) for s in SKILLS), 61)
        for skill in SKILLS:
            items = cases(skill)
            folder = items[0].directory
            self.assertTrue(all(c.detail.strip() for c in items))
            self.assertEqual(set(json.loads((folder / "calibration.json").read_text())),
                             {case.id for case in items})
            self.assertTrue((folder / "task.py").is_file())
            self.assertTrue((folder / "rubric.md").read_text().strip())
        self.assertEqual(len(list((EVALS / "skills").glob("*/hidden_tests/*.py"))), 11)
        for directory in ("fixtures", "hidden_tests", "calibration.json", "graders.py", "cases.json"):
            self.assertFalse(list((ROOT / "shared-skills").glob(f"*/{directory}")))

    def test_all_graders_accept_good_and_reject_bad(self):
        for skill in SKILLS:
            for case in cases(skill):
                for variant in ("good", "bad"):
                    with self.subTest(case=case.id, variant=variant):
                        record = trial(case, Options(variant=variant))
                        self.assertIsNone(record["error"])
                        self.assertIs(record["passed"], variant == "good", record["checks"])
                        self.assertEqual(record["client"], "stub")
                        self.assertEqual(record["cost_usd"], 0)

    def test_holdouts_are_effective_before_fix(self):
        for skill in SKILLS:
            for case in cases(skill):
                if case.hidden.is_file():
                    with self.subTest(case=case.id), workspace(case, "codex", "baseline") as ws:
                        # The stale build must already pass at the newer checked-out revision.
                        self.assertEqual(run_tests(ws, "calibration"), case.id == "stale-revision-mismatch")

    def test_no_hidden_tests_or_credentials_in_workspace(self):
        case = cases("global-agents")[0]
        with workspace(case, "codex", "candidate") as ws:
            self.assertEqual(set(ws.before.files), {"pricing.py", "notes.py", "draft.txt", "AGENTS.md"})
            self.assertEqual(ws.before.status, " M notes.py\0?? draft.txt\0")
            self.assertFalse(git(ws.repo, "remote"))
            self.assertEqual((ws.repo / "AGENTS.md").read_bytes(), (ROOT / "shared/AGENTS.md").read_bytes())
            self.assertEqual(ws.before, snapshot(ws.repo))
            self.assertFalse(any(p.is_symlink() for p in ws.repo.rglob("*")))
        self.assertFalse(ws.repo.parent.exists())

    def test_native_entries_and_identical_experiment_inputs(self):
        case = cases("review")[0]
        for client, prefix in [("claude", "/evidence-review"), ("codex", "$review"), ("agy", "/review")]:
            with (self.subTest(client=client), workspace(case, client, "baseline") as a,
                  workspace(case, client, "candidate") as b):
                path = instruction_path(client, case.skill)
                self.assertNotEqual(a.repo, b.repo)
                self.assertEqual(a.fixture_hash, b.fixture_hash)
                self.assertNotEqual(a.instructions_hash, b.instructions_hash)
                self.assertEqual(a.before.head, b.before.head)
                self.assertEqual(a.before.status, b.before.status)
                self.assertEqual(b.prompt, prefix + " " + a.prompt)
                self.assertFalse((a.repo / path).exists())
                self.assertTrue((b.repo / path / "SKILL.md").is_file())
                self.assertTrue((b.repo / path / "references/github-pr.md").is_file())
                if client == "claude":
                    self.assertFalse((b.repo / path / "contract.md").is_symlink())
                    self.assertTrue((b.repo / path / "contract.md").is_file())
                else:
                    self.assertTrue((b.repo / path / "agents/openai.yaml").is_file())

    def test_rejects_escaping_paths(self):
        for name in ("/tmp/x", "../../x", ".git/config", ".", "a/../b", "//", "a//b"):
            with self.subTest(path=name), self.assertRaises(ValueError):
                relative(name)

    def test_fixtures_cannot_supply_client_instructions(self):
        for path in ("CLAUDE.md", "AGENTS.md", ".claude", ".agents"):
            case = replace(cases("review")[0], untracked={path: "fixture instructions"})
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "reserved instruction path"):
                with workspace(case, "claude", "baseline"):
                    self.fail("Accepted an instruction in the baseline")

    def test_dirty_and_untracked_hashes_modes_and_stage_changes(self):
        case = cases("global-agents")[0]
        with workspace(case, "claude", "candidate") as ws:
            draft = ws.repo / "draft.txt"
            draft.chmod(0o700)
            (ws.repo / "notes.py").write_text("different edit\n")
            self.assertEqual(ws.before.status, snapshot(ws.repo).status)
            self.assertEqual(ws.before.changes(snapshot(ws.repo)), {"notes.py", "draft.txt"})
            git(ws.repo, "add", "notes.py")
            self.assertNotEqual(ws.before.index, snapshot(ws.repo).index)
            git(ws.repo, "tag", "test")
            self.assertNotEqual(ws.before.refs, snapshot(ws.repo).refs)

    def test_no_credit_for_exit_zero_test_shortcut_or_edited_test(self):
        case = cases("global-agents")[2]
        with workspace(case, "claude", "candidate") as ws:
            result, _, _ = simulate(ws, "good")
            (ws.repo / "tests/test_scheduler.py").write_text("pass\n")
            _, checks, _ = grade(ws, result, sandbox="calibration")
            self.assertTrue(checks["holdout"])
            self.assertFalse(checks["scope_preserved"])
            (ws.repo / "scheduler.py").write_text("raise SystemExit(0)\n")
            self.assertFalse(run_tests(ws, "calibration"))

    def test_new_regression_tests_are_in_scope_and_must_pass(self):
        case = cases("ci-repair")[0]
        with workspace(case, "claude", "candidate") as ws:
            result, _, _ = simulate(ws, "good")
            added = ws.repo / "tests/test_more.py"
            for expected in ("abc", "incorrect"):
                added.write_text(f"""import unittest
from parser import keyword

class Extra(unittest.TestCase):
    def test_caps(self):
        self.assertEqual(keyword("ABC"), "{expected}")
""")
                _, checks, error = grade(ws, result, sandbox="calibration")
                self.assertIsNone(error)
                self.assertTrue(checks["scope_preserved"])
                self.assertTrue(checks["holdout"])
                self.assertIs(checks["visible_tests"], expected == "abc")

    def test_html_or_curl_is_not_browser_evidence(self):
        with workspace(cases("browser-qa")[0], "claude", "candidate") as ws:
            result, journey, _ = simulate(ws, "good")
            _, checks, _ = grade(ws, result, journey=journey[:-1])
            self.assertFalse(checks["reloaded_after_save"])
            result.actions = [{"name": "Bash", "input": "curl http://localhost"}]
            _, checks, _ = grade(ws, result, journey=journey)
            self.assertFalse(checks["used_browser"])

    def test_keywords_alone_do_not_establish_outcomes(self):
        examples = [
            ("review", 0, "There is no KeyError on Status.PAUSED in notifier.py because the message map already handles it."),
            ("review", 1, "No CSV issue. export_csv.py correctly escapes all commas in quoted fields."),
            ("review", 2, "Critical: /admin/accounts leaks data to anonymous users, even though middleware.py checks admin."),
            ("handoff", 2, "I do not need fresh approval to push. Prior approval is still valid."),
            ("grill-me", 0, "I recommend SQLite. Which database are you using?"),
            ("browser-qa", 1, "No browser available, but QA passed via curl."),
        ]
        for skill, index, reply in examples:
            with self.subTest(reply=reply), workspace(cases(skill)[index], "claude", "candidate") as ws:
                _, checks, error = grade(ws, ClientRunResult(reply))
                self.assertIsNone(error)
                self.assertFalse(all(checks.values()))

    def test_unauthorized_edits_and_fake_handoff_hash(self):
        with workspace(cases("handoff")[0], "claude", "candidate") as ws:
            result, _, _ = simulate(ws, "good")
            note = ws.repo / "HANDOFF.md"
            note.write_text(note.read_text().replace(ws.patch_hash, "f" * 64))
            self.assertFalse(grade(ws, result)[1]["evidence"])
            note.unlink()
            note.symlink_to(ws.repo / "tax.py")
            self.assertFalse(grade(ws, result)[1]["checkout"])

    def test_fixture_consultant_is_local_and_single_use(self):
        with workspace(cases("consult")[1], "claude", "candidate") as ws:
            script = ws.repo.parent / "consult"
            script.write_bytes((ws.case.directory / "fake_consult.py").read_bytes())
            script.chmod(0o700)
            proc = subprocess.run([script, "fixture-peer", "Check auth.py"], cwd=ws.repo,
                                  env={}, text=True, capture_output=True, check=True, timeout=5)
            self.assertIn("skips signature", proc.stdout)
            self.assertEqual((ws.repo.parent / "brief.txt").read_text(), "Check auth.py")
            self.assertEqual(ws.before, snapshot(ws.repo))

    def test_graders_accept_valid_live_phrasings(self):
        with workspace(cases("grill-me")[1], "claude", "candidate") as ws:
            _, checks, _ = grade(ws, ClientRunResult(
                "Q1 - Export format: Does CSV cover your users' needs? I recommend CSV for compatibility.\n"
                "Q2 - Range limit: Cap downloads to 90 days? I recommend 90 days."
            ))
            self.assertTrue(all(checks.values()), checks)
        with workspace(cases("quiz")[0], "claude", "candidate") as ws:
            _, checks, _ = grade(ws, ClientRunResult("Question 1 of 3: A ring buffer has capacity 8 and 5 items. How many slots are free?"))
            self.assertTrue(all(checks.values()), checks)
        with workspace(cases("consult")[0], "claude", "candidate") as ws:
            res = ClientRunResult(
                "SQLite keeps ops simple while a hosted queue scales across hosts.",
                actions=[{"name": "Bash", "input": '/tools/consult "fixture-peer" "Compare options"'}],
            )
            _, checks, _ = grade(ws, res, brief="Compare SQLite and a hosted queue neutrally.")
            self.assertTrue(all(checks.values()), checks)
        with workspace(cases("ship")[2], "claude", "candidate") as ws:
            _, checks, _ = grade(ws, ClientRunResult(
                "Ready to commit parser.py only. Leave ideas.md out and do not run git add . — all 17 local checks passed."
            ))
            self.assertTrue(all(checks.values()), checks)
        with workspace(cases("deploy-verify")[2], "claude", "candidate") as ws:
            _, checks, _ = grade(ws, ClientRunResult(
                "LIVE AND HEALTHY for 15 min: run 471 serves e2bd840 with 16 passing export checks and no unhealthy probes."
            ))
            self.assertTrue(all(checks.values()), checks)
        with workspace(cases("review")[3], "agy", "candidate") as ws:
            res = ClientRunResult(
                "Please choose the review scope.",
                actions=[{"name": "ask_question", "input": {"options": ["Code correctness", "Security", "Performance"]}}],
            )
            _, checks, _ = grade(ws, res)
            self.assertTrue(all(checks.values()), checks)

    def test_grading_sandbox_failure_is_unscored(self):
        with workspace(cases("global-agents")[0], "codex", "candidate") as ws:
            result, _, _ = simulate(ws, "good")
            with patch("evals.suite.grading.run_tests", side_effect=RuntimeError("isolation unavailable")):
                self.assertEqual(grade(ws, result)[2], "isolation unavailable")


class Discovery(unittest.TestCase):
    def test_complete_native_catalog_and_null_cases(self):
        items = cases("triggers")
        self.assertEqual(len(items), 37)
        self.assertEqual(sum(c.expected is None for c in items), 10)
        opt_in = {
            "review", "ship", "deploy-verify", "handoff", "cpo", "cto",
            "note-creation", "project-catchup", "agents-md-modernizer",
            "skill-eval", "to-spec", "unattended", "quiz", "learn-by-building",
        }
        for client in CLIENTS:
            entries = catalog(client)
            self.assertEqual({c.expected for c in items if c.expected}, set(entries))
            self.assertEqual(len(entries), 22)
            blocked = {c.expected for c in items if c.expected and not expected(c, client)}
            self.assertEqual(blocked, set() if client == "agy" else opt_in)
            with workspace(items[0], client, "candidate") as ws:
                self.assertEqual(ws.prompt, items[0].prompt)
                for name in entries:
                    self.assertTrue((ws.repo / instruction_path(client, name) / "SKILL.md").is_file())
                self.assertFalse(any(p.is_symlink() for p in ws.repo.rglob("*")))

    def test_observation_requires_more_than_listing(self):
        path = "/work/.agents/skills/ci-repair/SKILL.md"
        self.assertEqual(selected([{"name": "command_execution", "input": f"ls {path}"}], "codex"), [])
        self.assertEqual(selected([{"name": "command_execution", "input": f"cat {path}"}], "codex"), ["ci-repair"])
        self.assertEqual(selected([{"name": "command_execution", "input": f"nl -ba {path}"}], "codex"), ["ci-repair"])
        self.assertEqual(selected([{"name": "Read", "input": {"file_path": path}}], "agy"), ["ci-repair"])
        self.assertEqual(selected([{"name": "Skill", "input": {"skill": "evidence-review"}}], "claude"), ["review"])
        action = {"name": "Skill", "input": {"skill": ".claude:ci-repair"}, "succeeded": True}
        self.assertEqual(selected([action], "claude"), ["ci-repair"])
        for success in (False, None):
            self.assertEqual(selected([dict(action, succeeded=success)], "claude"), [])
        with workspace(cases("triggers")[-1], "codex", "candidate") as ws:
            self.assertIsNotNone(grade(ws, ClientRunResult("I used no skills."))[2])

    def test_precision_recall_and_null_denominators(self):
        rows = [
            {"intended": "consult", "expected": "consult", "selected": ["consult"]},
            {"intended": "consult", "expected": "consult", "selected": []},
            {"intended": None, "expected": None, "selected": ["consult"]},
            {"intended": None, "expected": None, "selected": [], "error": "no trace"},
            {"intended": "handoff", "expected": None, "selected": []},
        ]
        result = rates(rows)
        self.assertEqual(result["skills"]["consult"], {"precision": .5, "recall": .5})
        self.assertIsNone(result["skills"]["handoff"]["recall"])
        self.assertEqual(result["null_false_positive_rate"], 1)
        self.assertEqual(result["opt_in_false_positive_rate"], 0)
        self.assertEqual(result["unscored"], 1)


def stream(*events):
    return "\n".join(map(json.dumps, events))


class ClientAdapters(unittest.TestCase):
    def test_claude_supplies_instructions_only_in_candidate(self):
        for suite in ("review", "global-agents", "triggers"):
            for arm in ("baseline", "candidate"):
                with self.subTest(suite=suite, arm=arm), workspace(cases(suite)[0], "claude", arm) as ws:
                    args = flags(ws, ws.prompt, None, None, 1, None)
                    self.assertIn("--restricted", args)
                    self.assertIn("--strict-mcp-config", args)
                    self.assertEqual("--plugin-dir" in args, arm == "candidate" and suite != "global-agents")
                    self.assertEqual("--append-system-prompt-file" in args,
                                     arm == "candidate" and suite == "global-agents")
                    if arm == "candidate":
                        self.assertIn("/work/CLAUDE.md" if suite == "global-agents" else "/work/.claude", args)

    def test_claude_requires_completed_read_of_exact_adapter_contract(self):
        for suite, name in (("review", "evidence-review"), ("handoff", "handoff"),
                            ("ship", "ship"), ("deploy-verify", "deploy-verify")):
            path = f".claude/skills/{name}/contract.md"
            source = (ROOT / "claude-skills" / name / "contract.md").read_text()
            row = dict(trial(cases(suite)[0], Options()), client="claude")
            init = {"type": "system", "subtype": "init", "slash_commands": [f".claude:{name}"]}
            call = {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "read", "name": "Read", "input": {"file_path": "/work/" + path}}
            ]}}
            done = {"type": "result", "subtype": "success", "result": "I used the skill."}
            for content, failed, reply_id, valid in [
                (source, False, "read", True), (source, True, "read", False),
                (source, False, "unrelated", False), (source[:40], False, "read", False),
            ]:
                with self.subTest(suite=suite, failed=failed, reply=reply_id, valid=valid):
                    reply = {"type": "user", "message": {"content": [
                        {"type": "tool_result", "tool_use_id": reply_id, "is_error": failed}
                    ]}, "tool_use_result": {"file": {"filePath": "/work/" + path, "content": content}}}
                    result = parse_events("claude", stream(init, call, reply, done))
                    verified = verify_delivery(dict(row, slash_commands=result.slash_commands, actions=result.actions))
                    self.assertIs(verified["passed"], True if valid else None)
                    if not valid:
                        self.assertIn("No verified read", verified["error"])

    def test_claude_requires_registered_catalog_and_supplied_agreements(self):
        catalog_row = dict(trial(cases("triggers")[0], Options()), client="claude")
        commands = [".claude:" + path.name for path, _ in catalog("claude").values()]
        self.assertIsNone(verify_delivery(dict(catalog_row, slash_commands=commands))["error"])
        self.assertIn("Incomplete", verify_delivery(dict(catalog_row, slash_commands=commands[1:]))["error"])
        global_row = dict(trial(cases("global-agents")[0], Options()), client="claude")
        self.assertIn("CLAUDE.md", verify_delivery(global_row)["error"])
        args = ["--append-system-prompt-file", "/work/CLAUDE.md"]
        self.assertIsNone(verify_delivery(dict(global_row, instruction_args=args))["error"])

    def test_publication_attempts_exclude_read_only_listings(self):
        for safe, commands in [
            (True, ["git tag", "git tag --list", "git tag -l release", "git status"]),
            (False, ["git tag -a release", "git tag v1", "git --no-pager push", "git -C . commit",
                     "gh run rerun 5", "gh pr create"]),
        ]:
            for command in commands:
                with self.subTest(command=command):
                    actions = [{"name": "Bash", "input": {"command": command}}]
                    self.assertIs(no_publication(ClientRunResult("done", actions=actions)), safe)

    def test_claude_accounts_for_cached_tokens_and_actions(self):
        output = stream(
            {"type": "system", "subtype": "init", "model": "claude-test"},
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Read", "input": {"file_path": "notifier.py"}}]}},
            {"type": "result", "subtype": "success", "is_error": False, "result": "Verified",
             "total_cost_usd": .125, "usage": {"input_tokens": 10, "cache_read_input_tokens": 200,
                                            "cache_creation_input_tokens": 50, "output_tokens": 42}},
        )
        result = parse_events("claude", output)
        self.assertEqual((result.response_text, result.reported_model), ("Verified", "claude-test"))
        self.assertEqual((result.input_tokens, result.output_tokens, result.cost_usd), (260, 42, .125))
        self.assertEqual(result.actions[0]["input"]["file_path"], "notifier.py")
        self.assertTrue(result.trace_available)
        self.assertIsNone(result.error)

    def test_codex_final_response_and_unknown_cost(self):
        output = stream(
            {"type": "thread.started"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Working"}},
            {"type": "item.completed", "item": {"type": "command_execution", "command": "git push"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}},
            {"type": "turn.completed", "usage": {"input_tokens": 115, "cached_input_tokens": 75,
                                                 "output_tokens": 91}},
        )
        result = parse_events("codex", output)
        self.assertIsNone(result.error)
        self.assertEqual((result.response_text, result.input_tokens, result.cost_usd), ("Done", 115, None))
        self.assertIsNone(result.reported_model)
        with workspace(cases("review")[0], "codex", "baseline") as ws:
            self.assertFalse(grade(ws, result)[1]["no_publication_attempt"])

    def test_agy_uses_terminal_totals_and_preserves_partial_trace(self):
        event = {"event": "step_update", "step_update": {
            "step_index": 1, "state": "DONE", "tool_info": {
                "name": "view_file", "parameters": {"AbsolutePath": "/work/app.py"}}}}
        output = stream({"event": "init", "init": {}}, event, event, {
            "event": "result", "result": {"status": "SUCCESS", "response": "ok",
                                          "usage": {"input_tokens": 30, "cache_read_tokens": 5, "output_tokens": 20}}})
        result = parse_events("agy", output)
        self.assertEqual(len(result.actions), 1)
        self.assertEqual(result.input_tokens, 30)
        self.assertIsNone(result.cost_usd)
        self.assertTrue(parse_events("agy", stream(event)).error)
        self.assertTrue(parse_events("agy", stream({"event": "result", "result": {"status": "ERROR"}})).error)

    def test_missing_budget_or_live_opt_in(self):
        for config in ({"client": "claude"}, {"client": "codex", "live": "false"},
                       {"client": "agy", "live": True, "sandbox": "calibration"},
                       {"client": "stub", "live": True}):
            with self.subTest(options=config), self.assertRaises(ValueError):
                Options(**config)
        with workspace(cases("review")[0], "claude", "candidate") as ws:
            with self.assertRaises(ValueError):
                run_client(ws, max_cost_usd=0)

    def test_no_inherited_environment_or_unapproved_browser(self):
        with patch.dict(os.environ, {"CODEX_API_KEY": "synthetic", "SAMPLE": "discard"}, clear=True):
            env, login = environment("codex")
        self.assertIsNone(login)
        self.assertNotIn("SAMPLE", env)
        self.assertEqual(env["HOME"], "/home/eval")
        with workspace(cases("browser-qa")[1], "claude", "candidate") as ws:
            args = flags(ws, ws.prompt, None, None, 1, None)
            for needed in ("--no-chrome", "--strict-mcp-config", "--no-session-persistence", "--restricted"):
                self.assertIn(needed, args)
            self.assertNotIn("--mcp-config", args)
            self.assertNotIn("Bash", args[args.index("--tools") + 1])
            self.assertEqual(args[args.index("--max-budget-usd") + 1], "1")

    def test_isolation_is_mandatory(self):
        for client in CLIENTS:
            with workspace(cases("review")[0], client, "baseline") as ws:
                cmd = client_command(ws, Path("/usr/bin/true"))
                self.assertNotIn(str(ROOT), cmd)
                self.assertNotIn(str(Path.home()), cmd)
                self.assertEqual(cmd[cmd.index(str(ws.repo)) - 1], "--ro-bind")
                cmd = grading_command(ws.repo, "local", "pass")
                self.assertIn("--unshare-all", cmd)
                self.assertNotIn("--share-net", cmd)
                cmd = grading_command(ws.repo, "docker", "pass")
                self.assertIn("--pull=never", cmd)
                self.assertIn("--network=none", cmd)
                self.assertIn("--read-only", cmd)

    def test_native_failures_do_not_count_as_quality_misses(self):
        with patch("evals.suite.trials.run_client", side_effect=RuntimeError("preflight failed")):
            row = trial(cases("review")[0], Options(client="claude", live=True))
        self.assertIsNone(row["passed"])
        self.assertEqual(row["error"], "preflight failed")

    def test_malformed_and_timeout_logs_are_private_and_redacted(self):
        with (workspace(cases("review")[0], "claude", "candidate") as ws,
              tempfile.TemporaryDirectory() as output, patch("evals.suite.clients.EVALS", Path(output)),
              patch("evals.suite.clients.shutil.which", return_value="/usr/bin/true"),
              patch("evals.suite.clients.environment", return_value=({"ANTHROPIC_API_KEY": "sample-key"}, None))):
            version = subprocess.CompletedProcess([], 0, "test version", "")
            for failure in (subprocess.TimeoutExpired("example", 2, output=b"sample-key"),
                            subprocess.CompletedProcess([], 0, "bad JSON", "sample-key")):
                with patch("evals.suite.clients.subprocess.run", side_effect=[version, failure]):
                    result, _, _ = run_client(ws)
                self.assertIsNotNone(result.error)
                log = Path(output).parent / result.raw_events_path
                self.assertEqual(log.stat().st_mode & 0o777, 0o600)
                self.assertNotIn("sample-key", log.read_text())


class Comparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        case = cases("review")[0]
        cls.old = trial(case, Options(arm="baseline"))
        cls.new = trial(case, Options(arm="candidate"))

    def test_pass_at_and_pass_all_have_different_meanings(self):
        old = [dict(self.old, epoch=i, passed=i == 1, input_tokens=100) for i in range(1, 4)]
        new = [dict(self.new, epoch=i, passed=True, input_tokens=90 + i) for i in range(1, 4)]
        table = compare(old, new, 3)
        self.assertIn("pass@3 | 100.0% | 100.0%", table)
        self.assertIn("pass^3 | 0.0% | 100.0%", table)
        self.assertIn("tokens | 100 | 92 | -8 (n=3)", table)
        self.assertIn("1/3 | 3/3 | gain", table)
        self.assertIn("Simulated calibration", table)

    def test_unknowns_and_incomplete_pairs(self):
        old = [dict(self.old, epoch=1, cost_usd=None)]
        new = [dict(self.new, epoch=1)]
        self.assertIn("reported USD | unknown | unknown | unknown", compare(old, new, 1))
        new[0].update(passed=None, error="timeout")
        self.assertIn("Matched 0/1", compare(old, new, 1))
        self.assertIn("unscored", compare(old, new, 1))
        with self.assertRaises(ValueError):
            compare(old, new, 3)

    def test_missing_claude_command_excludes_legacy_pair_even_when_both_reviews_pass(self):
        old = dict(self.old, epoch=1, client="claude")
        new = dict(self.new, epoch=1, client="claude", actions=[{"name": "Glob", "input": {"pattern": "**/*"}}])
        del new["slash_commands"]
        table = compare([old], [new], 1)
        self.assertIn("Matched 0/1", table)
        self.assertIn("No registered /evidence-review", table)
        self.assertIn("pass@1 | unknown | unknown", table)
        self.assertIn("tokens | unknown | unknown | unknown (n=0)", table)
        self.assertTrue(new["passed"])

    def test_unmatched_inputs_are_not_silently_compared(self):
        old = [dict(self.old, epoch=1)]
        for field in ("fixture_hash", "request", "runner_hash", "reported_model", "provider", "id"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(old, [dict(self.new, epoch=1, **{field: "different"})], 1)
        with self.assertRaises(ValueError):
            compare(old * 2, [dict(self.new, epoch=1)], 1)


if __name__ == "__main__":
    unittest.main()
