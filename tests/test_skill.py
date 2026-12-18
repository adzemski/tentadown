"""Exercise the skill installer with a disposable user account and no Pandoc."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tentadown.cli import main
from tests.support import run_cli


class SkillTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name)
        account = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PATH="")
        account.start()
        self.addCleanup(account.stop)
        self.codex = self.home / ".agents" / "skills" / "tentadown" / "SKILL.md"
        self.copilot = self.home / ".copilot" / "skills" / "tentadown" / "SKILL.md"
        self.claude = self.home / ".claude" / "skills" / "tentadown" / "SKILL.md"

    def install(self, *args, answers="", code=0):
        result = run_cli("install-skill", *args, answers=answers)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_agent_locations_and_repeat_install(self):
        content = (Path(__file__).resolve().parents[1] / "src/tentadown/skills/tentadown/SKILL.md").read_bytes()
        self.assertEqual(content.splitlines()[:2], [b"---", b"name: tentadown"])
        self.assertIn(b"tentadown guide", content)
        for agent, target in (("codex", self.codex), ("copilot", self.copilot), ("claude", self.claude)):
            with self.subTest(agent=agent):
                result = self.install("--agent", agent)
                self.assertEqual(result.stderr, "")
                self.assertIn(str(target), result.stdout)
                self.assertEqual(list(self.home.rglob("SKILL.md")), [target])
                self.assertIn("Already installed", self.install("--agent", agent).stdout)
                self.assertEqual(target.read_bytes(), content)
                target.unlink()

    def test_choose_agent_by_number_or_name(self):
        for answer, target in (("1", self.codex), ("2", self.copilot), ("3", self.claude),
                               ("codex", self.codex), ("copilot", self.copilot), ("claude", self.claude)):
            with self.subTest(answer=answer):
                result = self.install(answers=answer + "\n")
                self.assertIn("Codex", result.stderr)
                self.assertIn("GitHub Copilot", result.stderr)
                self.assertIn("Claude Code", result.stderr)
                self.assertIn(str(target), result.stdout)
                self.assertEqual(list(self.home.rglob("SKILL.md")), [target])
                target.unlink()

    def test_no_default_even_with_force(self):
        for answers in ("", "\n", "unknown\n"):
            with self.subTest(answers=answers):
                result = self.install("--force", answers=answers, code=1)
                self.assertIn("Codex", result.stderr)
                self.assertIn("GitHub Copilot", result.stderr)
                self.assertIn("Claude Code", result.stderr)
                self.assertEqual(list(self.home.iterdir()), [])

    def test_browse_for_skills_directory(self):
        with patch.object(sys, "stdin", StringIO("4\n4\n")), \
                patch("tentadown.skill.choose_folder", side_effect=[None, self.home]), \
                redirect_stderr(StringIO()) as errors, redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["install-skill"]), 1)
            self.assertIn("Cancelled", errors.getvalue())
            self.assertEqual(list(self.home.iterdir()), [])
            self.assertEqual(main(["install-skill"]), 0)
        target = self.home / "tentadown" / "SKILL.md"
        self.assertIn(str(target), output.getvalue())
        self.assertTrue(target.is_file())

    def test_browse_without_tkinter_suggests_explicit_path(self):
        with patch.dict(sys.modules, tkinter=None), patch.object(sys, "stdin", StringIO("4\n")), \
                redirect_stderr(StringIO()) as errors:
            self.assertEqual(main(["install-skill"]), 1)
        self.assertIn("--skills-dir", errors.getvalue())

    def test_custom_skills_directory(self):
        folder = self.home / "My skills"
        target = folder / "tentadown" / "SKILL.md"
        result = self.install("--skills-dir", folder)
        self.assertEqual(result.stderr, "")
        self.assertIn(str(target), result.stdout)
        self.assertEqual(list(self.home.rglob("SKILL.md")), [target])
        target.write_bytes(b"customized")
        self.assertIn("--force", self.install("--skills-dir", folder, code=1).stderr)
        self.assertEqual(target.read_bytes(), b"customized")

    def test_protect_user_edits_and_neighboring_files(self):
        self.install("--agent", "codex")
        content = self.codex.read_bytes()
        self.codex.write_bytes(b"customized")
        notes = self.codex.with_name("notes.md")
        notes.write_bytes(b"private notes")
        self.assertIn("--force", self.install("--agent", "codex", code=1).stderr)
        self.assertEqual(self.codex.read_bytes(), b"customized")
        self.install("--agent", "codex", "--force")
        self.assertEqual(self.codex.read_bytes(), content)
        self.assertEqual(notes.read_bytes(), b"private notes")

    def test_refuse_symlink_even_with_force(self):
        self.codex.parent.mkdir(parents=True)
        other = self.home / "other.md"
        try:
            self.codex.symlink_to(other)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Cannot create symbolic links: {exc}")
        self.install("--agent", "codex", code=1)
        self.assertFalse(other.exists())
        other.write_bytes(b"unrelated")
        self.install("--agent", "codex", "--force", code=1)
        self.assertTrue(self.codex.is_symlink())
        self.assertEqual(other.read_bytes(), b"unrelated")

    def test_invalid_destination_does_not_create_files(self):
        self.install("--agent", "unknown", code=2)
        self.install("--agent", "copilot", "--skills-dir", self.home / "skills", code=2)
        self.install("--skills-dir", "", code=1)
        self.assertEqual(list(self.home.iterdir()), [])
