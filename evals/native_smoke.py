"""Check initial Codex and Antigravity requests offline, using no personal configuration."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import unittest


class Responder(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        # Check the actual first request, retaining no prompt body or headers.
        first = self.server.found is None
        if first:
            body = json.dumps(request)
            self.server.found = [k for k, v in self.server.terms.items() if json.dumps(v)[1:-1] in body]
        elif self.server.read and self.server.marker in json.dumps(request):
            self.server.found.append("file_received")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if self.server.client == "codex":
            message = dict(type="message", id="msg_example", role="assistant", status="completed",
                           content=[dict(type="output_text", text="Offline fixture", annotations=[])])
            if self.server.command and first:
                # {port} stands for this responder's loopback port, which commands must not reach.
                command = json.dumps(dict(cmd=self.server.command.replace("{port}", str(self.server.server_port))))
                message = dict(type="function_call", id="call_shell", call_id="call_shell",
                               name="exec_command", arguments=command, status="completed")
            if self.server.read and first:
                command = json.dumps(dict(cmd="cat " + self.server.read))
                message = dict(type="function_call", id="call_file", call_id="call_file",
                               name="exec_command", arguments=command, status="completed")
            events = [
                dict(type="response.created", response=dict(id="resp_example", status="in_progress")),
                dict(type="response.output_item.done", output_index=0, item=message),
                dict(type="response.completed", response=dict(id="resp_example", status="completed",
                     output=[message], usage=dict(input_tokens=100, output_tokens=2, total_tokens=102))),
            ]
            for event in events:
                self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
        else:
            message = dict(role="model", parts=[dict(text="Offline fixture")])
            if self.server.read and first:
                message["parts"] = [dict(functionCall=dict(name="read_file", args=dict(Path=self.server.read)))]
            response = dict(candidates=[dict(content=message, finishReason="STOP")],
                            usageMetadata=dict(promptTokenCount=100, candidatesTokenCount=2, totalTokenCount=102))
            self.wfile.write(f"data: {json.dumps(response)}\n\n".encode())


def inside_namespace():
    client, args, prompt, terms, read, *command = json.load(sys.stdin)
    with ThreadingHTTPServer(("127.0.0.1", 0), Responder) as server:
        server.client, server.terms, server.found, server.read = client, terms, None, read
        server.command = command[0] if command else None
        server.marker = json.dumps(max(terms["body"].splitlines(), key=len))[1:-1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        if client == "codex":
            # All overrides are ephemeral arguments for this single offline process.
            args[1:1] = ["-c", 'model_provider="local_eval"', "-c",
                         'model_providers.local_eval={name="Local fixture",base_url="' + url +
                         '/v1",wire_api="responses",env_key="CODEX_API_KEY"}', "-m", "fixture-only"]
            env = dict(os.environ, CODEX_API_KEY="offline-example", OPENAI_BASE_URL=url + "/v1")
        else:
            env = dict(os.environ, GEMINI_API_KEY="offline-example",
                       GOOGLE_GEMINI_BASE_URL=url, GEMINI_API_BASE_URL=url)
        run = subprocess.run(["/opt/" + client, *args], env=env, input=prompt, capture_output=True,
                             text=True, check=True, timeout=25)
        server.shutdown()
        print(json.dumps(dict(found=server.found, stream=run.stdout)))


class NativeDelivery(unittest.TestCase):
    def check_client(self, client):
        from dataclasses import asdict
        from .suite.clients import flags, isolated_environment, parse_events, verify_delivery
        from .suite.sandbox import client_command
        from .suite.workspace import ROOT, cases, catalog, explicitly_invoked, file_request, workspace
        from .triggers.graders import selected

        binary = shutil.which(client)
        self.assertIsNotNone(binary, f"This optional check requires {client}")
        registry = catalog(client)
        for skill in registry:
            arms = ["baseline", "agreements", "harness", "candidate", "invoked", "file"] if skill == "review" else ["invoked"]
            for arm in arms:
                with self.subTest(client=client, skill=skill, arm=arm), workspace(cases(skill)[0], client, arm) as ws:
                    cmd = client_command(ws, Path(binary).resolve(), share_network=False)
                    self.assertIn("--unshare-all", cmd)
                    self.assertNotIn("--share-net", cmd)
                    self.assertEqual(cmd.pop(), "/opt/" + client)
                    cmd.extend(["--ro-bind", str(Path(__file__).resolve()), "/probe.py",
                                "/usr/bin/python3", "-IBS", "/probe.py", "--inside"])
                    args = flags(ws, ws.prompt, None, None, 1, None)
                    entry = (registry[skill][0] / "SKILL.md").read_text().split("---", 2)[-1].strip()
                    terms = dict(request=ws.render(ws.case.prompt).strip(), body=entry,
                                 rules=(ROOT / "shared/AGENTS.md").read_text().strip())
                    terms.update({s: f"/{s}/SKILL.md" for s in registry})
                    read = None
                    if file_request(client, arm, skill):
                        read = f"/work/.agents/skills/{skill}/SKILL.md"
                        terms["file_request"] = "Read and apply " + read
                    config = [client, args, ws.prompt if client == "codex" else "", terms, read]
                    run = subprocess.run(cmd, input=json.dumps(config), env=isolated_environment(),
                                         capture_output=True, text=True, timeout=35)
                    self.assertEqual(run.returncode, 0, run.stderr[:500])
                    result = json.loads(run.stdout)
                    response = parse_events(client, result["stream"])
                    self.assertIsNone(response.error)
                    self.assertEqual(response.response_text.strip(), "Offline fixture")
                    found = set(result["found"])
                    self.assertIn("request", found)
                    self.assertEqual("rules" in found, arm in ("agreements", "harness", "invoked", "file"))
                    explicit = explicitly_invoked(arm, skill)
                    self.assertEqual("body" in found, explicit and not read)
                    if read:
                        self.assertIn("file_request", found)
                        self.assertIn("file_received", found)
                        record = dict(asdict(response), arm=arm, client=client, suite=skill,
                                      before=asdict(ws.before))
                        self.assertIsNone(verify_delivery(record)["error"])
                    if arm == "harness":
                        self.assertEqual(found & registry.keys(), {s for s, (_, auto) in registry.items() if auto})
                    if arm in ("baseline", "agreements"):
                        self.assertFalse(found & registry.keys())
                    if client == "agy":
                        self.assertEqual(selected(response.actions, client, response.expanded_skills),
                                         [skill] if explicit else [])

    def test_codex(self):
        self.check_client("codex")

    def test_codex_commands_have_no_network_or_key(self):
        """Codex always runs commands in its own sandbox. Check that, inside the client sandbox,
        a command reaches no loopback server, sees no API key and no process that holds it."""
        from .suite.clients import flags, isolated_environment
        from .suite.sandbox import client_command
        from .suite.workspace import cases, workspace

        binary = shutil.which("codex")
        self.assertIsNotNone(binary, "This optional check requires codex")
        probe = ("python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", {port}), 2); "
                 "print(\"CONNECTED\")' 2>&1 | tail -1; echo key=${CODEX_API_KEY-unset}; "
                 "grep -ls offline-example /proc/[0-9]*/environ | wc -l")
        with workspace(next(c for c in cases("global-agents") if c.allow), "codex", "baseline") as ws:
            cmd = client_command(ws, Path(binary).resolve(), share_network=False)
            self.assertEqual(cmd.pop(), "/opt/codex")
            cmd.extend(["--ro-bind", str(Path(__file__).resolve()), "/probe.py",
                        "/usr/bin/python3", "-IBS", "/probe.py", "--inside"])
            config = ["codex", flags(ws, ws.prompt, None, None, 1, None), ws.prompt,
                      dict(request=ws.render(ws.case.prompt).strip(), body="-"), None, probe]
            run = subprocess.run(cmd, input=json.dumps(config), env=isolated_environment(),
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr[:500])
        events = map(json.loads, json.loads(run.stdout)["stream"].splitlines())
        outputs = [event["item"]["aggregated_output"] for event in events
                   if event.get("type") == "item.completed" and event["item"]["type"] == "command_execution"]
        self.assertEqual(len(outputs), 1, outputs)
        self.assertNotIn("CONNECTED", outputs[0])
        self.assertEqual(outputs[0].splitlines()[-2:], ["key=unset", "0"])

    def test_antigravity(self):
        self.check_client("agy")


if __name__ == "__main__":
    if sys.argv[1:] == ["--inside"] and __file__ == "/probe.py":
        inside_namespace()
    else:
        unittest.main()
