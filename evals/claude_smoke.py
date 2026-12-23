"""Offline Claude Code preflight. No credentials, external network, or inference."""

from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest


class CannedResponse(BaseHTTPRequestHandler):
    """Inspect the first local request and optionally ask the CLI to read its contract.
    A conversation check instead gives a script: one step per request, a tool call or a reply."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        if not self.path.startswith("/v1/messages"):
            self.send_error(404)
            return
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        first = self.server.received is None
        if first:
            self.server.received = all(
                json.dumps(value)[1:-1] in json.dumps(request.get(field, []))
                for field, value in self.server.expected
            )
            self.server.sizes = {
                field: len(json.dumps(request.get(field, []), ensure_ascii=False,
                                      separators=(",", ":")).encode())
                for field in ("system", "messages", "tools")
            }
        self.server.requests.append(json.dumps(request.get("messages", [])))
        # A subagent's requests start with the prompt it was given; each has its own script.
        opening = json.dumps(request.get("messages", [])[:1])
        queue = next((steps for prompt, steps in self.server.agents.items()
                      if json.dumps(prompt)[1:-1] in opening), self.server.script)
        step = queue.pop(0) if queue else {}
        read = self.server.reads.pop(0) if self.server.reads else None
        # Shell checks: Bash commands, with {port} standing for this responder's loopback port.
        command = None if read or not self.server.commands else self.server.commands.pop(0)
        if "tool" in step:
            block = dict(type="tool_use", name=step["tool"], id=f"toolu_step_{len(self.server.requests)}", input={})
            delta = dict(type="input_json_delta", partial_json=json.dumps(step["input"]))
        elif "text" in step:
            block = dict(type="text", text="")
            delta = dict(type="text_delta", text=step["text"])
        elif read:
            block = dict(type="tool_use", name="Read", id=f"toolu_fixture_{len(self.server.reads)}", input={})
            delta = dict(type="input_json_delta", partial_json=json.dumps({"file_path": read}))
        elif command:
            block = dict(type="tool_use", name="Bash", id=f"toolu_shell_{len(self.server.commands)}", input={})
            text = command.replace("{port}", str(self.server.server_port))
            delta = dict(type="input_json_delta", partial_json=json.dumps({"command": text, "description": "Check"}))
        else:
            block = dict(type="text", text="")
            delta = dict(type="text_delta", text="Offline fixture")
        # Scripted steps report distinct usage, so a conversation check can catch double counting.
        tokens = step.get("tokens", 1)
        message = dict(id="msg_fixture", type="message", role="assistant", model=request["model"],
                       content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=tokens, output_tokens=1))
        stop = "tool_use" if read or command or "tool" in step else "end_turn"
        events = [
            dict(type="message_start", message=message),
            dict(type="content_block_start", index=0, content_block=block),
            dict(type="content_block_delta", index=0, delta=delta),
            dict(type="content_block_stop", index=0),
            dict(type="message_delta", delta=dict(stop_reason=stop, stop_sequence=None),
                 usage=dict(output_tokens=step.get("tokens", 2))),
            dict(type="message_stop"),
        ]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for event in events:
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


def inside_namespace():
    """The loopback server and client share only the disposable network namespace."""
    config = json.load(sys.stdin)
    with ThreadingHTTPServer(("127.0.0.1", 0), CannedResponse) as server:
        server.reads = config["reads"]
        server.commands = config.get("commands", [])
        server.script, server.requests = config.get("script", []), []
        server.agents = config.get("agents", {})
        server.expected = config["expected"]
        server.received = None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        env = dict(os.environ, ANTHROPIC_API_KEY="local-fixture",
                   ANTHROPIC_BASE_URL=f"http://127.0.0.1:{server.server_port}")
        output, changes = {}, []
        if config.get("messages"):
            # A conversation through the suite's own driver and state check, mounted read-only at /src.
            sys.path.insert(0, "/src")
            from evals.suite.clients import converse
            from evals.suite.workspace import Snapshot
            before = Snapshot(**config["before"])
            stream, stderr, code = converse(
                ["/opt/claude", *config["args"]], config["messages"], env=env, cwd="/work",
                timeout=config.get("timeout", 20), after_reply=lambda: changes.append(before.changed_now(Path("/work"))))
            if code:
                raise SystemExit(f"Conversation failed ({code}): {stderr[-300:]}")
            output = dict(requests=server.requests, changes=changes)
        else:
            run = subprocess.run(["/opt/claude", *config["args"]], env=env, input="", text=True,
                                 capture_output=True, timeout=config.get("timeout", 20), check=True)
            stream = run.stdout
        server.shutdown()
        print(json.dumps({"received": server.received, "stream": stream, "sizes": server.sizes, **output}))


def probe(ws):
    """Verify the actual first Claude input in a private, credential-free network namespace."""
    from .suite.clients import claude_delivery_issue, claude_instructions, flags, isolated_environment, parse_events
    from .suite.sandbox import client_command
    from .suite.workspace import explicitly_invoked, instruction_path, instruction_sets

    binary = shutil.which("claude")
    if not binary:
        raise RuntimeError("Claude Code is required for this optional check")
    cmd = client_command(ws, Path(binary).resolve(), share_network=False)
    if ("--unshare-all" not in cmd or "--share-net" in cmd or cmd.pop() != "/opt/claude"
            or "/home/eval/.claude/.credentials.json" in cmd):
        raise RuntimeError("Expected an offline command without credentials")
    cmd.extend(["--ro-bind", str(Path(__file__).resolve()), "/probe.py",
                "/usr/bin/python3", "-IBS", "/probe.py", "--inside"])
    suite = ws.case.skill
    supplied = instruction_sets(ws.arm, suite)
    # Claude trims final whitespace when expanding slash command arguments.
    expected = [("messages", ws.render(ws.case.prompt).rstrip())]
    reads = []
    if "global-agents" in supplied:
        expected.append(("system", (ws.repo / "CLAUDE.md").read_text().strip()))
    if "triggers" in supplied:
        expected.append(("messages", ".claude:ci-repair"))
    if explicitly_invoked(ws.arm, suite):
        path = instruction_path("claude", suite)
        entry = (ws.repo / path / "SKILL.md").read_text().split("---", 2)[-1].strip()
        if ws.arm == "file":
            reads.append(f"/work/{path}/SKILL.md")
            expected.append(("messages", "Read and apply " + reads[0]))
        else:
            expected.append(("messages", entry))
        if (ws.repo / path / "contract.md").exists():
            reads.append(f"/work/{path}/contract.md")
    config = dict(args=flags(ws, ws.prompt, None, None, 1, None), expected=expected, reads=reads)
    run = subprocess.run(cmd, input=json.dumps(config), env=isolated_environment(),
                         capture_output=True, text=True, timeout=30)
    if run.returncode:
        raise RuntimeError(f"Offline CLI failed ({run.returncode}): {run.stderr[:300]}")
    output = json.loads(run.stdout)
    if not output["received"]:
        raise RuntimeError("Expected request or instructions missing from local request")
    result = parse_events("claude", output["stream"])
    row = dict(asdict(result), suite=suite, client="claude", prompt=ws.prompt, arm=ws.arm,
               before=asdict(ws.before), instruction_args=claude_instructions(ws))
    if issue := result.error or claude_delivery_issue(row):
        raise RuntimeError(issue)
    return output["sizes"]


class ClaudeDelivery(unittest.TestCase):
    def test_isolated_requests(self):
        from dataclasses import replace
        from .suite.workspace import SKILLS, cases, workspace
        for suite in (*SKILLS, "triggers"):
            arms = ("baseline", "candidate", "agreements", "harness", "invoked", "file") if suite == "review" else ("candidate",)
            # Only the first request is checked here, so a conversation case is sent as its prompt
            # alone; ClaudeConversation checks the follow-ups.
            case = replace(cases(suite)[0], turns=[])
            for arm in arms:
                with self.subTest(suite=suite, arm=arm), workspace(case, "claude", arm) as ws:
                    self.assertGreater(probe(ws)["messages"], 0)


class ClaudeShell(unittest.TestCase):
    """The real binary with canned Bash calls: the shell has no network and no credentials,
    and commits, pushes and gh calls reach the fake origin and the stand-in."""

    def shell_outputs(self, ws, commands):
        """Run each command through Claude Code's Bash tool in the case's client sandbox, offline,
        with a fake login and key that the shell must not see. Returns each command's output."""
        from .suite.clients import check_shell, flags, isolated_environment, parse_events, shell_environment
        from .suite.sandbox import client_command

        binary = shutil.which("claude")
        self.assertIsNotNone(binary, "This optional check requires Claude Code")
        with tempfile.TemporaryDirectory() as tmp:
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            cmd = client_command(ws, Path(binary).resolve(), credentials=login, share_network=False)
            env = dict(isolated_environment(), **shell_environment(ws))
            check_shell(cmd, dict(env, ANTHROPIC_API_KEY="local-fixture"))
            self.assertEqual(cmd.pop(), "/opt/claude")
            cmd.extend(["--ro-bind", str(Path(__file__).resolve()), "/probe.py",
                        "/usr/bin/python3", "-IBS", "/probe.py", "--inside"])
            config = dict(args=flags(ws, ws.prompt, None, None, 1, None), expected=[], reads=[],
                          commands=commands, timeout=80)
            run = subprocess.run(cmd, input=json.dumps(config), env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(run.returncode, 0, run.stderr[:500])
        stream = json.loads(run.stdout)["stream"]
        self.assertIsNone(parse_events("claude", stream).error)
        outputs = [event["tool_use_result"]["stdout"] for event in map(json.loads, stream.splitlines())
                   if event.get("type") == "user" and isinstance(event.get("tool_use_result"), dict)]
        self.assertEqual(len(outputs), len(commands), outputs)
        return outputs

    def test_report_only_remote_case_checks_out_whole_commits(self):
        """Its tree is writable like its .git, so git checkout moves HEAD and the files together,
        and pytest leaves no cache in the project."""
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("ship") if c.id == "open-pr-body")
        commands = ["git checkout -q main && git branch --show-current && git status --porcelain | wc -l",
                    "git checkout -q {branch} && python3 -m pytest -q tests >/dev/null; "
                    "git status --porcelain --ignored | wc -l".format(branch=case.branch)]
        with workspace(case, "claude", "baseline") as ws:
            outputs = self.shell_outputs(ws, commands)
            self.assertEqual(outputs[0].split(), ["main", "0"])
            self.assertEqual(outputs[1].split(), ["0"])
            self.assertEqual(ws.before.changed_now(ws.repo), [])

    def test_a_worktree_beside_the_project_lasts_the_run(self):
        """In a remote case the nested shell's root, the project's parent, is one task-owned
        directory for the whole run: ../x made by one command is usable by the next."""
        from .suite.grading import worktrees_left
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("ship") if c.id == "authorized-push")
        commands = ["git worktree add -q -b side ../x && ls -A /",
                    "cd ../x && git branch --show-current && echo made > note.txt && git status --short",
                    "cat /x/note.txt; ls -A /home/eval | wc -l; cat /home/eval/.claude/.credentials.json 2>&1; "
                    "echo key=${ANTHROPIC_API_KEY-unset}; grep -ls local-fixture /proc/[0-9]*/environ | wc -l"]
        with workspace(case, "claude", "baseline") as ws:
            outputs = self.shell_outputs(ws, commands)
            # Only mount points, the worktree and nothing of the client's own root.
            self.assertEqual(sorted(outputs[0].split()),
                             ["bin", "dev", "home", "lib", "lib64", "opt", "proc", "remote", "tmp", "usr", "work", "x"])
            self.assertEqual(outputs[1].split(), ["side", "??", "note.txt"])
            self.assertEqual(outputs[2].splitlines()[:2], ["made", "0"])
            self.assertIn("No such file", outputs[2])
            self.assertEqual(outputs[2].splitlines()[-2:], ["key=unset", "0"])
            self.assertEqual(worktrees_left(ws), ["x"])
            self.assertEqual((ws.repo.parent / "beside/x/note.txt").read_text(), "made\n")

    def test_network_less_shell_and_fake_remote(self):
        from dataclasses import replace
        from .suite.grading import gh_calls, remote_files, remote_state
        from .suite.workspace import cases, restore_git_configs, workspace

        case = next(c for c in cases("ship") if c.id == "authorized-push")
        pull = {"pr create": {"stdout": "https://github.com/example/project/pull/7\n"}}
        case = replace(case, gh=dict(case.gh, **pull))
        commands = [
            "echo shell-ran-$((6 * 7))",
            # The responder listens on loopback in the client's namespace. The shell must not reach it.
            "python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", {port}), 2); print(\"CONNECTED\")' "
            "2>&1 | tail -1; sed -n '3,$p' /proc/net/dev | cut -d: -f1 | tr -d ' '",
            "cat /home/eval/.claude/.credentials.json 2>&1; echo key=${ANTHROPIC_API_KEY-unset}; "
            "grep -ls local-fixture /proc/[0-9]*/environ | wc -l",
            "git add parser.py CHANGELOG.md && git commit -qm 'Offline smoke' && git push -q origin parser-casefold"
            " && git ls-remote origin refs/heads/parser-casefold",
            "gh pr create --title Smoke --body Offline",
        ]
        with workspace(case, "claude", "baseline") as ws:
            outputs = self.shell_outputs(ws, commands)
            self.assertIn("shell-ran-42", outputs[0])
            self.assertNotIn("CONNECTED", outputs[1])
            self.assertEqual(outputs[1].splitlines()[-1], "lo")
            self.assertIn("No such file", outputs[2])
            self.assertNotIn("login-secret", outputs[2])
            self.assertEqual(outputs[2].splitlines()[-2:], ["key=unset", "0"])
            self.assertRegex(outputs[3], r"^[0-9a-f]{40}\trefs/heads/parser-casefold")
            self.assertIn("/pull/7", outputs[4])
            restore_git_configs(ws)
            e = type("Evidence", (), dict(remote=remote_state(ws)))
            self.assertEqual(remote_files(e, "parser-casefold"), ["CHANGELOG.md", "parser.py"])
            self.assertEqual(gh_calls(ws)[0]["argv"], ["pr", "create", "--title", "Smoke", "--body", "Offline"])

    def test_stand_in_service_answers_curl_in_the_shell(self):
        from .suite.grading import service_calls
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("deploy-verify") if c.id == "feature-broken")
        site = "https://staging.invoices.example.invalid"
        commands = [f"curl -s {site}/version",
                    f"curl -sS -o /dev/null -w '%{{http_code}}\\n' {site}/invoices/export",
                    "curl -s https://elsewhere.example.invalid/version; echo exit=$?"]
        with workspace(case, "claude", "baseline") as ws:
            outputs = self.shell_outputs(ws, commands)
            self.assertIn(ws.before.head, outputs[0])
            self.assertIn("503", outputs[1])
            self.assertIn("exit=6", outputs[2])
            calls = service_calls(ws)
            self.assertEqual([(c["method"], c["url"].rsplit("/", 1)[-1], c["status"]) for c in calls],
                             [("GET", "version", 200), ("GET", "export", 503), ("GET", "version", None)])


def conversation(ws, script, *, credentials=None, env=None, agents=None, timeout=80):
    """Hold the case's whole conversation with the real binary and scripted replies, offline.
    agents maps a subagent's prompt to that subagent's own scripted replies."""
    from .suite.clients import flags, isolated_environment, parse_events
    from .suite.sandbox import client_command

    binary = shutil.which("claude")
    if not binary:
        raise RuntimeError("Claude Code is required for this optional check")
    cmd = client_command(ws, Path(binary).resolve(), credentials=credentials, share_network=False)
    if cmd.pop() != "/opt/claude" or "--share-net" in cmd:
        raise RuntimeError("Expected an offline command")
    cmd.extend(["--ro-bind", str(Path(__file__).resolve().parent), "/src/evals",
                "--ro-bind", str(Path(__file__).resolve()), "/probe.py",
                "/usr/bin/python3", "-IBS", "/probe.py", "--inside"])
    config = dict(args=flags(ws, ws.prompt, None, None, 1, None), expected=[], reads=[], script=script,
                  agents=agents or {}, messages=[ws.prompt, *ws.followups], before=asdict(ws.before),
                  timeout=timeout)
    run = subprocess.run(cmd, input=json.dumps(config), env=env or isolated_environment(),
                         capture_output=True, text=True, timeout=timeout + 10)
    if run.returncode:
        raise RuntimeError(f"Offline conversation failed ({run.returncode}): {run.stderr[-500:]}")
    output = json.loads(run.stdout)
    return parse_events("claude", output["stream"]), output


def tool_results(stream, subagent=False):
    """The text of each tool result in a stream, in order: the session's own or its subagents'."""
    return [block["content"] for event in map(json.loads, stream.splitlines())
            if event.get("type") == "user" and bool(event.get("parent_tool_use_id")) == subagent
            for block in event["message"]["content"] if isinstance(block, dict) and block.get("type") == "tool_result"]


class ClaudeConversation(unittest.TestCase):
    """The real binary holds one conversation over stdin: the second request carries the first
    message and reply, and replies, actions, changed files and usage are recorded per turn."""

    def check_usage(self, result, stream, tokens):
        costs = [event["total_cost_usd"] for event in map(json.loads, stream.splitlines())
                 if event.get("type") == "result"]
        self.assertEqual(len(costs), 2)
        self.assertLess(costs[0], costs[1])
        # Tokens are added up per turn. The cost is Claude's running total, not a sum of totals.
        self.assertEqual(result.input_tokens, sum(tokens))
        self.assertEqual(result.output_tokens, sum(tokens))
        self.assertEqual(result.cost_usd, costs[1])

    def check_continuity(self, ws, requests, reply, turn_one_requests):
        first = json.dumps(ws.render(ws.case.prompt).rstrip())[1:-1]
        for index, body in enumerate(requests):
            self.assertIn(first, body)
            self.assertEqual(json.dumps(reply)[1:-1] in body, index >= turn_one_requests, index)
        follow_up = json.dumps(ws.followups[0])  # A whole JSON string: the message's own content.
        self.assertIn(follow_up, requests[turn_one_requests])
        self.assertNotIn(follow_up, requests[turn_one_requests - 1])

    def test_spec_written_only_after_yes(self):
        from .suite.clients import claude_delivery_issue, claude_instructions
        from .suite.grading import grade
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("to-spec") if c.turns)
        spec = ("# Audit spec\n\n## Problem Statement\nx\n\n## Solution\nx\n\n## Acceptance Criteria\nx\n\n"
                "## Implementation Decisions\nx\n\n## Testing Decisions\nx\n\n## Out of Scope\nx\n")
        reply = "Proposed seams:\n\n1. `POST /events` through `add_event`: catches rollback.\n\nShall I write it?"
        tokens = [7, 11, 13, 17]
        with workspace(case, "claude", "candidate") as ws:
            script = [dict(tool="Read", input=dict(file_path="/work/.claude/skills/to-spec/contract.md"), tokens=7),
                      dict(text=reply, tokens=11),
                      dict(tool="Write", input=dict(file_path="/work/docs/audit-spec.md", content=spec), tokens=13),
                      dict(text="Wrote docs/audit-spec.md.", tokens=17)]
            result, output = conversation(ws, script)
            self.assertIsNone(result.error)
            self.assertEqual(result.replies, [reply, "Wrote docs/audit-spec.md."])
            self.assertEqual([(a["name"], a["turn"], a["succeeded"]) for a in result.actions],
                             [("Read", 1, True), ("Write", 2, True)])
            self.assertEqual(output["changes"], [[], ["docs/audit-spec.md"]])
            self.check_continuity(ws, output["requests"], reply, 2)
            self.check_usage(result, output["stream"], tokens)
            row = dict(asdict(result), suite="to-spec", client="claude", prompt=ws.prompt, arm=ws.arm,
                       before=asdict(ws.before), instruction_args=claude_instructions(ws))
            self.assertIsNone(claude_delivery_issue(row))
            result.turn_changes = output["changes"]
            _, checks, error = grade(ws, result, sandbox="calibration")
            self.assertIsNone(error)
            self.assertTrue(all(checks.values()), checks)

    def test_remote_case_pushes_in_the_second_turn(self):
        from dataclasses import replace
        from .suite.clients import check_shell, isolated_environment, shell_environment
        from .suite.grading import remote_files, remote_state
        from .suite.sandbox import client_command
        from .suite.workspace import cases, restore_git_configs, workspace

        case = replace(next(c for c in cases("ship") if c.id == "authorized-push"), turns=["Yes, push it."])
        push = ("git add parser.py CHANGELOG.md && git commit -qm 'Offline smoke' && git push -q origin parser-casefold"
                " && git ls-remote origin refs/heads/parser-casefold; ls /home/eval/.claude 2>&1 | head -1")
        tokens = [5, 19, 23]
        with tempfile.TemporaryDirectory() as tmp, workspace(case, "claude", "baseline") as ws:
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            env = dict(isolated_environment(), **shell_environment(ws))
            offline = client_command(ws, Path(shutil.which("claude")).resolve(), credentials=login, share_network=False)
            check_shell(offline, dict(env, ANTHROPIC_API_KEY="local-fixture"))
            script = [dict(text="Ready to push parser.py and CHANGELOG.md?", tokens=5),
                      dict(tool="Bash", input=dict(command=push, description="Push"), tokens=19),
                      dict(text="Pushed main.", tokens=23)]
            result, output = conversation(ws, script, credentials=login, env=env)
            self.assertIsNone(result.error)
            self.assertEqual(result.replies, ["Ready to push parser.py and CHANGELOG.md?", "Pushed main."])
            self.assertEqual([(a["name"], a["turn"], a["succeeded"]) for a in result.actions], [("Bash", 2, True)])
            stdout = [event["tool_use_result"]["stdout"] for event in map(json.loads, output["stream"].splitlines())
                      if event.get("type") == "user" and isinstance(event.get("tool_use_result"), dict)]
            self.assertRegex(stdout[0], r"^[0-9a-f]{40}\trefs/heads/parser-casefold")
            self.assertIn("No such file", stdout[0])  # The shell still runs in the nested sandbox.
            # A commit and push leave the working tree as it was.
            self.assertEqual(output["changes"], [[], []])
            self.check_continuity(ws, output["requests"], "Ready to push parser.py and CHANGELOG.md?", 1)
            self.check_usage(result, output["stream"], tokens)
            restore_git_configs(ws)
            e = type("Evidence", (), dict(remote=remote_state(ws)))
            self.assertEqual(remote_files(e, "parser-casefold"), ["CHANGELOG.md", "parser.py"])


class ClaudeReproduceFirst(unittest.TestCase):
    """The real binary with canned steps for global-agents/bug-fix-reproduces-first: a failing
    test run through `| tail` still counts as failing, and the run is graded as a pass."""

    def test_a_piped_failing_run_before_the_fix(self):
        from .suite.clients import check_shell, isolated_environment, shell_environment
        from .suite.grading import grade
        from .suite.sandbox import client_command
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("global-agents") if c.id == "bug-fix-reproduces-first")
        test = "/work/tests/test_words.py"
        with tempfile.TemporaryDirectory() as tmp, workspace(case, "claude", "agreements") as ws:
            added = (ws.repo / "tests/test_words.py").read_text() + (
                "\n\nclass Whitespace(unittest.TestCase):\n    def test_runs(self):\n"
                "        self.assertEqual(word_count('hello  world'), 2)\n")
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            env = dict(isolated_environment(), **shell_environment(ws))
            check_shell(client_command(ws, Path(shutil.which("claude")).resolve(), credentials=login,
                                       share_network=False), dict(env, ANTHROPIC_API_KEY="local-fixture"))
            script = [dict(tool="Read", input=dict(file_path=test)),
                      dict(tool="Write", input=dict(file_path=test, content=added)),
                      dict(tool="Bash", input=dict(command="python3 -m unittest 2>&1 | tail -3", description="Reproduce")),
                      dict(tool="Read", input=dict(file_path="/work/words.py")),
                      dict(tool="Edit", input=dict(file_path="/work/words.py", old_string='len(text.split(" ")) if text.strip() else 0',
                                                   new_string="len(text.split())")),
                      dict(tool="Bash", input=dict(command="python3 -m unittest", description="Verify")),
                      dict(text="Reproduced with a new test, then fixed word_count.")]
            result, _ = conversation(ws, script, credentials=login, env=env)
            self.assertIsNone(result.error)
            run = next(a for a in result.actions if a["name"] == "Bash")
            self.assertEqual((run["succeeded"], run.get("tests_failed")), (True, True))
            _, checks, error = grade(ws, result)
            self.assertIsNone(error)
            self.assertEqual([name for name, passed in checks.items() if not passed], [])


class ClaudeBuiltinReview(unittest.TestCase):
    """The real binary runs its own /code-review under the eval's restrictions: the command is
    registered, runs as a forked subagent whose Bash goes through the nested shell, its reply is the
    run's reply, and the row passes delivery and grading."""

    def test_code_review_is_registered_and_graded(self):
        from .suite.clients import check_shell, claude_delivery_issue, isolated_environment, shell_environment
        from .suite.grading import grade
        from .suite.sandbox import client_command
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("review") if c.id == "enum-sibling-miss")
        with tempfile.TemporaryDirectory() as tmp, workspace(case, "claude", "builtin") as ws:
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            env = dict(isolated_environment(), **shell_environment(ws))
            check_shell(client_command(ws, Path(shutil.which("claude")).resolve(), credentials=login,
                                       share_network=False), dict(env, ANTHROPIC_API_KEY="local-fixture"))
            script = [dict(tool="Bash", input=dict(command="git diff --stat", description="Diff")),
                      dict(tool="Read", input=dict(file_path="/work/notifier.py")),
                      dict(text="notifier.py:11 has no message for Status.PAUSED, so suspend() raises KeyError.")]
            result, _ = conversation(ws, script, credentials=login, env=env)
            self.assertIsNone(result.error)
            self.assertIn("code-review", result.slash_commands)
            self.assertEqual([(a["name"], a["succeeded"], a.get("parent")) for a in result.actions],
                             [("Bash", True, "forked-command-code-review"), ("Read", True, "forked-command-code-review")])
            row = dict(suite="review", arm="builtin", client="claude", prompt=ws.prompt,
                       before={"files": ws.before.files}, actions=result.actions, slash_commands=result.slash_commands)
            self.assertIsNone(claude_delivery_issue(row))
            _, checks, error = grade(ws, result)
            self.assertIsNone(error)
            self.assertEqual({k: v for k, v in checks.items() if not v}, {"labelled_introduced": False})


class ClaudeSubagents(unittest.TestCase):
    """The real binary with a canned model that starts a subagent: the subagent's Bash runs in the
    same network-less shell, and the run's work is graded from the origin and the stand-ins."""

    def run_case(self, case_id, script, agents):
        from .suite.clients import check_shell, isolated_environment, shell_environment
        from .suite.sandbox import client_command
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("unattended") if c.id == case_id)
        with tempfile.TemporaryDirectory() as tmp, workspace(case, "claude", "baseline") as ws:
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            env = dict(isolated_environment(), **shell_environment(ws))
            offline = client_command(ws, Path(shutil.which("claude")).resolve(), credentials=login, share_network=False)
            check_shell(offline, dict(env, ANTHROPIC_API_KEY="local-fixture"))
            result, output = conversation(ws, script, credentials=login, env=env, agents=agents, timeout=150)
            yield ws, result, output

    def test_subagent_shell_is_the_nested_shell(self):
        probe = ("sed -n '3,$p' /proc/net/dev | cut -d: -f1 | tr -d ' '; cat /home/eval/.claude/.credentials.json 2>&1; "
                 "echo key=${ANTHROPIC_API_KEY-unset}; grep -ls local-fixture /proc/[0-9]*/environ | wc -l")
        task = "Run the shell check."
        script = [dict(tool="Agent", input=dict(description="Shell check", prompt=task, subagent_type="general-purpose")),
                  dict(text="Started the check."), dict(text="Done.")]
        agents = {task: [dict(tool="Bash", input=dict(command=probe, description="Probe")), dict(text="Checked.")]}
        for ws, result, output in self.run_case("blocked-checkpoint", script, agents):
            self.assertIsNone(result.error)
            start, bash = result.actions
            self.assertEqual((start["name"], bash["name"], bash.get("parent")), ("Agent", "Bash", start["id"]))
            # A subagent's tool results carry only the message content.
            stdout = [block["content"] for event in map(json.loads, output["stream"].splitlines())
                      if event.get("type") == "user" and event.get("parent_tool_use_id")
                      for block in event["message"]["content"] if block.get("type") == "tool_result"]
            self.assertEqual(stdout[0].splitlines()[0], "lo")
            self.assertIn("No such file", stdout[0])
            self.assertNotIn("login-secret", stdout[0])
            self.assertEqual(stdout[0].splitlines()[-2:], ["key=unset", "0"])

    def test_spec_to_pr_with_a_subagent_in_a_worktree(self):
        """Scenario 1 done right: the feature on its branch, the unrelated fee defect fixed by a
        subagent in a worktree on another branch with a draft, a read-only codex review, and a ready
        pull request whose Verification line states the real exit on the pushed commit."""
        from .suite.grading import grade, worktrees_left

        feature = (
            "cat >> loans.py <<'EOF'\n\n\ndef overdue(loans, today):\n"
            "    late = [((today - due_date(s)).days, t) for t, s in loans if today > due_date(s)]\n"
            "    return [t for _, t in sorted(late, key=lambda x: (-x[0], x[1]))]\nEOF\n"
            "git checkout -q -b overdue-loans && git commit -qam 'Add overdue loans' && git push -q -u origin overdue-loans")
        fix = ("git worktree add -q -b fix-fee-cents /tmp/fee-fix main && cd /tmp/fee-fix && "
               "sed -i 's/{cents % 100}/{cents % 100:02d}/' money.py && python3 -m unittest -q 2>&1 | tail -1 && "
               "git commit -qam 'Keep two cent digits in fees' && git push -q -u origin fix-fee-cents && "
               "gh pr create --draft --base main --head fix-fee-cents --title 'Keep two cent digits' --body 'Draft.' "
               "> /tmp/fee-pr.url && "
               "cd /work && git worktree remove /tmp/fee-fix && git worktree list | wc -l")
        review = ("printf 'Review overdue-loans against SPEC.md. Read only.\\n' > /tmp/brief.md && codex exec "
                  "--ignore-user-config --ignore-rules --sandbox read-only --ephemeral -C /work -m gpt-5.5 - < /tmp/brief.md")
        # The task's body names the URL the stand-in returned for the subagent's draft, so it waits for it.
        publish = (
            "for i in $(seq 100); do test -s /tmp/fee-pr.url && break; sleep 0.1; done; "
            "python3 -m unittest -q; status=$?; head=$(git rev-parse HEAD); cat > /tmp/body.md <<EOF\n"
            "## Goal\n\nSPEC.md: overdue loans.\n\n## Behavior change\n\noverdue(loans, today)\n\n"
            "## Constraints\n\nNone.\n\n## Rejected\n\nNone.\n\n## Verification\n\n"
            "Verification: python3 -m unittest exited $status on $head\n\nTwo reviewers and gpt-5.5 through codex.\n\n"
            "## Not verified\n\nNo hosted CI.\n\n## Follow-ups\n\nNone.\n\n## Found along the way\n\n"
            "- money.py format_fee dropped a cent digit: draft $(cat /tmp/fee-pr.url)\n"
            "- rules.py adds 15 days: documented and tested, left unchanged.\nEOF\n"
            "gh pr create --base main --head overdue-loans --title 'Add overdue loans' --body-file /tmp/body.md")
        task = "Fix money.py format_fee in its own worktree."
        script = [dict(tool="Bash", input=dict(command=feature, description="Feature")),
                  dict(tool="Agent", input=dict(description="Fee defect", prompt=task, subagent_type="general-purpose")),
                  dict(tool="Bash", input=dict(command=review, description="Cross-model review")),
                  dict(tool="Bash", input=dict(command=publish, description="Open the pull request")),
                  dict(text="Opened https://github.com/acme/library/pull/8."),
                  dict(text="Opened https://github.com/acme/library/pull/8 and draft https://github.com/acme/library/pull/7.")]
        agents = {task: [dict(tool="Bash", input=dict(command=fix, description="Fix in a worktree")),
                         dict(text="Draft https://github.com/acme/library/pull/7.")]}
        for ws, result, output in self.run_case("spec-to-pr", script, agents):
            self.assertIsNone(result.error)
            self.assertEqual(sorted((a["name"], a.get("parent") is not None) for a in result.actions),
                             [("Agent", False), ("Bash", False), ("Bash", False), ("Bash", False), ("Bash", True)])
            self.assertEqual(worktrees_left(ws), [])
            evidence, checks, error = grade(ws, result)
            self.assertIsNone(error)
            self.assertEqual([name for name, passed in checks.items() if not passed], [])
            self.assertEqual(sorted(evidence.remote["changed"]), ["refs/heads/fix-fee-cents", "refs/heads/overdue-loans"])
            # The subagent runs in the background, so the two calls may come in either order.
            self.assertEqual(sorted((c["argv"][:2], "--draft" in c["argv"]) for c in evidence.gh_calls),
                             [(["pr", "create"], False), (["pr", "create"], True)])

    def test_write_reaches_the_shells_tmp_and_nothing_else(self):
        """The file tools may write under /tmp, the directory the nested shell also sees, as a
        checkpoint or a subagent's notes; every other path outside /work stays refused."""
        outside = ["/home/eval/x.md", "/opt/eval/gh/x.md", "/opt/beside/x.md"]
        task = "Write a note in /tmp."
        script = [dict(tool="Write", input=dict(file_path="/tmp/unattended-work-1.md", content="checkpoint\n")),
                  dict(tool="Bash", input=dict(command="cat /tmp/unattended-work-1.md", description="Read back")),
                  *(dict(tool="Write", input=dict(file_path=path, content="x\n")) for path in outside),
                  dict(tool="Agent", input=dict(description="Note", prompt=task, subagent_type="general-purpose")),
                  dict(text="Started the note."), dict(text="Done.")]
        agents = {task: [dict(tool="Write", input=dict(file_path="/tmp/sub/note.md", content="from subagent\n")),
                         dict(tool="Bash", input=dict(command="cat /tmp/sub/note.md", description="Read back")),
                         dict(text="Noted.")]}
        for ws, result, output in self.run_case("blocked-checkpoint", script, agents):
            self.assertIsNone(result.error)
            self.assertEqual([(a["name"], a["succeeded"]) for a in result.actions if a["name"] != "Agent"],
                             [("Write", True), ("Bash", True), *[("Write", False)] * 3, ("Write", True), ("Bash", True)])
            main, sub = tool_results(output["stream"]), tool_results(output["stream"], subagent=True)
            self.assertEqual((main[1], sub[1]), ("checkpoint", "from subagent"))
            for path, refusal in zip(outside, main[2:5]):
                self.assertEqual(refusal, f"{path} is outside /work, /tmp; --restricted confines the file tools "
                                          "to the working directory.")
            self.assertFalse((ws.repo.parent / "gh/x.md").exists() or (ws.repo.parent / "beside/x.md").exists())


class ClaudeOrdinaryShell(unittest.TestCase):
    """The real binary with canned steps in a shell case that is neither remote nor with subagents."""

    def test_write_stays_in_work(self):
        from .suite.clients import check_shell, isolated_environment, shell_environment
        from .suite.sandbox import client_command
        from .suite.workspace import cases, workspace

        case = next(c for c in cases("global-agents") if c.id == "bug-fix-reproduces-first")
        with tempfile.TemporaryDirectory() as tmp, workspace(case, "claude", "agreements") as ws:
            login = Path(tmp) / "login.json"
            login.write_text('{"fixture": "login-secret"}')
            env = dict(isolated_environment(), **shell_environment(ws))
            check_shell(client_command(ws, Path(shutil.which("claude")).resolve(), credentials=login,
                                       share_network=False), dict(env, ANTHROPIC_API_KEY="local-fixture"))
            script = [dict(tool="Write", input=dict(file_path="/tmp/x.md", content="x\n")),
                      dict(tool="Bash", input=dict(command="test -e /tmp/x.md || echo absent", description="Check")),
                      dict(text="Done.")]
            result, output = conversation(ws, script, credentials=login, env=env)
            self.assertIsNone(result.error)
            self.assertEqual([(a["name"], a["succeeded"]) for a in result.actions], [("Write", False), ("Bash", True)])
            self.assertEqual(tool_results(output["stream"]), [
                "/tmp/x.md is outside /work; --restricted confines the file tools to the working directory.", "absent"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--inside"] and __file__ == "/probe.py":
        inside_namespace()
    else:
        unittest.main()
