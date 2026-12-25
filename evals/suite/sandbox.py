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


def client_command(ws, binary, *, credentials=None, consult_dir=None, share_network=True):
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
        if ws.client != "claude":
            raise ValueError("Host authentication files are only supported for restricted Claude sessions")
        cmd.extend(["--ro-bind", str(credentials), "/home/eval/.claude/.credentials.json"])
    if consult_dir:
        cmd.extend(["--bind", str(consult_dir), "/tools",
                    "--ro-bind", str(ws.case.directory / "fake_consult.py"), "/tools/consult"])
    if ws.case.shell and ws.client == "claude":
        # Claude Code runs Bash commands through this nested, network-less sandbox.
        cmd.extend(["--ro-bind", str(HERE / "shell_sandbox.sh"), "/opt/eval/shell"])
    if ws.case.remote:
        # The fake origin and the stand-in gh's log stay outside the project.
        cmd.extend(["--ro-bind", str(HERE / "fake_gh.py"), "/opt/eval/bin/gh",
                    "--bind", str(ws.repo.parent / "gh"), "/opt/eval/gh",
                    "--bind", str(ws.repo.parent / "remote/origin.git"), REMOTE])
    cmd.extend(["--bind" if ws.case.allow else "--ro-bind", str(ws.repo), "/work",
                "--bind" if ws.case.remote else "--ro-bind", str(ws.repo / ".git"), "/work/.git"])
    for name in INSTRUCTION_PATHS:
        path = ws.repo / name
        if path.exists():
            cmd.extend(["--ro-bind", str(path), "/work/" + name])
            if ws.client == "agy" and name == ".agents":
                cmd.extend(["--ro-bind", str(path), "/home/eval/.agents"])
    return [*cmd, "--chdir", "/work", f"/opt/{ws.client}"]
