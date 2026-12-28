"""Discover canonical skills through their native entries and safely link selections."""
import argparse
import os
from pathlib import Path
import re
from typing import NamedTuple

CLIENTS = {"codex": (".agents", "$"), "claude": (".claude", "/")}


class Skill(NamedTuple):
    category: str
    name: str
    entries: dict


def parser():
    cli = argparse.ArgumentParser(description="List or install skill categories. Default: dry run, both clients.")
    selection = cli.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="select every category (default)")
    selection.add_argument("--category", action="append", default=[], help="select a category, repeatable")
    cli.add_argument("--client", choices=(*CLIENTS, "both"), default="both")
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="show categories and available commands")
    action.add_argument("--apply", action="store_true", help="create the previewed links")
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


def preflight(links, roots):
    if os.environ.get("SUDO_USER"):
        raise ValueError("run as the intended user, without sudo")
    trees = [root / name for root in roots for name in ("shared-skills", "codex-skills", "claude-skills")]
    targets = {}
    for source, folder in links:
        for parent in (folder, *folder.parents):
            if os.path.lexists(parent) and not parent.is_dir():
                raise ValueError(f"obstructed directory: {parent}")
        folder = folder.resolve()
        if any(folder == tree or tree in folder.parents for tree in trees):
            raise ValueError(f"destination inside source tree: {folder}")
        dest = folder / source.name
        if dest in targets:
            raise ValueError(f"duplicate destination: {dest}")
        if os.path.lexists(dest) and not (dest.is_symlink() and os.readlink(dest) == str(source)):
            raise ValueError(f"conflict: {dest} already exists")
        targets[dest] = source
    for dest in targets:
        if any(parent in targets for parent in dest.parents):
            raise ValueError(f"nested destination: {dest}")
    return targets


def install(targets, apply):
    created = []
    try:
        for dest, source in targets.items():
            action = "dry-run"
            if dest.is_symlink() and os.readlink(dest) == str(source):
                action = "ok"
            elif apply:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.symlink_to(source, target_is_directory=True)
                created.append((dest, source))
                action = "apply"
            print(f"{action}: {dest} -> {source}")
    except (OSError, KeyboardInterrupt):
        for dest, source in reversed(created):
            if dest.is_symlink() and os.readlink(dest) == str(source):
                dest.unlink()
        raise


def run(args, collections, discover=catalog):
    clients = list(CLIENTS) if args.client == "both" else [args.client]
    selected, categories, canonical, native = [], set(), set(), set()
    try:
        for label, root in collections:
            for skill in discover(root):
                categories.add(skill.category)
                if args.category and skill.category not in args.category:
                    continue
                entries = {c: skill.entries[c] for c in clients if c in skill.entries}
                if not entries:
                    continue
                names = {(c, path.name) for c, path in entries.items()}
                if skill.name in canonical or names & native:
                    raise ValueError(f"duplicate skill or command: {skill.name}")
                canonical.add(skill.name)
                native.update(names)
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
        links = [(path, Path.home() / CLIENTS[c][0] / "skills")
                 for _, _, entries in selected for c, path in entries.items()]
        install(preflight(links, [root for _, root in collections]), args.apply)
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"install: {error}") from error
