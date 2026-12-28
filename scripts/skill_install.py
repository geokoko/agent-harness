"""Discover canonical skills through their native entries and safely link selections."""
import argparse
from contextlib import ExitStack
from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import NamedTuple, Optional

CLIENTS = {"codex": (".agents", "$"), "claude": (".claude", "/")}


class Skill(NamedTuple):
    category: str
    name: str
    entries: dict


def parser():
    cli = argparse.ArgumentParser(allow_abbrev=False,
                                  description="Manage skill links. Default: additive dry run, both clients.")
    selection = cli.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="select every category (default)")
    selection.add_argument("--category", action="append", default=[], help="select a category, repeatable")
    cli.add_argument("--client", choices=(*CLIENTS, "both"), default="both")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prune", action="store_true", help="only remove retired harness links (all categories)")
    mode.add_argument("--migrate", action="store_true", help="only repoint existing selected harness links")
    mode.add_argument("--sync", action="store_true",
                      help="install and migrate selected skills, remove retired and unselected harness links")
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="show categories and available commands")
    action.add_argument("--apply", action="store_true", help="apply the requested link changes")
    action.add_argument("--dry-run", action="store_true", help="preview links without writing")
    return cli


def catalog(root):
    # A native entry can be a direct link, a thin adapter, or a wrapper
    # exposing an unchanged contract under .upstream.
    base = root / "shared-skills"
    found = {}
    for file in sorted(base.glob("*/*/SKILL.md")):
        name, category = file.parent.name, file.parent.parent.name
        if not all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", part) for part in (category, name)):
            raise ValueError(f"invalid category or skill name: {file}")
        if file.resolve(strict=True) != file:
            raise ValueError(f"expected a local shared contract: {file}")
        if name in found:
            raise ValueError(f"duplicate skill: {name}")
        found[name] = Skill(category, name, {})
    if not found:
        raise ValueError(f"no categorized skills in {root}")
    for client in CLIENTS:
        registry = root / (client + "-skills")
        for entry in sorted(registry.iterdir()):
            # Match the shell installers' */SKILL.md glob. Hidden entries hold client state.
            if entry.name.startswith("."):
                continue
            if not entry.is_dir() and not entry.is_symlink():
                continue
            if not (entry / "SKILL.md").is_file():
                raise ValueError(f"incomplete native skill: {entry}")
            target = next((p for p in (entry / ".upstream", entry / "contract.md", entry)
                           if p.is_symlink()), None)
            if target is None:
                raise ValueError(f"no shared contract: {entry}")
            dest = target.resolve(strict=True)
            folder = dest.parent if dest.name == "SKILL.md" else dest
            skill = found.get(folder.name)
            if not skill or folder != base / skill.category / skill.name or client in skill.entries:
                raise ValueError(f"invalid or duplicate native entry: {entry}")
            skill.entries[client] = entry
    for skill in found.values():
        if not skill.entries:
            raise ValueError(f"no native entry for {skill.name}")
    return list(found.values())


class Change(NamedTuple):
    path: Path
    before: Optional[str]
    after: Optional[str]


@lru_cache(maxsize=None)
def origin(root):
    """Compare local checkout identities without fetching or executing checkout code."""
    if not (root / ".git").exists() or not (root / "shared-skills").is_dir():
        return None
    try:
        result = subprocess.run(
            ["git", "--git-dir", str(root / ".git"), "config", "--local", "--no-includes",
             "--get", "remote.origin.url"], capture_output=True, timeout=5,
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    # SSH and HTTPS clones of the same GitHub repository share one identity.
    url = os.fsdecode(result.stdout).strip().rstrip("/").removesuffix(".git")
    match = re.fullmatch(r"(?:git@github\.com:|(?:ssh://git@|https://)github\.com/)"
                         r"([\w.-]+/[\w.-]+)", url, re.IGNORECASE)
    return match.group(1).lower() if match else None


def owner(path, target, client, roots):
    """A managed link names its own native entry, even after that entry retires."""
    registry = client + "-skills"
    source = path.parent / target
    if path.name == "geo" and source.name == registry:
        directory = source  # Legacy link exposing the whole registry.
    elif source.name == path.name and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.name):
        directory = source.parent
        if directory.name != registry and directory != path.parent / "geo":
            return None
    else:
        return None
    # Resolve the directory only. The final skill can be a symlink or missing.
    try:
        directory = directory.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if directory.name != registry or not directory.is_dir():
        return None
    checkout = directory.parent
    if checkout in roots:
        return checkout
    identity = origin(checkout)
    if identity:
        matches = [root for root in roots if origin(root) == identity]
        if len(matches) == 1:
            return matches[0]
    return None


def destinations(clients, roots):
    if os.environ.get("SUDO_USER"):
        raise ValueError("run as the intended user, without sudo")
    trees = [root / name for root in roots for name in ("shared-skills", "codex-skills", "claude-skills")]
    folders = {}
    for client in clients:
        folder = Path.home() / CLIENTS[client][0] / "skills"
        for parent in (folder, *folder.parents):
            if os.path.lexists(parent) and not parent.is_dir():
                raise ValueError(f"obstructed directory: {parent}")
        folder = folder.resolve()
        if any(folder == tree or tree in folder.parents for tree in trees):
            raise ValueError(f"destination inside source tree: {folder}")
        for other in folders.values():
            if folder == other:
                raise ValueError(f"duplicate destination: {folder}")
            if other in folder.parents or folder in other.parents:
                raise ValueError(f"nested destination: {folder}")
        folders[client] = folder
    return folders


def uses_umbrella(alias, changes):
    # A retained link in either client may still go through this directory.
    for directory, _ in CLIENTS.values():
        folder = Path.home() / directory / "skills"
        if not folder.is_dir():
            continue
        for path in folder.resolve().iterdir():
            if not path.is_symlink() or path in changes:
                continue
            target = Path(os.path.abspath(path.parent / os.readlink(path)))
            if alias == target or alias in target.parents:
                return True
    return False


def plan(args, folders, roots, selected, inventory):
    changes = {}
    if not args.prune:
        for _, _, entries in selected:
            for client, source in entries.items():
                path = folders[client] / source.name
                if path.is_symlink():
                    before = os.readlink(path)
                    if before != str(source) and (
                        not (args.migrate or args.sync)
                        or owner(path, before, client, roots) != source.parent.parent
                    ):
                        raise ValueError(f"conflict: {path} already exists")
                elif os.path.lexists(path):
                    raise ValueError(f"conflict: {path} already exists")
                elif args.migrate:
                    continue
                else:
                    before = None
                changes[path] = Change(path, before, str(source))

    if args.prune or args.sync:
        for client, folder in folders.items():
            if not folder.is_dir():
                continue
            for path in sorted(folder.iterdir()):
                if path in changes or not path.is_symlink():
                    continue
                if args.prune and (client, path.name) in inventory:
                    continue
                before = os.readlink(path)
                if owner(path, before, client, roots):
                    changes[path] = Change(path, before, None)
        for folder in folders.values():
            alias = folder / "geo"
            if alias in changes and changes[alias].after is None and uses_umbrella(alias, changes):
                print(f"keep: {alias} is still in use")
                del changes[alias]
    return list(changes.values())


def unlink_checked(path, target):
    if not path.is_symlink() or os.readlink(path) != target:
        raise ValueError(f"conflict: {path} changed during installation")
    # Move the entry into an exclusive directory before unlinking it. A file
    # swapped in since the check must survive, even when undoing a failed run.
    staging = Path(tempfile.mkdtemp(dir=path.parent, prefix=".link-"))
    saved = staging / "entry"
    try:
        path.rename(saved)
        if not saved.is_symlink() or os.readlink(saved) != target:
            raise ValueError(f"conflict: {path} changed during installation")
        saved.unlink()
    finally:
        if os.path.lexists(saved):
            if os.path.lexists(path):
                raise ValueError(f"conflict: {path} changed, recover the original from {saved}")
            saved.rename(path)
        staging.rmdir()


def install(changes, apply):
    with ExitStack() as undo:
        for path, before, after in changes:
            if before == after:
                print(f"ok: {path} -> {after}")
                continue
            if after is None:
                detail = f"prune {path} -> {before}"
            elif before is None:
                detail = f"{path} -> {after}"
            else:
                detail = f"migrate {path}: {before} -> {after}"
            if not apply:
                print(f"dry-run: {detail}")
                continue
            if path.parent.resolve() != path.parent:
                raise ValueError(f"conflict: destination changed: {path.parent}")
            if before is not None:
                unlink_checked(path, before)
                undo.callback(path.symlink_to, before, target_is_directory=True)
            if after is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                # Creation is exclusive, including on rollback. Never overwrite a new occupant.
                path.symlink_to(after, target_is_directory=True)
                undo.callback(unlink_checked, path, after)
            print(f"apply: {detail}")
        undo.pop_all()
    if not changes:
        print("No changes.")


def run(args, collections, discover=catalog):
    clients = list(CLIENTS) if args.client == "both" else [args.client]
    selected, categories, canonical, native = [], set(), set(), set()
    try:
        if args.list and (args.prune or args.migrate or args.sync):
            raise ValueError("--list cannot preview link changes. Use --dry-run.")
        if args.prune and args.category:
            raise ValueError("retired links have no current category. Use --prune with --client or --all.")
        for label, root in collections:
            for skill in discover(root):
                categories.add(skill.category)
                entries = {c: skill.entries[c] for c in clients if c in skill.entries}
                if not entries:
                    continue
                names = {(c, path.name) for c, path in entries.items()}
                if skill.name in canonical or names & native:
                    raise ValueError(f"duplicate skill or command: {skill.name}")
                canonical.add(skill.name)
                native.update(names)
                if not args.category or skill.category in args.category:
                    selected.append((label, skill.category, entries))
        unknown = set(args.category) - categories
        if unknown:
            raise ValueError("unknown category: " + ", ".join(sorted(unknown)))
        if not selected:
            raise ValueError("no skills selected")
        if args.list:
            for label, _ in collections:
                groups = {}
                for group, category, entries in selected:
                    if label == group:
                        commands = " ".join(CLIENTS[c][1] + p.name for c, p in entries.items())
                        groups.setdefault(category, []).append(commands)
                if label and groups:
                    print(label)
                for category, commands in groups.items():
                    print(f"{category} ({len(commands)})")
                    for command in commands:
                        print("  " + command)
            print(f"Total: {len(selected)} skills")
            return
        roots = [root for _, root in collections]
        folders = destinations(clients, roots)
        install(plan(args, folders, roots, selected, native), args.apply)
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"install: {error}") from error
