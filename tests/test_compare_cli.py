"""Exercise the export and compare commands together on local files."""
from pathlib import Path
import tempfile
import unittest

from tests.support import run_cli


class CompareCliTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)

    def export(self, title):
        source = self.directory / f"{title}.md"
        source.write_text(
            f"---\ntitle: {title}\n---\n\n# Section\n\n"
            '## Fråga {#one .numeric points="2" answer="1"}\n\nSvar: {{answer}}\n',
            encoding="utf-8",
        )
        result = run_cli("export", source)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = source.with_suffix(".qti.zip")
        self.assertTrue(output.is_file())
        return output

    def test_compare_title_override_and_paths_with_spaces(self):
        original = self.export("Första versionen")
        revised = self.export("Andra versionen")

        mismatch = run_cli("compare", original, revised)
        self.assertEqual(mismatch.returncode, 1)
        self.assertIn("Test title", mismatch.stderr)
        self.assertIn("Första versionen", mismatch.stderr)

        match = run_cli("compare", original, revised, "--expected-title", "Andra versionen")
        self.assertEqual(match.returncode, 0, match.stderr)
        self.assertIn("Matched", match.stdout)

    def test_invalid_archive_and_missing_argument(self):
        invalid = self.directory / "invalid.zip"
        invalid.write_bytes(b"Invalid archive")
        result = run_cli("compare", invalid, invalid)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stderr)
        self.assertNotIn("Traceback", result.stderr)

        missing = run_cli("compare", invalid)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("usage:", missing.stderr)


if __name__ == "__main__":
    unittest.main()
