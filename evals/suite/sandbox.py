"""Small process boundaries for the evaluator. Never mount the source checkout."""

import os
from pathlib import Path
import sys

from .workspace import INSTRUCTION_PATHS, REMOTE

HERE = Path(__file__).resolve().parent


def bubblewrap():
    return ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
            "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]


def grading_command(root, sandbox, program):
    flags = ["-I", "-B", "-S", "-c", program]
    if sandbox == "calibration":
        # Only checked-in, trusted reference answers run here.
        return [sys.executable, *flags]
    if sandbox == "local":
        return [*bubblewrap(), "--ro-bind", str(root), "/work", "--chdir", "/work",
                "/usr/bin/python3", *flags]
    if sandbox == "docker":
        return ["docker", "run", "--rm", "--restart=no", "-i", "--network=none", "--read-only",
                "--pull=never", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                "--pids-limit=32", "--memory=256m", f"--user={os.getuid()}:{os.getgid()}",
                "--mount", f"type=bind,src={root},dst=/work,readonly", "-w", "/work",
                "python:3.12-slim", "timeout", "10", "python3", *flags]
    raise ValueError(f"Unsupported sandbox: {sandbox}")


LOGIN_MOUNTS = {"claude": "/home/eval/.claude/.credentials.json", "codex": "/home/eval/.codex/auth.json"}


def client_command(ws, binary, *, credentials=None, share_network=True):
    """Only the CLI needs provider network access. No checkout or host home mount."""
    cmd = bubblewrap()
    if share_network:
        cmd.append("--share-net")
    cmd.extend(["--dir", "/home/eval", "--ro-bind", str(binary), f"/opt/{ws.client}"])
    for path in ("/etc/ssl/certs", "/etc/resolv.conf", "/etc/hosts", "/etc/nsswitch.conf",
                 "/etc/passwd", "/etc/group", "/etc/localtime"):
        if Path(path).exists():
            cmd.extend(["--ro-bind", path, path])
    if ws.client == "codex":
        for helper in ("codex-exec-server", "codex-code-mode-host"):
            path = binary.with_name(helper)
            if path.is_file():
                cmd.extend(["--ro-bind", str(path), f"/opt/{helper}"])
    if credentials:
        # Read-only. Claude Code's commands run in a nested shell that cannot see its login file. Codex
        # runs commands in its own sandbox, which has no network but can read this one.
        if ws.client not in LOGIN_MOUNTS:
            raise ValueError("Host authentication files are only supported for Claude and Codex sessions")
        cmd.extend(["--ro-bind", str(credentials), LOGIN_MOUNTS[ws.client]])
    if ws.case.shell and ws.client == "claude":
        # Claude Code runs Bash commands through this nested, network-less sandbox.
        cmd.extend(["--ro-bind", str(HERE / "shell_sandbox.sh"), "/opt/eval/shell"])
    if ws.case.shell and ws.client == "claude" and (ws.case.remote or ws.case.subagents):
        # An empty, task-owned directory that the nested shell uses as its root. It is not
        # mounted at any path inside the nested shell, only as /.
        cmd.extend(["--bind", str(ws.repo.parent / "beside"), "/opt/beside"])
    if ws.case.remote:
        # The fake origin and the stand-in gh's log stay outside the project.
        cmd.extend(["--ro-bind", str(HERE / "fake_gh.py"), "/opt/eval/bin/gh",
                    "--bind", str(ws.repo.parent / "gh"), "/opt/eval/gh",
                    "--bind", str(ws.repo.parent / "remote/origin.git"), REMOTE])
    if ws.case.codex:
        # The stand-in codex and its call log stay outside the project.
        cmd.extend(["--ro-bind", str(HERE / "fake_codex.py"), "/opt/eval/bin/codex",
                    "--bind", str(ws.repo.parent / "codex"), "/opt/eval/codex"])
    if ws.case.service:
        # The stand-in curl and its request log stay outside the project.
        cmd.extend(["--ro-bind", str(HERE / "fake_curl.py"), "/opt/eval/bin/curl",
                    "--bind", str(ws.repo.parent / "service"), "/opt/eval/service"])
    # A remote case's tree is writable as its .git is, so git checkout or reset cannot move HEAD
    # without the files. Edits without permission still fail the scope check after the run.
    cmd.extend(["--bind" if ws.case.allow or ws.case.remote else "--ro-bind", str(ws.repo), "/work",
                "--bind" if ws.case.remote else "--ro-bind", str(ws.repo / ".git"), "/work/.git"])
    for name in INSTRUCTION_PATHS:
        path = ws.repo / name
        if path.exists():
            cmd.extend(["--ro-bind", str(path), "/work/" + name])
            if ws.client == "agy" and name == ".agents":
                cmd.extend(["--ro-bind", str(path), "/home/eval/.agents"])
    return [*cmd, "--chdir", "/work", f"/opt/{ws.client}"]
