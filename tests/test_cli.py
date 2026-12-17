"""Check installation diagnostics and the script entry points."""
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

    def test_launchers_from_another_directory(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "input.md"
            source.write_text(
                '---\ntitle: Test\ntotal-points: 1\n---\n\n# Section\n\n'
                '## Fråga {#one .numeric points="1" answer="1"}\n\n{{answer}}\n',
                encoding="utf-8",
            )

            def launch(script, *args):
                result = subprocess.run(
                    [sys.executable, str(ROOT / script), *args],
                    cwd=work, capture_output=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            report = launch("exam_points.py", "check", source.name)
            self.assertEqual(json.loads(report)["status"], "match")
            rows = launch("exam_points.py", "questions", source.name)
            self.assertEqual(json.loads(rows)[0]["title"], "Fråga")
            launch("export_exam.py", source.name, "-o", "script.zip")
            result = run_cli("export", source)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((Path(work) / "script.zip").read_bytes(),
                             source.with_suffix(".qti.zip").read_bytes())
            self.assertIn("Matched", launch("compare_exam.py", "script.zip", "input.qti.zip"))
