"""Check installation diagnostics, the example exam and commands outside the checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests.support import run_cli

ROOT = Path(__file__).resolve().parents[1]


class ExampleTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)

    def test_example_help(self):
        self.assertIn("example", run_cli("--help").stdout)
        result = run_cli("example", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("example.md", result.stdout)
        self.assertIn("--output", result.stdout)

    def test_default_example_in_another_folder(self):
        result = subprocess.run(
            [sys.executable, "-m", "tentadown", "example"],
            cwd=self.folder, capture_output=True, encoding="utf-8",
            env=dict(os.environ, PATH="", PYTHONPATH=str(ROOT / "src")),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("example.md", result.stdout)
        exam = self.folder / "example.md"
        self.assertIn("format: tentadown", exam.read_text(encoding="utf-8").splitlines())
        report = run_cli("check", exam)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout)["computed_total"], "3")
        exported = run_cli("export", exam)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        imported = run_cli("import", self.folder / "example.qti.zip", "-o", self.folder / "copy.md")
        self.assertEqual(imported.returncode, 0, imported.stderr)

    def test_custom_path_and_no_overwrite(self):
        output = self.folder / "new folder" / "My exam.txt"
        result = run_cli("example", "-o", output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("{{answer}}", output.read_text(encoding="utf-8"))
        output.write_text("My edits", encoding="utf-8")
        result = run_cli("example", "--output", output)
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", result.stderr)
        self.assertIn("-o", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(output.read_text(encoding="utf-8"), "My edits")

    def test_dangling_symlink(self):
        target = self.folder / "missing.md"
        link = self.folder / "example.md"
        try:
            link.symlink_to(target)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Cannot create symbolic links: {exc}")
        result = run_cli("example", "-o", link)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(link.is_symlink())
        self.assertFalse(target.exists())


class InstallationTest(unittest.TestCase):
    def test_doctor(self):
        result = run_cli("doctor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Python ", result.stdout)
        self.assertIn("pandoc", result.stdout.lower())
        self.assertIn("Tentadown is ready.", result.stdout)

    def test_export_replaces_build(self):
        help_text = run_cli("--help")
        self.assertEqual(help_text.returncode, 0, help_text.stderr)
        self.assertIn("export", help_text.stdout)
        self.assertNotIn("build", help_text.stdout)
        self.assertEqual(run_cli("build", "--help").returncode, 2)

    def test_missing_pandoc(self):
        with patch.dict(os.environ, PATH=""):
            result = run_cli("doctor")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Install Pandoc 3", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_commands_from_another_directory(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "input.md"
            source.write_text(
                '---\ntitle: Test\ntotal-points: 1\n---\n\n# Section\n\n'
                '## Fråga {#one .numeric points="1" answer="1"}\n\n{{answer}}\n',
                encoding="utf-8",
            )

            def invoke(*args):
                result = subprocess.run(
                    [sys.executable, "-m", "tentadown", *args],
                    cwd=work, capture_output=True, encoding="utf-8",
                    env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            report = invoke("check", source.name)
            self.assertEqual(json.loads(report)["status"], "match")
            rows = invoke("questions", source.name)
            self.assertEqual(json.loads(rows)[0]["title"], "Fråga")
            invoke("export", source.name, "-o", "relative.zip")
            result = run_cli("export", source)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((Path(work) / "relative.zip").read_bytes(),
                             source.with_suffix(".qti.zip").read_bytes())
            self.assertIn("Matched", invoke("compare", "relative.zip", "input.qti.zip"))
