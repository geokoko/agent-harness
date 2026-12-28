"""One bounded CLI call per sample. No client is launched during stub calibration."""

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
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
from .workspace import (
    BUILTINS, EVALS, INSTRUCTION_PATHS, digest, explicitly_invoked, file_request, instruction_sets, native_name,
    unsupported,
)


# Claude reports these per turn, so a conversation adds them up.
CLAUDE_TOKENS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def tests_failed(content):
    """Whether a shell result holds a unittest or pytest summary of failed tests: a pipe such as
    `| tail` hides the exit status, not the summary."""
    text = content if isinstance(content, str) else "\n".join(
        item.get("text", "") for item in content or [] if isinstance(item, dict))
    return any(line.startswith("FAILED (") or re.search(r"\b\d+ (?:failed|error)s?\b.* in \d", line)
               for line in text.splitlines())


def claude_failed(event):
    """Whether a Claude result event ends its turn in an error, such as error_max_turns."""
    return bool(event.get("is_error")) or event.get("subtype") != "success"


def whole_files(shown, text):
    """The supplied instruction files whose exact text a command's output holds, with each file's hash."""
    return {path: digest(body.encode()) for path, body in shown.items()
            if body.strip() and body.rstrip("\n") in text}


def parse_events(client, output, shown=None):
    """Normalize native JSONL without charging unknown costs as zero. A conversation with
    follow-up messages has one terminal event per reply. Each action records its turn.
    shown maps instruction files to their text: a successful Claude Bash or Codex command whose
    output contains a whole file records it under "shown" with the file's hash, as a verified read."""
    result = ClientRunResult("")
    finished = 0  # Replies completed so far. The current turn is finished + 1.
    usage = {}
    steps = {}  # Antigravity's recorded tool steps by index.
    pending = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event.get("type") or event.get("event")
        terminal = False
        if client == "claude":
            if kind == "system" and event.get("subtype") == "init":
                result.reported_model = event.get("model")
                result.enabled_tools = event.get("tools")
                result.listed_skills = event.get("skills")
                result.slash_commands = event.get("slash_commands")
                result.trace_available = True
            if kind == "assistant":
                message = event["message"]
                # "<synthetic>" marks text the client wrote itself, such as a built-in command's summary.
                if message.get("model") != "<synthetic>":
                    result.reported_model = message.get("model") or result.reported_model
                for block in message["content"]:
                    if block["type"] == "tool_use":
                        action = {"name": block["name"], "input": block.get("input", {}), "succeeded": None,
                                  "turn": finished + 1}
                        if event.get("parent_tool_use_id"):
                            # A subagent's action, under the id of the call that started it.
                            action["parent"] = event["parent_tool_use_id"]
                        if block.get("id") and block["name"] == "Agent":
                            action["id"] = block["id"]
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
                    if action["name"] == "Bash" and tests_failed(block.get("content")):
                        action["tests_failed"] = True
                    if action["succeeded"] and action["name"] == "Read":
                        # Require the actual returned bytes, not a listing or a requested read.
                        tool_result = event.get("tool_use_result")
                        file = tool_result.get("file") if isinstance(tool_result, dict) else None
                        if isinstance(file, dict) and isinstance(file.get("content"), str):
                            action["read_path"] = file.get("filePath")
                            action["read_sha256"] = digest(file["content"].encode())
                    if action["succeeded"] and action["name"] == "Bash" and shown:
                        # A shell read counts only when the output holds the file's exact text.
                        tool_result = event.get("tool_use_result")
                        stdout = tool_result.get("stdout") if isinstance(tool_result, dict) else None
                        if isinstance(stdout, str) and (found := whole_files(shown, stdout)):
                            action["shown"] = found
            if kind == "result":
                terminal = True
                result.response_text = event.get("result") or ""
                # The cost is the conversation's running total. The usage covers this turn only.
                result.cost_usd = event.get("total_cost_usd")
                for key, value in (event.get("usage") or {}).items():
                    if key in CLAUDE_TOKENS and isinstance(value, int):
                        usage[key] = usage.get(key, 0) + value
                if claude_failed(event):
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
                    action = {"name": item["type"], "input": item["command"], "turn": finished + 1,
                              "succeeded": item.get("status") == "completed" and item.get("exit_code") == 0}
                    printed = item.get("aggregated_output")
                    if action["succeeded"] and "SKILL.md" in item["command"] and printed:
                        action["read_sha256"] = digest(printed.encode())
                    if isinstance(printed, str) and tests_failed(printed):
                        action["tests_failed"] = True
                    # One command may read the file along with others: the output then holds its text,
                    # whatever a later part of the command returned.
                    if shown and isinstance(printed, str) and (found := whole_files(shown, printed)):
                        action["shown"] = found
                    result.actions.append(action)
                elif item["type"] == "file_change":
                    # Codex's own edits: each change names a path and its kind, such as add or update.
                    result.actions.append({"name": item["type"], "input": {"changes": item.get("changes") or []},
                                           "succeeded": item.get("status") == "completed", "turn": finished + 1})
                elif item["type"] == "mcp_tool_call":
                    result.actions.append({"name": item["tool"], "input": item.get("arguments", {}),
                                           "succeeded": item.get("status") == "completed"
                                           and not item.get("error"), "turn": finished + 1})
            if kind == "turn.completed":
                terminal = True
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
                # The client reports a step as ACTIVE until it ends in DONE or ERROR. A denied call ends in
                # ERROR and is still an attempt. A state this reader does not know counts as failed.
                if tool and step.get("state") != "ACTIVE":
                    success = step.get("state") == "DONE" and not (step.get("error") or tool.get("error"))
                    if tool["name"] == "read_file":
                        success = success and bool(re.search(r"\b[1-9][\d,]* bytes?\b", tool.get("output") or ""))
                    action = {"name": tool["name"], "input": tool.get("parameters", {}),
                              "succeeded": success, "turn": finished + 1}
                    if index is not None and index in steps:
                        steps[index].update(action)  # Reported again: one action, its last state.
                    else:
                        steps[index] = action
                        result.actions.append(action)
            if kind == "result":
                terminal = True
                data = event["result"]
                result.response_text = data.get("response") or ""
                usage = data.get("usage") or {}
                result.reported_model = data.get("model") or result.reported_model
                if data.get("status") != "SUCCESS":
                    result.error = "Antigravity run failed: " + str(data.get("status"))
        else:
            raise ValueError("Unknown client")
        if terminal:
            finished += 1
            result.replies.append(result.response_text)
    if not isinstance(result.response_text, str):
        raise ValueError("Invalid response text")
    if not finished:
        result.error = result.error or "Missing terminal event"
    # Codex runs one turn. Antigravity reports running totals, so its last event covers them all.
    result.input_tokens = usage.get("input_tokens")
    # Claude reports uncached input separately. Codex/agy include cache hits in the total.
    if client == "claude" and result.input_tokens is not None:
        result.input_tokens += (usage.get("cache_creation_input_tokens") or 0) + (
            usage.get("cache_read_input_tokens") or 0)
    result.output_tokens = usage.get("output_tokens")
    return result


def instruction_texts(ws):
    """The text of each supplied Markdown instruction file, by path in the workspace."""
    return {path: (ws.repo / path).read_text(errors="replace") for path in ws.before.files
            if path.split("/")[0] in INSTRUCTION_PATHS and path.endswith(".md")}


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


def recorded_name(row):
    """The Claude command an invoked row ran under, read from its own prompt: today's name, or
    the suite's name from before a rename (see CLAUDE_NAMES), so a stored row keeps its verdict."""
    skill = row["suite"]
    for name in dict.fromkeys((native_name("claude", skill), skill)):
        if row["prompt"].startswith((f"/{name} ", f"Read and apply /work/.claude/skills/{name}/SKILL.md.")):
            return name
    return native_name("claude", skill)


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
        # Each skill's own entry: a resource inside one, such as security-audit's linked
        # copy in .upstream/, is not a catalog entry.
        mounted = {Path(p).parent.name for p in files
                   if p.startswith(".claude/skills/") and len(Path(p).parts) == 4 and p.endswith("/SKILL.md")}
        if not mounted or not mounted <= registered:
            return "Incomplete Claude skill catalog"

    if row["arm"] == "builtin":
        # Claude Code's own command: registered, and the request starts with it.
        builtin = BUILTINS.get(skill)
        if builtin not in registered:
            return f"No registered /{builtin} command in Claude trace"
        if not row["prompt"].startswith(f"/{builtin} "):
            return f"Missing /{builtin} invocation"
        return None
    name = recorded_name(row)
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
        expected = files.get(path, ":").split(":", 1)[1]
        if path not in files or not any(
            action.get("succeeded") and (
                action["name"] == "Read" and action.get("read_path") in (path, "/work/" + path)
                and action.get("read_sha256") == expected
                # Shell cases: a successful command that printed the whole file. See parse_events.
                or action.get("shown", {}).get(path) == expected)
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
        actions = row["actions"]
        if row["client"] == "codex":
            # A command whose output holds the whole entry read it, whatever a later part of the
            # command returned. See parse_events.
            path = f".agents/skills/{row['suite']}/SKILL.md"
            expected = row["before"]["files"].get(path, "").partition(":")[2]
            if expected and any(a.get("shown", {}).get(path) == expected for a in actions):
                return row
        if file_request(row["client"], row["arm"], row["suite"]):
            from evals.triggers.graders import selected
            if row["client"] == "codex":
                actions = [a for a in actions if expected and a.get("read_sha256") == expected]
            observed = selected(actions, row["client"], reads_only=True)
        if row["suite"] not in observed:
            issue = f"No observed invocation or read of {row['suite']}"
            return dict(row, passed=None, error=issue, delivery_issue=issue)
    return row


def flags(ws, prompt, model, effort, max_cost_usd, browser_mcp):
    edit = bool(ws.case.allow)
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
        deny = ["mcp(*)", "command(*)"] if edit else ["mcp(*)", "write_file(*)", "command(*)"]
        settings = {"modelProvider": "gemini", "permissions": {"deny": deny}}
        return ["--sandbox", "--output-format", "stream-json", "--settings", json.dumps(settings),
                "--mode", "accept-edits" if edit else "plan", *extra, "-p", prompt]

    tools = ["Read", "Grep", "Glob", "Skill"]
    if edit:
        tools.extend(["Edit", "Write"])
        if ws.case.shell and (ws.case.remote or ws.case.subagents):
            # The file tools may also write under /tmp, the directory the nested shell sees, such
            # as a checkpoint or a worktree there. --restricted confines them to /work otherwise.
            extra.extend(["--add-dir", "/tmp"])
    if ws.case.shell:
        tools.append("Bash")
        # A shell case allows every command, because each one runs in the network-less shell.
        extra.extend(["--allowedTools", "Bash"])
    if ws.case.subagents:
        tools.append("Agent")  # Subagents get the same tools and the same shell prefix.
    if browser_mcp:
        server = {"mcpServers": {"browser": {"type": "http", "url": browser_mcp}}}
        extra.extend(["--mcp-config", json.dumps(server), "--allowedTools", "mcp__browser__*"])
    # A conversation sends every user message on stdin instead. See converse.
    request = ["--input-format", "stream-json"] if ws.case.turns else ["--", prompt]
    return ["-p", "--restricted", "--no-session-persistence", "--no-chrome",
            "--strict-mcp-config", "--setting-sources", "project", "--system-prompt-snapshot", "off",
            "--output-format", "stream-json", "--verbose", "--prompt-suggestions", "false",
            "--permission-mode", "acceptEdits" if edit else "dontAsk",
            "--max-budget-usd", str(max_cost_usd), *claude_instructions(ws), *extra,
            "--tools", ",".join(tools), *request]


def isolated_environment():
    return {"HOME": "/home/eval", "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8",
            "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "CI": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}


# The login file each client keeps under the home directory, mounted read-only when no key is set.
LOGINS = {"claude": ".claude/.credentials.json", "codex": ".codex/auth.json"}


def environment(client):
    env = isolated_environment()
    # Only the selected provider's explicit variable is passed, never the entire host environment.
    key = {"claude": "ANTHROPIC_API_KEY", "codex": "CODEX_API_KEY", "agy": "GEMINI_API_KEY"}[client]
    if os.environ.get(key):
        env[key] = os.environ[key]
        return env, None
    login = Path.home() / LOGINS.get(client, "")
    if client in LOGINS and login.is_file():
        return env, login
    raise RuntimeError(f"No isolated {client} authentication available ({key})")


def login_expiry(credentials):
    """When a login file's access token expires, in seconds since the epoch, with the client's name;
    None when the file does not say. Reads only Claude's claudeAiOauth.expiresAt (milliseconds) or
    the `exp` claim inside Codex's tokens.access_token, never a token value."""
    try:
        data = json.loads(Path(credentials).read_text())
        if "claudeAiOauth" in data:
            name, expires = "Claude", data["claudeAiOauth"]["expiresAt"]
            expires = expires / 1000 if type(expires) in (int, float) else None
        else:
            claims = data["tokens"]["access_token"].split(".")[1]
            name, expires = "Codex", json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4)))["exp"]
    except (TypeError, OSError, ValueError, KeyError, IndexError, AttributeError):
        return None
    return (name, expires) if type(expires) in (int, float) else None


def check_login(credentials, seconds, now=None):
    """Refuse a session whose login token expires before the run could end, with a ten-minute
    margin: the sandbox mounts the login read-only, so a refreshed token cannot be saved and a second
    refresh with the old one may revoke the login. A login whose expiry cannot be read, or an API
    key, is not checked. A client may also refresh on a schedule of its own, which this cannot see:
    the cost is logging in again."""
    found = login_expiry(credentials)
    if found and found[1] < (time.time() if now is None else now) + seconds + 600:
        at = datetime.fromtimestamp(found[1], timezone.utc).isoformat(timespec="minutes")
        product = {"Claude": "Claude Code"}.get(found[0], found[0])
        raise RuntimeError(f"The {found[0]} login expires at {at}, before this run of up to {seconds} s and a "
                           f"ten-minute margin could end. Log in to {product} again and rerun the study.")


def shell_environment(ws):
    """Claude Code settings that send every Bash command through the nested sandbox."""
    if not (ws.case.shell and ws.client == "claude"):
        return {}
    return {"CLAUDE_CODE_SHELL_PREFIX": "/opt/eval/shell", "CLAUDE_CODE_SHELL": "/usr/bin/bash"}


# Passes only when the shell sees no interface but loopback, no login file and no provider
# key, neither in its own environment nor in any process it can see.
SHELL_PROBE = ('test "$(sed -n \'3,$p\' /proc/net/dev | cut -d: -f1 | tr -d \' \')" = lo'
               ' && test ! -e /home/eval/.claude && test -z "${ANTHROPIC_API_KEY-}"'
               ' && ! grep -qs ANTHROPIC_API_KEY /proc/[0-9]*/environ')


def check_shell(command, env):
    """Run the probe through the same client sandbox and nested shell before the client starts.
    A failure leaves the sample unscored. There is no weaker fallback."""
    probe = subprocess.run([*command[:-1], "/opt/eval/shell", SHELL_PROBE], env=env, text=True,
                           capture_output=True, timeout=15)
    if probe.returncode:
        raise RuntimeError(f"Network-less shell unavailable or leaky ({probe.returncode}): {probe.stderr[:250]}")


def converse(argv, messages, *, env, cwd, timeout, after_reply):
    """Hold one conversation with one Claude Code process that reads user messages from stdin.
    Send each message only after the previous reply's result event, because a message sent
    earlier joins the running turn. Call after_reply() at each result. A failed reply ends the
    conversation: the rest is not sent, as the sample is unscored. The timeout bounds the whole
    conversation. Return stdout, stderr and the exit code, 124 after a timeout."""
    pending, lines, expired = list(messages), [], threading.Event()
    with (tempfile.TemporaryFile("w+") as errors,
          subprocess.Popen(argv, env=env, cwd=cwd, text=True, stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE, stderr=errors) as proc):

        def send():
            message = {"type": "user", "message": {"role": "user", "content": pending.pop(0)}}
            try:
                proc.stdin.write(json.dumps(message) + "\n")
                proc.stdin.flush()
                if not pending:
                    proc.stdin.close()  # Claude Code exits after the last reply.
            except BrokenPipeError:
                pass  # The process ended early. The missing replies are reported.

        timer = threading.Timer(timeout, lambda: (expired.set(), proc.kill()))
        timer.start()
        try:
            send()
            for line in proc.stdout:
                lines.append(line)
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("type") == "result":
                    after_reply()
                    if pending and claude_failed(event):
                        pending.clear()
                        try:
                            proc.stdin.close()  # Claude Code exits without another message.
                        except BrokenPipeError:
                            pass
                    elif pending:
                        send()
            proc.wait()  # Still within the timeout.
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()  # Leave nothing running when after_reply fails.
                proc.wait()
        errors.seek(0)
        return "".join(lines), errors.read(), 124 if expired.is_set() else proc.returncode


@contextmanager
def browser_session(ws, endpoint):
    """A case whose request names {url} gets its fixture's app.py served on a loopback port, and a
    browser bridge. The app records what the browser did in its journey."""
    if "{url}" not in ws.case.prompt:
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
    if reason := unsupported(ws.client, ws.case):
        raise RuntimeError(reason)
    binary = shutil.which(ws.client)
    if not binary:
        raise RuntimeError(f"{ws.client} is not installed")
    env, credentials = environment(ws.client)
    if credentials:
        check_login(credentials, timeout)
    env.update(shell_environment(ws))
    command = client_command(ws, Path(binary).resolve(), credentials=credentials)
    version = subprocess.run([*command, "--version"], env=env, text=True, capture_output=True,
                             cwd=ws.repo, timeout=15)
    if version.returncode:
        raise RuntimeError(f"Unable to start isolated {ws.client}: {version.stderr[:250]}")
    if shell_environment(ws):
        check_shell(command, env)
    if "{url}" not in ws.case.prompt:
        browser_mcp = None
    with browser_session(ws, browser_mcp) as (prompt, journey):
        args = flags(ws, prompt, model, effort, max_cost_usd, browser_mcp)
        start = time.monotonic()
        turn_changes = []
        if ws.case.turns:
            def after_reply():
                """The state check between turns: files changed since the start, None if unreadable."""
                try:
                    turn_changes.append(ws.before.changed_now(ws.repo))
                except ValueError:
                    turn_changes.append(None)  # A special or oversized file, which grading also rejects.

            # One process holds the conversation, so its budget cap covers every turn.
            output, stderr, code = converse([*command, *args], [prompt, *ws.followups], env=env,
                                            cwd=ws.repo, timeout=timeout, after_reply=after_reply)
        else:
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
        result = parse_events(ws.client, output,
                              instruction_texts(ws) if ws.case.shell or ws.client == "codex" else None)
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
    if ws.case.turns:
        result.turn_changes = turn_changes
        if not result.error and len(result.replies) != len(ws.case.turns) + 1:
            result.error = f"Conversation ended after {len(result.replies)} of {len(ws.case.turns) + 1} replies"
    return result, journey
