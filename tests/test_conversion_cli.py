"""Check discovery and confirmation in the import and export commands."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile, is_zipfile

from tentadown.cli import EXAMPLE

ROOT = Path(__file__).resolve().parents[1]


class ConversionTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.exam = self.folder / "Spring exam.v2.md"
        self.archive = self.exam.with_suffix(".qti.zip")

    def cli(self, *args, answers="", ok=True):
        result = subprocess.run(
            [sys.executable, "-m", "tentadown", *args], cwd=self.folder,
            input=answers, capture_output=True, encoding="utf-8",
            env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
        )
        self.assertNotIn("Traceback", result.stderr)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def test_only_top_level_marked_exam_is_offered(self):
        legacy = self.folder / "old.md"
        legacy.write_text(EXAMPLE.replace("format: tentadown\n", ""), encoding="utf-8")
        (self.folder / "README.md").write_text("# Guide\n\n" + EXAMPLE, encoding="utf-8")
        (self.folder / "notes.md").write_text("---\nmeta:\n  format: tentadown\n---\n", encoding="utf-8")
        nested = self.folder / "subfolder"
        nested.mkdir()
        (nested / "exam.md").write_text(EXAMPLE, encoding="utf-8")
        self.exam.write_text(EXAMPLE.replace("format: tentadown", 'format: "tentadown" # exam'),
                             encoding="utf-8")
        self.assertIn(self.exam.name, self.cli("export", answers="y\n"))
        self.assertTrue(is_zipfile(self.archive))
        self.cli("export", legacy.name)
        self.assertTrue(is_zipfile(legacy.with_suffix(".qti.zip")))

    def test_discover_plain_zip_among_unrelated_archives(self):
        self.exam.write_text(EXAMPLE, encoding="utf-8")
        self.cli("export", self.exam.name, "-o", "Question set.zip")
        (self.folder / "bad.qti.zip").write_bytes(b"invalid")
        with ZipFile(self.folder / "other.zip", "w") as archive:
            archive.writestr("imsmanifest.xml", "<manifest/>")
        self.assertIn("Question set.zip", self.cli("import", answers="yes\n"))
        text = (self.folder / "Question set.md").read_text(encoding="utf-8")
        self.assertIn("format: tentadown", text)
        self.cli("import", "-o", "copy.md", answers="y\n")
        self.assertEqual((self.folder / "copy.md").read_text(encoding="utf-8"), text)

    def test_missing_and_ambiguous_inputs_require_a_path(self):
        for command in ("import", "export"):
            error = self.cli(command, answers="y\n", ok=False)
            self.assertRegex(error.lower(), r"path|file")
        for stem in ("one", "two"):
            (self.folder / (stem + ".md")).write_text(EXAMPLE, encoding="utf-8")
            self.cli("export", stem + ".md")
        for command, suffix in (("import", ".qti.zip"), ("export", ".md")):
            error = self.cli(command, answers="y\ny\n", ok=False)
            self.assertRegex(error.lower(), r"path|file")
            self.assertIn("one" + suffix, error)
            self.assertIn("two" + suffix, error)

    def test_selection_and_overwrite_require_separate_approval(self):
        self.exam.write_text(EXAMPLE, encoding="utf-8")
        for answer in ("n\n", "\n", ""):
            self.cli("export", answers=answer, ok=False)
            self.assertFalse(self.archive.exists())
        self.archive.write_bytes(b"old ZIP")
        self.cli("export", answers="y\nn\n", ok=False)
        self.assertEqual(self.archive.read_bytes(), b"old ZIP")
        self.cli("export", answers="yes\ny\n")
        self.assertTrue(is_zipfile(self.archive))
        self.exam.write_bytes(b"old Markdown")
        self.cli("import", answers="y\n", ok=False)
        self.assertEqual(self.exam.read_bytes(), b"old Markdown")
        self.cli("import", answers="y\nyes\n")
        self.assertIn("format: tentadown", self.exam.read_text(encoding="utf-8"))

    def test_explicit_input_only_prompts_for_existing_output(self):
        self.exam.write_text(EXAMPLE, encoding="utf-8")
        self.cli("export", self.exam.name)
        for command, source, output in (("export", self.exam, self.archive),
                                        ("import", self.archive, self.exam)):
            for target in (output, self.folder / ("custom" + output.suffix)):
                with self.subTest(command=command, target=target):
                    args = () if target == output else ("-o", target.name)
                    target.write_bytes(b"keep me")
                    prompt = self.cli(command, source.name, *args, answers="n\n", ok=False)
                    self.assertIn(target.name, prompt)
                    self.assertEqual(target.read_bytes(), b"keep me")
                    self.cli(command, source.name, *args, answers="y\n")
                    self.assertNotEqual(target.read_bytes(), b"keep me")

    def test_import_shares_init_templates_and_preserves_local_instructions(self):
        self.cli("init", "new", "--with-examples")
        starter = self.folder / "new"
        self.cli("export", "new/exam.md", "-o", "exam.zip")
        self.cli("import", "--with-examples", "-o", "course/quiz.md", answers="y\n")
        project = self.folder / "course"
        agents = project / "AGENTS.md"
        self.assertEqual(agents.read_bytes(), (starter / "AGENTS.md").read_bytes())
        self.assertFalse((self.folder / "AGENTS.md").exists())
        self.assertEqual({p.name for p in project.iterdir()}, {"quiz.md", "AGENTS.md"})
        sample = (starter / "exam.md").read_text(encoding="utf-8").split("```author-only")[1]
        text = (project / "quiz.md").read_text(encoding="utf-8")
        self.assertTrue(text.endswith("```author-only" + sample))
        self.cli("export", "course/quiz.md")
        self.cli("compare", "exam.zip", "course/quiz.qti.zip")

        agents.write_bytes(b"Course-specific instructions")
        self.cli("import", "exam.zip", "-o", "course/quiz.md", answers="yes\n")
        self.assertEqual(agents.read_bytes(), b"Course-specific instructions")
        self.assertNotIn(b"author-only", (project / "quiz.md").read_bytes())

    def test_failed_conversions_preserve_existing_files(self):
        self.exam.write_bytes(b"my notes")
        self.archive.write_bytes(b"original")
        for command, path in (("import", self.archive), ("export", self.exam)):
            self.cli(command, path.name, answers="y\n", ok=False)
            self.cli(command, path.name, "-o", path.name, answers="y\n", ok=False)
        self.assertEqual(self.exam.read_bytes(), b"my notes")
        self.assertEqual(self.archive.read_bytes(), b"original")
        self.assertFalse((self.folder / "AGENTS.md").exists())
