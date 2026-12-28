"""Category selection must preserve native command names and existing installs."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Categories(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / ".agents/skills"
        self.claude = self.home / ".claude/skills"

    def invoke(self, *args, ok=True):
        env = dict(os.environ, HOME=str(self.home), SUDO_USER="")
        result = subprocess.run([ROOT / "scripts/install", *args], env=env, cwd=self.home,
                                text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout + result.stderr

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
