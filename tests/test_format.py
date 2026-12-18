"""Verify that the optional Markdown format marker stays out of the QTI package."""
from pathlib import Path
import tempfile
import unittest

from tests.support import run_cli


class FormatTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"

    def write_exam(self, extra=""):
        self.source.write_text(
            "---\n" + extra + "title: Quiz\ntotal-points: 1\n---\n\n# Part 1\n\n"
            '## Sum {#sum .numeric points="1" answer="4"}\n\n2 + 2 = {{answer}}.\n',
            encoding="utf-8",
        )

    def cli(self, *args):
        result = run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_marker_preserves_reports_and_export(self):
        def outputs(output):
            self.cli("export", self.source, "-o", output)
            return (self.cli("questions", self.source), self.cli("check", self.source),
                    output.read_bytes())

        self.write_exam()
        baseline = outputs(self.source.with_name("unmarked.zip"))
        self.write_exam("format: tentadown\n")
        self.assertEqual(outputs(self.source.with_name("marked.zip")), baseline)

    def test_import_adds_marker_and_round_trips(self):
        self.write_exam()
        self.cli("export", self.source)
        original = self.source.with_suffix(".qti.zip")
        imported = self.source.with_name("imported.md")
        self.cli("import", original, "-o", imported)
        header = imported.read_text(encoding="utf-8").split("---")[1]
        self.assertIn("format: tentadown", header.splitlines())
        self.cli("export", imported)
        self.cli("compare", original, imported.with_suffix(".qti.zip"))

    def test_reject_unsupported_format_and_unknown_metadata(self):
        for field, error in (("format: html", "format: tentadown"),
                             ("format: [tentadown]", "format: tentadown"),
                             ("formatt: tentadown", "Unknown exam metadata")):
            with self.subTest(field=field):
                self.write_exam(field + "\n")
                result = run_cli("check", self.source)
                self.assertEqual(result.returncode, 2)
                self.assertIn(error, result.stderr)
