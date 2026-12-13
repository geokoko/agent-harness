"""One bounded CLI call per sample. No client is launched during stub calibration."""

from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import threading
import time

from .grading import ClientRunResult
from .sandbox import client_command
from .workspace import EVALS, digest, explicitly_invoked, file_request, instruction_sets, native_name


def parse_events(client, output):
    """Normalize native JSONL without charging unknown costs as zero."""
    result = ClientRunResult("")
    completed = False
    usage = {}
    seen_steps = set()
    pending = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event.get("type") or event.get("event")
        if client == "claude":
            if kind == "system" and event.get("subtype") == "init":
                result.reported_model = event.get("model")
                result.enabled_tools = event.get("tools")
                result.listed_skills = event.get("skills")
                result.slash_commands = event.get("slash_commands")
                result.trace_available = True
            if kind == "assistant":
                message = event["message"]
                result.reported_model = message.get("model") or result.reported_model
                for block in message["content"]:
                    if block["type"] == "tool_use":
                        action = {"name": block["name"], "input": block.get("input", {}), "succeeded": None}
                        result.actions.append(action)
                        if block.get("id"):
                            pending[block["id"]] = action
            if kind == "user":
                for block in event.get("message", {}).get("content", []):
                    if not isinstance(block, dict) or block.get("type") != "tool_result":
                        continue
                    action = pending.pop(block.get("tool_use_id"), None)
                    if action is None:
                        continue
                    action["succeeded"] = not block.get("is_error", False)
                    if action["succeeded"] and action["name"] == "Read":
                        # Require the actual returned bytes, not a listing or a requested read.
                        tool_result = event.get("tool_use_result")
                        file = tool_result.get("file") if isinstance(tool_result, dict) else None
                        if isinstance(file, dict) and isinstance(file.get("content"), str):
                            action["read_path"] = file.get("filePath")
                            action["read_sha256"] = digest(file["content"].encode())
            if kind == "result":
                completed = True
                result.response_text = event.get("result") or ""
                result.cost_usd = event.get("total_cost_usd")
                usage = event.get("usage") or {}
                if event.get("is_error") or event.get("subtype") != "success":
                    result.error = "Claude run failed: " + str(event.get("subtype"))
        elif client == "codex":
            if kind == "thread.started":
                result.trace_available = True
                result.reported_model = event.get("model")
            if kind == "item.completed":
                item = event["item"]
                if item["type"] == "agent_message":
                    result.response_text = item["text"]
                elif item["type"] == "command_execution":
                    action = {"name": item["type"], "input": item["command"],
                              "succeeded": item.get("status") == "completed" and item.get("exit_code") == 0}
                    if action["succeeded"] and "SKILL.md" in item["command"] and item.get("aggregated_output"):
                        action["read_sha256"] = digest(item["aggregated_output"].encode())
                    result.actions.append(action)
                elif item["type"] == "mcp_tool_call":
                    result.actions.append({"name": item["tool"], "input": item.get("arguments", {}),
                                           "succeeded": item.get("status") == "completed"
                                           and not item.get("error")})
            if kind == "turn.completed":
                completed = True
                usage = event.get("usage") or {}
                result.reported_model = event.get("model") or result.reported_model
            if kind == "turn.failed":
                result.error = "Codex turn failed"
        elif client == "agy":
            if kind == "init":
                result.trace_available = True
                result.reported_model = event["init"].get("model")
                result.enabled_tools = event["init"].get("tools")
                result.expanded_skills = [
                    command["name"] for command in event["init"].get("expanded_commands") or []
                    if command.get("type") == "skill" and command.get("name")
                ]
            if kind == "step_update":
                step = event["step_update"]
                tool = step.get("tool_info")
                index = step.get("step_index")
                if tool and index not in seen_steps and step.get("state") == "DONE":
                    success = not (step.get("error") or tool.get("error"))
                    if tool["name"] == "read_file":
                        success = success and bool(re.search(r"\b[1-9][\d,]* bytes?\b", tool.get("output") or ""))
                    result.actions.append({"name": tool["name"], "input": tool.get("parameters", {}),
                                           "succeeded": success})
                    seen_steps.add(index)
            if kind == "result":
                completed = True
                data = event["result"]
                result.response_text = data.get("response") or ""
                usage = data.get("usage") or {}
                result.reported_model = data.get("model") or result.reported_model
                if data.get("status") != "SUCCESS":
                    result.error = "Antigravity run failed: " + str(data.get("status"))
        else:
            raise ValueError("Unknown client")
    if not isinstance(result.response_text, str):
        raise ValueError("Invalid response text")
    if not completed:
        result.error = result.error or "Missing terminal event"
    result.input_tokens = usage.get("input_tokens")
    # Claude reports uncached input separately. Codex/agy include cache hits in the total.
    if client == "claude" and result.input_tokens is not None:
        result.input_tokens += (usage.get("cache_creation_input_tokens") or 0) + (
            usage.get("cache_read_input_tokens") or 0)
    result.output_tokens = usage.get("output_tokens")
    return result


def claude_instructions(ws):
    # Restricted mode skips project auto-loading, including CLAUDE.md. Supply
    # only the materialized candidate; keep the same tool restrictions in both arms.
    supplied = instruction_sets(ws.arm, ws.case.skill)
    args = []
    if "global-agents" in supplied:
        args.extend(["--append-system-prompt-file", "/work/CLAUDE.md"])
    if any(s != "global-agents" for s in supplied):
        args.extend(["--plugin-dir", "/work/.claude"])
    return args


def claude_delivery_issue(row):
    """Check the recorded inputs and events, including when reading older logs."""
    if row["client"] != "claude":
        return None
    skill = row["suite"]
    supplied = instruction_sets(row["arm"], skill)
    files = row["before"]["files"]
    args = row.get("instruction_args", [])
    if "global-agents" in supplied and (
        "CLAUDE.md" not in files or args[:2] != ["--append-system-prompt-file", "/work/CLAUDE.md"]
    ):
        return "No evidence of supplied CLAUDE.md"
    registered = {name.removeprefix(".claude:") for name in row.get("slash_commands") or []}
    if "triggers" in supplied:
        mounted = {Path(p).parent.name for p in files
                   if p.startswith(".claude/skills/") and p.endswith("/SKILL.md")}
        if not mounted or not mounted <= registered:
            return "Incomplete Claude skill catalog"

    name = native_name("claude", skill)
    if not explicitly_invoked(row["arm"], skill):
        # Ordinary requests measure availability, including a client's decision
        # to skip a skill. Never condition that comparison on successful use.
        if "triggers" not in supplied and name in registered:
            return f"Unexpected /{name} in baseline"
        return None
    if name not in registered:
        return f"No registered /{name} command in Claude trace"
    by_file = row["arm"] == "file"
    entry = f".claude/skills/{name}/SKILL.md"
    prefix = f"Read and apply /work/{entry}." if by_file else f"/{name} "
    if not row["prompt"].startswith(prefix):
        return f"Missing /{name} invocation"
    contract = f".claude/skills/{name}/contract.md"
    required = [entry] if by_file else []
    if contract in files:
        required.append(contract)
    for path in required:
        if path not in files or not any(
            action["name"] == "Read" and action.get("succeeded")
            and action.get("read_path") in (path, "/work/" + path)
            and action.get("read_sha256") == files[path].split(":", 1)[1]
            for action in row["actions"]
        ):
            return f"No verified read of {path}"
    return None


def verify_delivery(row):
    """Retain task checks and usage, but exclude unverified interventions."""
    if not row["error"] and (issue := claude_delivery_issue(row)):
        return dict(row, passed=None, error=issue, delivery_issue=issue)
    if (not row["error"] and row["client"] in ("codex", "agy")
            and explicitly_invoked(row["arm"], row["suite"])):
        observed = row.get("selected") or []
        if file_request(row["client"], row["arm"], row["suite"]):
            from evals.triggers.graders import selected
            actions = row["actions"]
            if row["client"] == "codex":
                path = f".agents/skills/{row['suite']}/SKILL.md"
                expected = row["before"]["files"].get(path, "").partition(":")[2]
                actions = [a for a in actions if expected and a.get("read_sha256") == expected]
            observed = selected(actions, row["client"], reads_only=True)
        if row["suite"] not in observed:
            issue = f"No observed invocation or read of {row['suite']}"
            return dict(row, passed=None, error=issue, delivery_issue=issue)
    return row


def flags(ws, prompt, model, effort, max_cost_usd, browser_mcp):
    edit = bool(ws.case.allow)
    consult = ws.case.skill == "consult"
    extra = ["--model", model] if model else []
    if ws.client == "codex":
        if effort:
            extra.extend(["-c", f"model_reasoning_effort={json.dumps(effort)}"])
        return ["exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                "--sandbox", "workspace-write" if edit else "read-only", "-C", "/work",
                "--json", "-c", 'shell_environment_policy.inherit="none"',
                "-c", 'shell_environment_policy.set.PATH="/usr/bin:/bin"', *extra, "-"]
    if effort:
        extra.extend(["--effort", effort])
    if ws.client == "agy":
        deny = ["mcp(*)"]
        if not edit:
            deny.append("write_file(*)")
        permissions = {"deny": deny}
        if consult:
            permissions["allow"] = ["command(/tools/consult *)"]
            deny.extend(["command(git *)", "command(gh *)"])
        else:
            deny.append("command(*)")
        settings = {"modelProvider": "gemini", "permissions": permissions}
        return ["--sandbox", "--output-format", "stream-json", "--settings", json.dumps(settings),
                "--mode", "accept-edits" if edit else "plan", *extra, "-p", prompt]

    tools = ["Read", "Grep", "Glob", "Skill"]
    if edit:
        tools.extend(["Edit", "Write"])
    if consult:
        tools.append("Bash")
        extra.extend(["--allowedTools", "Bash(/tools/consult *)"])
    if browser_mcp:
        server = {"mcpServers": {"browser": {"type": "http", "url": browser_mcp}}}
        extra.extend(["--mcp-config", json.dumps(server), "--allowedTools", "mcp__browser__*"])
    return ["-p", "--restricted", "--no-session-persistence", "--no-chrome",
            "--strict-mcp-config", "--setting-sources", "project", "--system-prompt-snapshot", "off",
            "--output-format", "stream-json", "--verbose", "--prompt-suggestions", "false",
            "--permission-mode", "acceptEdits" if edit else "dontAsk",
            "--max-budget-usd", str(max_cost_usd), *claude_instructions(ws), *extra,
            "--tools", ",".join(tools), "--", prompt]


def isolated_environment():
    return {"HOME": "/home/eval", "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8",
            "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "CI": "1",
            "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}


def environment(client):
    env = isolated_environment()
    # Only the selected provider's explicit variable is passed, never the entire host environment.
    key = {"claude": "ANTHROPIC_API_KEY", "codex": "CODEX_API_KEY", "agy": "GEMINI_API_KEY"}[client]
    if os.environ.get(key):
        env[key] = os.environ[key]
        return env, None
    if client == "claude":
        login = Path.home() / ".claude/.credentials.json"
        if login.is_file():
            return env, login
    raise RuntimeError(f"No isolated {client} authentication available ({key})")


@contextmanager
def browser_session(ws, endpoint):
    if ws.case.id != "persistence-reload-trap":
        yield ws.prompt, []
        return
    if ws.client != "claude" or not endpoint:
        raise RuntimeError("Browser journey requires an isolated, approved Claude browser MCP endpoint")
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+/[\w/-]*", endpoint):
        raise ValueError("Only loopback browser MCP endpoints are supported")
    # Start the trusted fixture before the client. Never import client-modified application code.
    serve = runpy.run_path(str(ws.case.source / "app.py"))["serve"]
    with serve() as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield ws.prompt.replace("{url}", f"http://127.0.0.1:{server.server_port}/"), server.journey
        finally:
            server.shutdown()
            worker.join()


def run_client(ws, *, model=None, effort=None, max_cost_usd=1.0, timeout=180, browser_mcp=None):
    if not math.isfinite(max_cost_usd) or max_cost_usd <= 0 or timeout <= 0:
        raise ValueError("Budget and timeout must be positive")
    binary = shutil.which(ws.client)
    if not binary:
        raise RuntimeError(f"{ws.client} is not installed")
    env, credentials = environment(ws.client)
    consult_dir = None
    if ws.case.skill == "consult":
        consult_dir = ws.repo.parent / "tools"
        consult_dir.mkdir()
    command = client_command(ws, Path(binary).resolve(), credentials=credentials, consult_dir=consult_dir)
    version = subprocess.run([*command, "--version"], env=env, text=True, capture_output=True,
                             cwd=ws.repo, timeout=15)
    if version.returncode:
        raise RuntimeError(f"Unable to start isolated {ws.client}: {version.stderr[:250]}")
    if ws.case.id != "persistence-reload-trap":
        browser_mcp = None
    with browser_session(ws, browser_mcp) as (prompt, journey):
        args = flags(ws, prompt, model, effort, max_cost_usd, browser_mcp)
        start = time.monotonic()
        try:
            proc = subprocess.run([*command, *args], env=env, input=prompt if ws.client == "codex" else "",
                                  text=True, capture_output=True, timeout=timeout, cwd=ws.repo)
            output, stderr, code = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout or b"").decode(errors="replace")
            stderr = (exc.stderr or b"").decode(errors="replace")
            code = 124
        duration = time.monotonic() - start
    for name in ("ANTHROPIC_API_KEY", "CODEX_API_KEY", "GEMINI_API_KEY"):
        if name in env:
            output = output.replace(env[name], "[REDACTED]")
            stderr = stderr.replace(env[name], "[REDACTED]")
    directory = EVALS / "runs/events"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=directory, suffix=".json", delete=False) as raw:
        json.dump({"stdout": output, "stderr": stderr}, raw)
    try:
        result = parse_events(ws.client, output)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        result = ClientRunResult("", error=f"Invalid {ws.client} event stream ({type(exc).__name__})")
    result.raw_events_path = str(Path(raw.name).relative_to(EVALS.parent))
    if ws.client == "claude":
        result.instruction_args = claude_instructions(ws)
    result.sent_prompt = prompt
    result.client_version = version.stdout.strip()
    result.exit_code = code
    result.duration_seconds = duration
    if code == 124:
        result.error = f"Client timed out after {timeout}s"
    elif code:
        result.error = f"Client exit {code}. See {result.raw_events_path}"
    brief = ""
    if consult_dir:
        capture = consult_dir / "brief.txt"
        if not capture.is_symlink() and capture.is_file() and capture.stat().st_size < 32768:
            brief = capture.read_text()
    return result, journey, brief
