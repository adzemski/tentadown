"""Exercise the skill installer with a disposable user account and no Pandoc."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.support import run_cli


class SkillTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name)
        self.codex = self.home / ".agents" / "skills" / "tentadown" / "SKILL.md"
        self.copilot = self.home / ".copilot" / "skills" / "tentadown" / "SKILL.md"

    def install(self, *args, code=0):
        with patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PATH=""):
            result = run_cli("install-skill", *args)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_agent_locations_and_repeat_install(self):
        result = self.install()
        self.assertIn(str(self.codex), result.stdout)
        self.assertFalse(self.copilot.exists())
        content = self.codex.read_bytes()
        self.assertEqual(content.splitlines()[:2], [b"---", b"name: tentadown"])
        self.assertIn(b"tentadown guide", content)
        self.install("--agent", "codex")
        self.assertEqual(self.codex.read_bytes(), content)
        result = self.install("--agent", "copilot")
        self.assertIn(str(self.copilot), result.stdout)
        self.assertEqual(self.copilot.read_bytes(), content)

    def test_protect_user_edits_and_neighboring_files(self):
        self.install()
        content = self.codex.read_bytes()
        self.codex.write_bytes(b"customized")
        notes = self.codex.with_name("notes.md")
        notes.write_bytes(b"private notes")
        self.assertIn("--force", self.install(code=1).stderr)
        self.assertEqual(self.codex.read_bytes(), b"customized")
        self.install("--force")
        self.assertEqual(self.codex.read_bytes(), content)
        self.assertEqual(notes.read_bytes(), b"private notes")

    def test_refuse_symlink_even_with_force(self):
        self.codex.parent.mkdir(parents=True)
        other = self.home / "other.md"
        try:
            self.codex.symlink_to(other)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Cannot create symbolic links: {exc}")
        self.install(code=1)
        self.assertFalse(other.exists())
        other.write_bytes(b"unrelated")
        self.install("--force", code=1)
        self.assertTrue(self.codex.is_symlink())
        self.assertEqual(other.read_bytes(), b"unrelated")

    def test_invalid_agent_does_not_create_files(self):
        self.install("--agent", "unknown", code=2)
        self.assertEqual(list(self.home.iterdir()), [])
