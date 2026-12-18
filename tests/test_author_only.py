"""Check that author-only working material stays out of the QTI package and points reports."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tests.support import PNG, run_cli


STATA = """```author-only
. regress price mpg
       price | Coefficient  Std. err.
-------------+-----------------------
         mpg |   -238.8943   53.07669
# Utkast – rådata
## Extra item {#extra .essay points="99"}
{{answer}}
![Unedited output](missing.png)
```"""


class AuthorOnlyTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.output = self.source.with_suffix(".zip")
        (self.source.parent / "figure.png").write_bytes(PNG)

    def write_exam(self, preamble="", note=""):
        blocks = [
            "---\ntitle: Practice exam\ntotal-points: 2\n---",
            preamble,
            "# Problem 1",
            '## Estimate {#estimate .numeric points="2" answer="12"}',
            "![Edited output](figure.png){.main}",
            "Read the coefficient from the figure.",
            note,
            "Your estimate is {{answer}}.",
        ]
        self.source.write_text("\n\n".join(filter(None, blocks)) + "\n", encoding="utf-8")

    def outputs(self):
        exported = run_cli("export", self.source, "-o", self.output, answers="y\n")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        questions = run_cli("questions", self.source)
        total = run_cli("check", self.source)
        self.assertEqual(questions.returncode, 0, questions.stderr)
        self.assertEqual(total.returncode, 0, total.stderr)
        return self.output.read_bytes(), json.loads(questions.stdout), json.loads(total.stdout)

    def test_stata_notes_do_not_change_export_or_points(self):
        self.write_exam()
        baseline = self.outputs()
        self.write_exam(preamble="```author-only\n# Preliminary results\n```", note=STATA)
        package, questions, total = self.outputs()
        self.assertEqual((package, questions, total), baseline)
        self.assertEqual([(q["id"], q["points"]) for q in questions], [("estimate", "2")])
        self.assertEqual((total["computed_total"], total["status"]), ("2", "match"))
        with ZipFile(self.output) as archive:
            item, = [name for name in archive.namelist() if name.startswith("item_")]
            xml = archive.read(item)
            self.assertIn(b"Read the coefficient from the figure.", xml)
            self.assertIn(b"Your estimate is", xml)
            image, = [name for name in archive.namelist() if name.endswith(".png")]
            self.assertIn(image.encode(), xml)
            self.assertEqual(archive.read(image), PNG)

    def test_ordinary_stata_code_fence_still_rejected(self):
        self.write_exam(note="```stata\nregress price mpg\n```")
        result = run_cli("export", self.source, "-o", self.output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsupported Markdown block: CodeBlock", result.stderr)
        self.assertFalse(self.output.exists())

    def test_unclosed_author_fence_reports_opening_line(self):
        self.write_exam()
        with self.source.open("a", encoding="utf-8") as stream:
            stream.write("\n```author-only\n. local covariate mpg\n. regress price `covariate'\n"
                         "\n## Context {#context .document}\n\nAnother prompt.\n")
        lines = self.source.read_text(encoding="utf-8").splitlines()
        opening_line = lines.index("```author-only") + 1
        for args in [("export", self.source, "-o", self.output),
                     ("questions", self.source),
                     ("check", self.source)]:
            with self.subTest(command=args[0]):
                result = run_cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Unclosed author-only fence on line {opening_line}", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
