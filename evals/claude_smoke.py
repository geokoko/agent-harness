"""Offline Claude Code preflight. No credentials, external network, or inference."""

from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import unittest


class CannedResponse(BaseHTTPRequestHandler):
    """Inspect the first local request and optionally ask the CLI to read its contract."""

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
        read = self.server.reads.pop(0) if self.server.reads else None
        if read:
            block = dict(type="tool_use", name="Read", id=f"toolu_fixture_{len(self.server.reads)}", input={})
            delta = dict(type="input_json_delta", partial_json=json.dumps({"file_path": read}))
        else:
            block = dict(type="text", text="")
            delta = dict(type="text_delta", text="Offline fixture")
        message = dict(id="msg_fixture", type="message", role="assistant", model=request["model"],
                       content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))
        events = [
            dict(type="message_start", message=message),
            dict(type="content_block_start", index=0, content_block=block),
            dict(type="content_block_delta", index=0, delta=delta),
            dict(type="content_block_stop", index=0),
            dict(type="message_delta", delta=dict(stop_reason="tool_use" if read else "end_turn",
                                                  stop_sequence=None), usage=dict(output_tokens=2)),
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
        server.expected = config["expected"]
        server.received = None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        env = dict(os.environ, ANTHROPIC_API_KEY="local-fixture",
                   ANTHROPIC_BASE_URL=f"http://127.0.0.1:{server.server_port}")
        run = subprocess.run(["/opt/claude", *config["args"]], env=env, input="", text=True,
                             capture_output=True, timeout=20, check=True)
        server.shutdown()
        print(json.dumps({"received": server.received, "stream": run.stdout, "sizes": server.sizes}))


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
        from .suite.workspace import SKILLS, cases, workspace
        for suite in (*SKILLS, "triggers"):
            arms = ("baseline", "candidate", "agreements", "harness", "invoked", "file") if suite == "review" else ("candidate",)
            for arm in arms:
                with self.subTest(suite=suite, arm=arm), workspace(cases(suite)[0], "claude", arm) as ws:
                    self.assertGreater(probe(ws)["messages"], 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["--inside"] and __file__ == "/probe.py":
        inside_namespace()
    else:
        unittest.main()
