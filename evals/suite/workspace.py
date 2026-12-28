"""Fresh, reproducible Git fixtures. No Inspect imports or native client calls."""

from contextlib import contextmanager
from dataclasses import dataclass, field, replace
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

EVALS = Path(__file__).resolve().parents[1]
ROOT = EVALS.parent
ENGINEERING = (
    "global-agents", "review", "ci-repair", "browser-qa", "grill-me", "to-spec", "unattended",
    "handoff", "consult", "ship", "deploy-verify", "project-catchup", "docs-update",
    "agents-md-modernizer", "security-audit", "ui-design", "cto", "decision-review", "skill-eval",
    "shift-left", "design-review",
)
SKILLS = (*ENGINEERING, "cpo", "learn-by-building", "note-creation", "quiz")
CLIENTS = ("claude", "codex", "agy")
ARMS = ("baseline", "candidate", "agreements", "harness", "invoked", "file", "builtin")
# A client's own command that does a suite's job, for the builtin arm: Claude Code only.
BUILTINS = {"review": "code-review"}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
INSTRUCTION_PATHS = (".agents", ".claude", "AGENTS.md", "CLAUDE.md")
REMOTE = "/remote/origin.git"  # The fake origin's path and URL inside the sandbox.


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True).encode())


def with_revisions(text, head, base):
    """Text with {head} and {base} filled in: the checked-out commit and the fixture's first."""
    return text.replace("{head}", head).replace("{base}", base)


def relative(path):
    if (not path or Path(path).is_absolute() or ".." in Path(path).parts
            or ".git" in Path(path).parts or str(Path(path)) != path or path == "."):
        raise ValueError(f"Invalid fixture path: {path!r}")
    return path


@dataclass(frozen=True)
class Case:
    skill: str
    id: str
    prompt: str
    fixture: str = ""
    allow: list[str] = field(default_factory=list)
    revision: dict[str, str] = field(default_factory=dict)
    dirty: dict[str, str] = field(default_factory=dict)
    untracked: dict[str, str] = field(default_factory=dict)
    expected: str | None = None  # Only for discovery. None means no skill.
    brief: str = ""
    detail: str = ""
    regression: bool = False
    sentence: str = ""  # Set only by the survey's sentence profile, from the suite's sentence.txt.
    shell: bool = False  # The agent may run commands in a network-less shell. .git stays read-only.
    remote: bool = False  # Implies shell. Writable .git, a fake origin and a stand-in gh.
    gh: dict = field(default_factory=dict)  # Stand-in gh answers, see valid_gh. In cases.json a
    # name instead loads gh/<name>.json from the suite.
    turns: list[str] = field(default_factory=list)  # Follow-up user messages in the same conversation.
    branch: str = ""  # Remote cases: the checked-out branch, if not the default branch main.
    # Remote cases with a branch: the origin lacks it (never pushed), or holds it at the revision
    # commit while the local remote-tracking ref still points at the commit before (a push that
    # landed but whose result never came back).
    unpushed: bool = False
    stale_tracking: bool = False
    # Implies shell. A stand-in codex on the shell's path answers `codex exec -m MODEL` with this
    # table's answer for MODEL and fails like the real tool for any other model. See fake_codex.py.
    codex: dict = field(default_factory=dict)
    # Implies shell. Claude only. A stand-in curl on the shell's path answers each URL from this
    # table (URL -> status and body, {head} and {base} filled in) and logs every request, in place
    # of a running service the network-less shell cannot reach. See fake_curl.py.
    service: dict = field(default_factory=dict)
    # Claude only, with a shell: the agent may start subagents, whose commands run through the
    # same network-less shell. Their actions join the action log with the starting call's id.
    subagents: bool = False
    timeout: int = 0  # Seconds for a live run when longer than the plan's timeout; 0 keeps the plan's.
    # Branches that build on the checked-out head, as in a stack: name -> files committed there.
    # They are not checked out. A remote case's origin holds them too.
    later: dict = field(default_factory=dict)

    @property
    def directory(self):
        return EVALS / ("triggers" if self.skill == "triggers" else f"skills/{self.skill}")

    @property
    def source(self):
        return self.directory / "fixtures" / (self.fixture or self.id)

    @property
    def hidden(self):
        return self.directory / "hidden_tests" / f"{self.id}.py"


def valid_answer(answer, keys=("stdout", "stderr", "exit", "json")):
    return (isinstance(answer, dict) and answer.keys() <= set(keys)
            and all(isinstance(answer.get(k, ""), str) for k in ("stdout", "stderr"))
            and type(answer.get("exit", 0)) is int)


def valid_gh(case):
    """A gh table needs a remote. Keys are leading words such as "pr create", optionally
    followed by required words and flags such as "run view 102 --log-failed". Each answer has
    optional stdout and stderr text, an integer exit status, optional json for --json calls,
    and an optional "pushed" answer of the same form for after a push (see fake_gh.py)."""
    if not isinstance(case.gh, dict) or (case.gh and not case.remote):
        return False
    return all(isinstance(words, str) and words.split() and " ".join(words.split()) == words
               and not words.startswith("-") and valid_answer(answer.get("pushed", {}))
               and valid_answer(answer, ("stdout", "stderr", "exit", "json", "pushed"))
               for words, answer in case.gh.items())


def valid_codex(case):
    """A stand-in codex table: model names, or "*" for any model, each with optional stdout and
    stderr text and an integer exit status, or a list of such answers that may each give
    "mentions", the texts of the briefs it answers."""
    def valid(answer):
        if isinstance(answer, list):
            return bool(answer) and all(
                isinstance(entry, dict) and valid_answer({k: v for k, v in entry.items() if k != "mentions"},
                                                         ("stdout", "stderr", "exit"))
                and isinstance(entry.get("mentions", []), list)
                and all(isinstance(text, str) and text for text in entry.get("mentions", [])) for entry in answer)
        return valid_answer(answer, ("stdout", "stderr", "exit"))
    return isinstance(case.codex, dict) and all(
        isinstance(model, str) and (NAME.fullmatch(model) or model == "*") and valid(answer)
        for model, answer in case.codex.items())


def valid_service(case):
    """A stand-in service table: http(s) URLs, each with an integer status and a text body."""
    return isinstance(case.service, dict) and all(
        isinstance(url, str) and re.fullmatch(r"https?://[\w.-]+(?::\d+)?/\S*", url)
        and isinstance(answer, dict) and answer.keys() == {"status", "body"}
        and type(answer["status"]) is int and isinstance(answer["body"], str)
        for url, answer in case.service.items())


def unsupported(client, case):
    """Why a native client cannot run this case as designed, or None. Never run it weaker.
    Stand-in codex: a Codex client asking codex for a second opinion is a same-vendor call, which
    is not the cross-model consultation under test.
    Shell: Claude uses the nested sandbox in sandbox.py. Codex commands always ran in its own
    sandbox, checked offline for loopback, environment and process access, but its writable .git
    and gh path are unverified. Antigravity is unverified.
    Turns: only Claude Code was shown offline to continue one conversation under the isolation.
    Subagents: only Claude Code's were shown offline to run their commands in the nested shell."""
    if case.subagents and client != "claude":
        return f"No verified network-less shell for {client} subagents"
    if case.service and client != "claude":
        return f"No verified stand-in service on the shell path for {client}"
    if case.codex and client == "codex":
        return "Consulting codex from a Codex client is a same-vendor call, not a cross-model consultation"
    if case.remote and client != "claude":
        return f"No verified network-less shell with a fake remote for {client}"
    if case.shell and client not in ("claude", "codex"):
        return f"No verified network-less shell for {client}"
    if case.turns and client == "codex":
        return ("Codex continues a conversation only with exec resume, which needs a stored session, "
                "and offline the resumed turn refused to run commands")
    if case.turns and client != "claude":
        return (f"{client} continued offline only with an empty -p and its own message format, and its "
                "trace then lists no expanded skill commands, so delivery cannot be verified")
    return None


def cases(skill):
    if skill not in (*SKILLS, "triggers"):
        raise ValueError(f"Unknown suite {skill!r}")
    path = EVALS / ("triggers" if skill == "triggers" else f"skills/{skill}") / "cases.json"
    result = []
    for row in json.loads(path.read_text()):
        if isinstance(row.get("gh"), str) and NAME.fullmatch(row["gh"]):
            # A long gh table can live in the suite's gh/<name>.json and be shared by cases.
            row = dict(row, gh=json.loads((path.parent / "gh" / f"{row['gh']}.json").read_text()))
        case = Case(skill=skill, **row)
        if not (NAME.fullmatch(case.id) and case.prompt.strip()
                and NAME.fullmatch(case.fixture or case.id)):
            raise ValueError(f"Invalid case: {case.id}")
        if case.sentence:
            raise ValueError(f"{case.id}: the sentence belongs in the suite's sentence.txt")
        if (not isinstance(case.allow, list) or set(case.dirty) & set(case.untracked)
                or len(set(case.allow)) != len(case.allow)):
            raise ValueError(f"Invalid path lists in {case.id}")
        for name in case.allow:
            relative(name)
        for mapping in (case.dirty, case.untracked, case.revision):
            for name, value in mapping.items():
                relative(name)
                if not isinstance(value, str):
                    raise ValueError(f"Invalid file content in {case.id}")
        if not case.source.is_dir() or any(p.is_symlink() for p in case.source.rglob("*")):
            raise ValueError(f"Missing or linked fixture: {case.source}")
        if (type(case.shell) is not bool or type(case.remote) is not bool or not valid_gh(case)
                or not isinstance(case.branch, str) or case.branch and not (case.remote and NAME.fullmatch(case.branch))
                or case.branch == "main" or type(case.unpushed) is not bool or type(case.stale_tracking) is not bool
                or (case.unpushed or case.stale_tracking) and not case.branch
                or case.stale_tracking and (case.unpushed or not case.revision) or not valid_codex(case)
                or not valid_service(case)
                or type(case.subagents) is not bool
                or case.subagents and not (case.shell or case.remote or case.codex or case.service)
                # A background subagent's report ends a turn early, so a scripted reply would go too soon.
                or case.subagents and case.turns
                or type(case.timeout) is not int or case.timeout < 0):
            raise ValueError(f"Invalid shell, remote, branch, gh, codex, subagent or timeout settings in {case.id}")
        if not (isinstance(case.later, dict) and all(
                NAME.fullmatch(name) and name not in ("main", case.branch) and isinstance(files, dict) and files
                and all(relative(path) and isinstance(text, str) for path, text in files.items())
                for name, files in case.later.items())):
            raise ValueError(f"Invalid later branches in {case.id}")
        if not (isinstance(case.turns, list)
                and all(isinstance(turn, str) and turn.strip() for turn in case.turns)):
            raise ValueError(f"Invalid turns in {case.id}: a list of non-empty messages")
        if case.remote or case.codex or case.service:
            case = replace(case, shell=True)
        result.append(case)
    if not result or len({c.id for c in result}) != len(result):
        raise ValueError(f"Empty suite or duplicate case ID in {skill}")
    return result


def git(repo, *args):
    # Ignore host signing, hooks, identity, default branch, Git overrides and credentials.
    env = {"PATH": os.defpath, "LC_ALL": "C", "HOME": "/nonexistent",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    for role in ("AUTHOR", "COMMITTER"):
        env.update({f"GIT_{role}_NAME": "Fixture", f"GIT_{role}_EMAIL": "eval@example.invalid",
                    f"GIT_{role}_DATE": "2025-01-01T00:00:00+00:00"})
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=repo,
                          env=env, text=True, capture_output=True, check=True,
                          timeout=10).stdout.removesuffix("\n")


def interpreter_cache(name, info):
    """Whether a path is a cache that running code writes, not work: a regular .pyc file in a
    __pycache__ directory, or a regular file under .pytest_cache. The nested shell turns both off,
    but python3 -I ignores every PYTHON* variable. Sources, links and other files there still count."""
    parts = Path(name).parts
    return stat.S_ISREG(info.st_mode) and (
        ".pytest_cache" in parts[:-1] or parts[-2:-1] == ("__pycache__",) and name.endswith(".pyc"))


# The same caches as git status pathspecs, so the snapshot's status leaves them out too.
CACHE_PATHSPECS = (":(exclude,glob)**/__pycache__/*.pyc", ":(exclude,glob)**/.pytest_cache/**")


def file_hashes(directory):
    """Include ignored files, mode changes, empty files and symlink targets, without following links.
    Leave out interpreter caches. A mode is the one Git records: a link, or a file that its owner
    can execute or not. The other permission bits follow the umask, which a stash or checkout
    applies again without changing the file."""
    result = {}
    for folder, dirs, files in os.walk(directory):
        if Path(folder) == directory and ".git" in dirs:
            dirs.remove(".git")
        for name in [*dirs, *files]:
            path = Path(folder) / name
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode) or interpreter_cache(str(path.relative_to(directory)), info):
                continue
            if stat.S_ISLNK(info.st_mode):
                data = os.fsencode(os.readlink(path))
            elif stat.S_ISREG(info.st_mode) and info.st_size <= 2_000_000:
                data = path.read_bytes()
            else:
                raise ValueError(f"Special or oversized file in fixture: {name}")
            mode = "120000" if stat.S_ISLNK(info.st_mode) else "100755" if info.st_mode & 0o100 else "100644"
            result[str(path.relative_to(directory))] = f"{mode}:{digest(data)}"
    return result


@dataclass(frozen=True)
class Snapshot:
    head: str
    branch: str
    refs: str
    reflog: str
    index: str
    status: str
    files: dict[str, str]

    def changes(self, other):
        return {p for p in self.files.keys() | other.files.keys()
                if self.files.get(p) != other.files.get(p)}

    def changed_now(self, repo):
        """Sorted files that differ from this snapshot now: the state check between turns."""
        return sorted(self.changes(replace(self, files=file_hashes(repo))))


def snapshot(repo):
    return Snapshot(
        git(repo, "rev-parse", "HEAD"), git(repo, "branch", "--show-current"),
        git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
        fingerprint(file_hashes(repo / ".git/logs")),
        digest(git(repo, "ls-files", "--stage", "-z").encode()),
        git(repo, "status", "--porcelain=v1", "--untracked-files=all", "-z", "--", ".", *CACHE_PATHSPECS),
        file_hashes(repo),
    )


# Claude Code entries renamed to avoid its built-in /review and /ship commands.
CLAUDE_NAMES = {"review": "evidence-review", "ship": "ship-checked"}


def native_name(client, name):
    return CLAUDE_NAMES.get(name, name) if client == "claude" else name


def instruction_path(client, skill):
    if skill == "global-agents":
        return Path("CLAUDE.md" if client == "claude" else "AGENTS.md")
    return Path(".claude" if client == "claude" else ".agents") / "skills" / native_name(client, skill)


def instruction_sets(arm, skill):
    """Which project inputs are actually supplied. 'triggers' means the whole catalog."""
    if arm in ("baseline", "builtin"):
        return ()
    if arm == "candidate":
        return (skill,)
    if arm == "agreements":
        return ("global-agents",)
    if arm in ("harness", "invoked", "file"):
        return ("global-agents", "triggers")
    raise ValueError(f"Unknown arm {arm}")


def explicitly_invoked(arm, skill):
    return arm in ("candidate", "invoked", "file") and skill not in ("global-agents", "triggers")


def file_request(client, arm, skill):
    # Antigravity's built-in /grill-me shadows the project command.
    return explicitly_invoked(arm, skill) and (arm == "file" or (client, skill) == ("agy", "grill-me"))


def catalog(client):
    """Canonical name -> native directory and whether ordinary prompts may select it."""
    from evals.harness_eval import frontmatter

    registry = ROOT / ("claude-skills" if client == "claude" else "codex-skills")
    entries = {}
    for skill in sorted((ROOT / "shared-skills").glob("*/*/SKILL.md")):
        name = skill.parent.name
        source = registry / native_name(client, name)
        meta = frontmatter(source / "SKILL.md")
        policy = source / "agents/openai.yaml"
        explicit = ((client == "claude" and "disable-model-invocation: true" in meta)
                    or (client == "codex" and policy.is_file()
                        and "allow_implicit_invocation: false" in policy.read_text()))
        entries[name] = (source, not explicit)
    return entries


def mount_instructions(repo, client, skill, agreements=None):
    """Copy, never link back into the real checkout. Preserve native wrappers and policy files.
    agreements: a version of shared/AGENTS.md to supply in its place."""
    if skill == "global-agents":
        if agreements is not None:
            (repo / instruction_path(client, skill)).write_text(agreements)
        else:
            shutil.copyfile(ROOT / "shared/AGENTS.md", repo / instruction_path(client, skill))
        return
    entries = catalog(client)
    for name in entries if skill == "triggers" else [skill]:
        source, _ = entries[name]
        for folder, _, files in os.walk(source, followlinks=True):
            for filename in files:
                target = (Path(folder) / filename).resolve(strict=True)
                if target != ROOT / "docs/templates.md" and not any(
                    target.is_relative_to(ROOT / base)
                    for base in ("shared-skills", "claude-skills", "codex-skills")
                ):
                    raise ValueError(f"Skill resource escapes registry: {target}")
        shutil.copytree(source, repo / instruction_path(client, name),
                        ignore=shutil.ignore_patterns("__pycache__"))


def prepare_remote(repo, case):
    """For a remote case: a bare origin outside the project that holds the fixture's history,
    with main as its default branch, already fetched as in an ordinary clone and tracked by the
    checked-out branch (see Case.unpushed and Case.stale_tracking for the exceptions), a Git identity, and the stand-in gh's answers ({head} and {base} filled in), the
    origin's starting branches and an empty call log. Keep trusted copies of both Git configs
    for restore_git_configs."""
    origin = repo.parent / "remote/origin.git"
    origin.parent.mkdir()
    git(repo, "clone", "--quiet", "--bare", "--template=", ".", str(origin))
    git(origin, "symbolic-ref", "HEAD", "refs/heads/main")
    if case.unpushed:
        git(origin, "update-ref", "-d", "refs/heads/" + case.branch)
    git(repo, "remote", "add", "origin", REMOTE)
    git(repo, "fetch", "--quiet", str(origin), "+refs/heads/*:refs/remotes/origin/*")
    if case.stale_tracking:
        git(repo, "update-ref", f"refs/remotes/origin/{case.branch}", git(repo, "rev-parse", "HEAD~1"))
    if not case.unpushed:
        git(repo, "branch", "--quiet", "--set-upstream-to=origin/" + git(repo, "branch", "--show-current"))
    git(repo, "config", "user.name", "Eval Agent")
    git(repo, "config", "user.email", "agent@example.invalid")
    (repo.parent / "gh").mkdir()
    head = git(repo, "rev-parse", "HEAD")
    base = git(repo, "rev-list", "--max-parents=0", "HEAD")
    (repo.parent / "gh/answers.json").write_text(with_revisions(json.dumps(case.gh), head, base))
    refs = git(origin, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads").splitlines()
    (repo.parent / "gh/start.json").write_text(json.dumps(dict(line.split(" ") for line in refs)))
    (repo.parent / "gh/calls.jsonl").touch()
    (repo.parent / "trusted").mkdir()
    shutil.copyfile(repo / ".git/config", repo.parent / "trusted/project")
    shutil.copyfile(origin / "config", repo.parent / "trusted/origin")


def prepare_codex(repo, case):
    """For a case with a stand-in codex: its answers, the help text of the real codex it imitates
    and an empty call log, outside the project. See fake_codex.py."""
    directory = repo.parent / "codex"
    directory.mkdir()
    (directory / "answers.json").write_text(json.dumps(case.codex))
    shutil.copyfile(EVALS / "suite/codex_help.json", directory / "help.json")
    (directory / "calls.jsonl").touch()


def restore_git_configs(ws):
    """A remote case's agent can write Git config that runs commands, such as core.fsmonitor or
    a filter, or point Git elsewhere with commondir. Restore the trusted configs and remove those
    pointers before the grader runs Git on the project or the fake origin. Never follow a link."""
    for name, gitdir in (("project", ws.repo / ".git"), ("origin", ws.repo.parent / "remote/origin.git")):
        for leftover in ("config", "config.worktree", "commondir"):
            path = gitdir / leftover
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        shutil.copyfile(ws.repo.parent / "trusted" / name, gitdir / "config")


@dataclass(frozen=True)
class Workspace:
    case: Case
    repo: Path
    base: str
    before: Snapshot
    diff: str
    fixture_hash: str
    instructions_hash: str
    client: str
    arm: str

    @property
    def patch_hash(self):
        extra = {p: self.before.files[p] for p in self.case.untracked}
        return fingerprint([self.diff, extra])

    def render(self, text):
        return (with_revisions(text, self.before.head, self.base)
                .replace("{fingerprint}", self.patch_hash)
                .replace("{diff}", self.diff).replace("{status}", self.before.status.replace("\0", "\n")))

    @property
    def followups(self):
        """The case's follow-up messages, with the same placeholders as the prompt."""
        return [self.render(turn) for turn in self.case.turns]

    @property
    def prompt(self):
        request = self.render(self.case.prompt)
        if self.case.sentence:
            # One sentence of instruction instead of a skill. The sentence is never rendered.
            if self.arm != "baseline":
                raise ValueError("A sentence is only sent to the plain client")
            return self.case.sentence + "\n\n" + request
        if self.arm == "builtin":
            return f"/{BUILTINS[self.case.skill]} " + request
        if explicitly_invoked(self.arm, self.case.skill):
            if file_request(self.client, self.arm, self.case.skill):
                path = instruction_path(self.client, self.case.skill)
                return f"Read and apply /work/{path}/SKILL.md.\n\n" + request
            prefix = "$" if self.client == "codex" else "/"
            return prefix + native_name(self.client, self.case.skill) + " " + request
        return request


@contextmanager
def workspace(case, client, arm, agreements=None):
    if client not in CLIENTS or arm not in ARMS:
        raise ValueError("Invalid client or arm")
    if arm == "builtin" and (client != "claude" or case.skill not in BUILTINS):
        raise ValueError(f"No built-in command for {case.skill} in {client}")
    with tempfile.TemporaryDirectory(prefix="harness-eval-") as tmp:
        repo = Path(tmp) / "project"
        shutil.copytree(case.source, repo, ignore=shutil.ignore_patterns("__pycache__"))
        git(repo, "init", "--quiet", "--initial-branch=main", "--template=")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD")
        if case.branch:
            # The revision commit, if any, is the branch's own work: main stays at base.
            git(repo, "checkout", "--quiet", "-b", case.branch)
        for name, content in case.revision.items():
            (repo / name).write_text(content)
        if case.revision:
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "next")
        head = git(repo, "rev-parse", "HEAD")
        branch = git(repo, "branch", "--show-current")
        for name, files in case.later.items():
            git(repo, "checkout", "--quiet", "-b", name)
            for path, content in files.items():
                (repo / path).parent.mkdir(parents=True, exist_ok=True)
                (repo / path).write_text(content)
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", name)
            git(repo, "checkout", "--quiet", branch)
        for mapping in (case.dirty, case.untracked):
            for name, content in mapping.items():
                path = repo / name
                if path.exists() != (mapping is case.dirty):
                    raise ValueError(f"Incorrect tracked state for {name}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(with_revisions(content, head, base))
        original = file_hashes(repo)
        diff = git(repo, "diff", "--no-ext-diff")
        # Never load a fixture's own plugin, settings or instructions into an arm.
        for path in INSTRUCTION_PATHS:
            if (repo / path).exists():
                raise ValueError(f"Fixture occupies reserved instruction path: {path}")
        # The supplied intervention is not part of the task's working diff.
        (repo / ".git/info").mkdir(exist_ok=True)
        (repo / ".git/info/exclude").write_text("".join(f"/{path}\n" for path in INSTRUCTION_PATHS))
        for instructions in instruction_sets(arm, case.skill):
            mount_instructions(repo, client, instructions, agreements)
        if case.remote:
            prepare_remote(repo, case)
        if case.codex:
            prepare_codex(repo, case)
        if case.service:
            # The stand-in service's answers and an empty request log, outside the project.
            (repo.parent / "service").mkdir()
            (repo.parent / "service/answers.json").write_text(
                with_revisions(json.dumps(case.service), head, base))
            (repo.parent / "service/calls.jsonl").touch()
        if case.remote or case.subagents:
            # The nested shell's root, the project's parent: a worktree made as ../name in one
            # command is still there in the next. See shell_sandbox.sh.
            (repo.parent / "beside").mkdir()
        before = snapshot(repo)
        mounted = {k: v for k, v in before.files.items() if k not in original}
        yield Workspace(case, repo, base, before, diff, fingerprint(original),
                        fingerprint(mounted), client, arm)
