"""Verify that new exam folders are ready to edit and safe to create."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.support import run_cli

ROOT = Path(__file__).resolve().parents[1]


class InitTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)

    def run_ok(self, *args):
        result = run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_current_folder_without_pandoc(self):
        result = subprocess.run(
            [sys.executable, "-m", "tentadown", "init"],
            cwd=self.folder, capture_output=True, encoding="utf-8",
            env=dict(os.environ, PATH="", PYTHONPATH=str(ROOT / "src")),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in self.folder.iterdir()},
                         {"exam.md", "AGENTS.md", "figures", "handouts"})
        for folder in ("figures", "handouts"):
            self.assertTrue((self.folder / folder).is_dir())
        instructions = (self.folder / "AGENTS.md").read_text(encoding="utf-8")
        for command in ("guide", "check", "export"):
            self.assertIn(f"tentadown {command}", instructions)
        text = (self.folder / "exam.md").read_text(encoding="utf-8")
        self.assertIn("format: tentadown", text)
        self.assertNotIn("author-only", text)

    def test_optional_examples_export_only_when_copied_out(self):
        def outputs(folder, *options):
            self.run_ok("init", folder, *options)
            exam = folder / "exam.md"
            questions = json.loads(self.run_ok("questions", exam))
            report = json.loads(self.run_ok("check", exam))
            self.run_ok("export", exam)
            return questions, report, exam.with_suffix(".qti.zip").read_bytes()

        baseline = outputs(self.folder / "plain")
        questions, report, _ = baseline
        self.assertEqual([q["type"] for q in questions], ["document"])
        self.assertEqual(report["computed_total"], "0")
        project = self.folder / "Course A" / "midterm"
        self.assertEqual(outputs(project, "--with-examples"), baseline)

        exam = project / "exam.md"
        source = exam.read_text(encoding="utf-8")
        block = source.split("```author-only\n")[1].split("\n```")[0]
        samples = block[block.index("## "):]
        exam.write_text(source.replace("total-points: 0", "total-points: 9") + "\n" + samples,
                        encoding="utf-8")
        self.run_ok("export", exam, "-o", project / "active.zip")
        active = json.loads(self.run_ok("questions", exam))
        self.assertEqual({q["type"] for q in active},
                         {"document", "numeric", "text-entry", "multiple-choice",
                          "multiple-response", "short-text"})

    def test_existing_folder_and_assets(self):
        (self.folder / "figures").mkdir()
        image = self.folder / "figures" / "picture.png"
        image.write_bytes(b"existing image")
        self.run_ok("init", self.folder)
        self.assertEqual(image.read_bytes(), b"existing image")
        self.assertTrue((self.folder / "handouts").is_dir())

    def test_conflicts_leave_project_untouched(self):
        for name in ("exam.md", "AGENTS.md", "figures", "handouts"):
            with self.subTest(name=name):
                folder = self.folder / name
                folder.mkdir()
                path = folder / name
                path.write_bytes(b"keep")
                result = run_cli("init", folder)
                self.assertEqual(result.returncode, 1)
                self.assertIn(name, result.stderr)
                self.assertEqual(list(folder.iterdir()), [path])
                self.assertEqual(path.read_bytes(), b"keep")

    def test_dangling_symlink(self):
        link = self.folder / "AGENTS.md"
        try:
            link.symlink_to(self.folder / "missing.md")
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Cannot create symbolic links: {exc}")
        result = run_cli("init", self.folder)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(link.is_symlink())
        self.assertEqual(list(self.folder.iterdir()), [link])
