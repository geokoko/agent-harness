"""Category selection must preserve native command names and existing installs."""
from pathlib import Path
import contextlib
import io
import os
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Categories(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / ".agents/skills"
        self.claude = self.home / ".claude/skills"
        self.installer = ROOT / "scripts/install"

    def invoke(self, *args, ok=True):
        env = dict(os.environ, HOME=str(self.home), SUDO_USER="")
        result = subprocess.run([self.installer, *args], env=env, cwd=self.home,
                                text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout + result.stderr

    def clone(self, name, remote):
        root = self.home / name
        for folder in ("scripts", "codex-skills", "claude-skills", "shared-skills"):
            shutil.copytree(ROOT / folder, root / folder, symlinks=True,
                            ignore=shutil.ignore_patterns(".sessions"))
        subprocess.run(["git", "init", "-q", root], check=True)
        subprocess.run(["git", "-C", root, "remote", "add", "origin", remote], check=True)
        return root

    def test_session_directory_is_ignored_but_incomplete_commands_still_block_sync(self):
        source = self.clone("checkout", "https://github.com/example/tools.git")
        self.installer = source / "scripts/install"
        sessions = source / "claude-skills/.sessions"
        sessions.mkdir()
        (sessions / "state").write_text("unchanged")
        self.assertIn("Total: 24 skills", self.invoke("--list"))
        self.invoke("--sync", "--all", "--apply")
        self.assertFalse((self.claude / ".sessions").is_symlink())
        self.assertEqual((sessions / "state").read_text(), "unchanged")
        (source / "claude-skills/incomplete").mkdir()
        self.assertIn("incomplete native skill", self.invoke("--sync", "--apply", ok=False))

    def test_prune_removes_only_retired_links_for_selected_client(self):
        for folder, registry in ((self.codex, "codex-skills"), (self.claude, "claude-skills")):
            folder.mkdir(parents=True)
            (folder / "obsolete").symlink_to(ROOT / registry / "obsolete")
        (self.codex / "quiz").symlink_to(ROOT / "codex-skills/quiz")
        (self.codex / "alias").symlink_to(ROOT / "codex-skills/obsolete")
        (self.codex / "foreign").symlink_to(self.home / "other/codex-skills/foreign")
        (self.codex / "folder").mkdir()
        (self.codex / "file").write_text("mine")
        args = ("--client", "codex", "--prune")
        self.assertIn("obsolete", self.invoke(*args))
        self.assertTrue((self.codex / "obsolete").is_symlink())
        self.invoke(*args, "--apply")
        self.assertEqual({p.name for p in self.codex.iterdir()}, {"quiz", "alias", "foreign", "folder", "file"})
        self.assertTrue((self.claude / "obsolete").is_symlink())
        self.assertEqual((self.codex / "file").read_text(), "mine")

    def test_migrate_only_existing_selected_links_between_checkouts(self):
        old = self.clone("old", "git@github.com:example/tools.git")
        new = self.clone("new checkout", "https://github.com/example/tools")
        self.installer = new / "scripts/install"
        self.codex.mkdir(parents=True)
        for name in ("quiz", "review", "retired"):
            (self.codex / name).symlink_to(old / "codex-skills" / name)
        self.assertIn("conflict", self.invoke("--apply", ok=False))
        args = ("--category", "learning", "--migrate")
        preview = self.invoke(*args, "--dry-run")
        self.assertIn(str(old / "codex-skills/quiz"), preview)
        self.assertIn(str(new / "codex-skills/quiz"), preview)
        self.assertEqual((self.codex / "quiz").readlink(), old / "codex-skills/quiz")
        self.invoke(*args, "--apply")
        self.assertEqual((self.codex / "quiz").readlink(), new / "codex-skills/quiz")
        self.assertEqual((self.codex / "review").readlink(), old / "codex-skills/review")
        self.assertTrue((self.codex / "retired").is_symlink())
        self.assertEqual(len(list(self.codex.iterdir())), 3)
        self.assertFalse(self.claude.exists())

    def test_sync_migrates_adds_and_removes_within_selection(self):
        old = self.clone("old", "git@github.com:example/tools.git")
        new = self.clone("new", "https://github.com/example/tools.git")
        self.installer = old / "scripts/install"
        self.invoke("--category", "learning", "--apply")
        (self.claude / "ship-checked").symlink_to(old / "claude-skills/ship-checked")
        (self.claude / "retired").symlink_to(old / "claude-skills/retired")
        (self.claude / "foreign").symlink_to(self.home / "other/foreign")
        self.installer = new / "scripts/install"
        args = ("--sync", "--client", "claude", "--category", "software-engineering")
        preview = self.invoke(*args)
        self.assertIn("retired", preview)
        self.assertIn("quiz", preview)
        self.assertTrue((self.claude / "quiz").exists())
        self.invoke(*args, "--apply")
        self.assertEqual(len(list(self.claude.iterdir())), 11)
        self.assertFalse((self.claude / "retired").is_symlink())
        self.assertFalse((self.claude / "quiz").is_symlink())
        self.assertTrue((self.claude / "foreign").is_symlink())
        for name in ("ship-checked", "evidence-review"):
            self.assertEqual((self.claude / name).readlink(), new / "claude-skills" / name)
        self.assertEqual((self.codex / "quiz").readlink(), old / "codex-skills/quiz")
        self.assertEqual(self.invoke(*args, "--apply").count("ok:"), 10)

    def test_sync_preserves_conflicts_in_both_clients(self):
        other = self.clone("other", "https://github.com/other/tools.git")
        new = self.clone("new", "https://github.com/example/tools.git")
        self.installer = new / "scripts/install"
        self.codex.mkdir(parents=True)
        (self.codex / "retired").symlink_to(new / "codex-skills/retired")
        self.claude.mkdir(parents=True)
        dest = self.claude / "quiz"
        for kind in ("foreign", "unknown", "file", "dir"):
            if kind == "foreign":
                dest.symlink_to(other / "claude-skills/quiz")
            elif kind == "unknown":
                dest.symlink_to(self.home / "absent/claude-skills/quiz")
            elif kind == "file":
                dest.write_text("manual")
            else:
                dest.mkdir()
            for mode in ("--migrate", "--sync"):
                self.assertIn("conflict", self.invoke(mode, "--apply", ok=False))
                self.assertEqual(list(self.codex.iterdir()), [self.codex / "retired"])
                self.assertEqual(list(self.claude.iterdir()), [dest])
            if kind != "dir":
                dest.unlink()

    def test_umbrella_survives_until_legacy_links_are_repointed(self):
        self.claude.mkdir(parents=True)
        alias = self.claude / "geo"
        alias.symlink_to(ROOT / "claude-skills")
        (self.claude / "quiz").symlink_to("geo/quiz")
        self.invoke("--prune", "--apply")
        self.assertTrue((self.claude / "quiz/SKILL.md").is_file())
        self.invoke("--sync", "--category", "learning", "--apply")
        self.assertEqual((self.claude / "quiz").readlink(), ROOT / "claude-skills/quiz")
        self.assertFalse(alias.is_symlink())

    def test_umbrella_is_kept_for_a_retained_alias_in_the_other_client(self):
        self.claude.mkdir(parents=True)
        self.codex.mkdir(parents=True)
        alias = self.claude / "geo"
        alias.symlink_to(ROOT / "claude-skills")
        (self.codex / "custom").symlink_to(alias / "quiz")
        self.assertIn("keep:", self.invoke("--sync", "--client", "claude", "--apply"))
        self.assertTrue((self.codex / "custom/SKILL.md").is_file())

    def test_late_conflict_rolls_back_prunes_migrations_and_creations(self):
        helpers = runpy.run_path(str(ROOT / "scripts/skill_install.py"))
        change = helpers["Change"]
        self.codex.mkdir(parents=True)
        original = self.codex / "quiz"
        retired = self.codex / "retired"
        fresh = self.codex / "new"
        changed = self.codex / "manual"
        original.symlink_to("old/quiz")
        retired.symlink_to("old/retired")
        changes = [change(original, "old/quiz", "new/quiz"),
                   change(retired, "old/retired", None),
                   change(fresh, None, "new/skill"),
                   change(changed, "old/manual", None)]
        changed.write_text("changed since preflight")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "conflict"):
            helpers["install"](changes, True)
        self.assertEqual(os.readlink(original), "old/quiz")
        self.assertEqual(os.readlink(retired), "old/retired")
        self.assertFalse(fresh.is_symlink())
        self.assertEqual(changed.read_text(), "changed since preflight")

    def test_file_swapped_in_during_removal_is_restored(self):
        helpers = runpy.run_path(str(ROOT / "scripts/skill_install.py"))
        path = self.home / "retired"
        path.symlink_to("old/retired")
        rename = Path.rename

        def swap(source, dest):
            if source == path:
                path.unlink()
                path.write_text("manual edit")
            return rename(source, dest)

        with patch.object(Path, "rename", swap), self.assertRaisesRegex(ValueError, "conflict"):
            helpers["unlink_checked"](path, "old/retired")
        self.assertEqual(path.read_text(), "manual edit")
        self.assertEqual(list(self.home.iterdir()), [path])

    def test_ambiguous_modes_are_rejected(self):
        for args in (("--sync", "--list"), ("--migrate", "--prune"),
                     ("--prune", "--category", "learning"), ("--sy", "--apply")):
            self.invoke(*args, ok=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_inventory(self):
        listing = self.invoke("--list")
        for group, n in {"software-engineering": 10, "learning": 3, "agent-engineering": 3,
                         "reasoning": 4, "product-design": 4}.items():
            self.assertIn(f"{group} ({n})", listing)
        self.assertIn("$review /evidence-review", listing)
        self.assertIn("$ship /ship-checked", listing)
        self.assertIn("Total: 24 skills", listing)
        self.assertIn("unknown category", self.invoke("--category", "missing", "--apply", ok=False))
        self.invoke("--all")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_filter_then_extend(self):
        args = ["--client", "claude", "--category", "learning", "--category", "reasoning", "--apply"]
        self.invoke(*args)
        self.assertFalse(self.codex.exists())
        self.assertEqual(len(list(self.claude.iterdir())), 7)
        self.assertIn("ok:", self.invoke(*args))
        self.invoke("--all", "--apply")
        for path, client in ((self.codex, "codex"), (self.claude, "claude")):
            expected = {p.parent.name: p.parent for p in (ROOT / (client + "-skills")).glob("*/SKILL.md")}
            self.assertEqual({p.name: p.readlink() for p in path.iterdir()}, expected)

    def test_conflict_prevents_writes_to_both_clients(self):
        self.claude.mkdir(parents=True)
        other = self.claude / "unattended"
        other.symlink_to("missing")
        self.assertIn("conflict", self.invoke("--all", "--apply", ok=False))
        self.assertEqual(list(self.claude.iterdir()), [other])
        self.assertFalse(self.codex.exists())

    def test_nested_or_aliased_installation_refused(self):
        self.claude.parent.mkdir()
        self.claude.symlink_to(ROOT / "shared-skills")
        self.assertIn("source tree", self.invoke("--all", ok=False))
        self.claude.unlink()
        self.claude.mkdir()
        self.codex.parent.mkdir()
        self.codex.symlink_to(self.claude)
        self.assertIn("duplicate destination", self.invoke("--all", "--apply", ok=False))
        self.assertEqual(list(self.claude.iterdir()), [])
