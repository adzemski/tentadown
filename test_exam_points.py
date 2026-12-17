"""Integration checks for the Markdown points commands and QTI build gate."""
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parent


def cli(script, *arguments):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *map(str, arguments)],
        capture_output=True, text=True,
    )


class ExamPointsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "exam.md"

    def write_exam(self, items, total=None):
        declaration = "" if total is None else f"total-points: {total}\n"
        self.source.write_text(
            f"---\ntitle: Example\n{declaration}---\n\n# Problem\n\n{items}\n",
            encoding="utf-8",
        )

    def report(self, command, expected_exit=0):
        result = cli("exam_points.py", command, self.source)
        self.assertEqual(result.returncode, expected_exit, result.stderr or result.stdout)
        return json.loads(result.stdout)

    def test_question_and_section_points(self):
        self.write_exam('''## Notice {#notice .document}

![Optional image](missing.png)

## Confirm {#confirm .acknowledgement}

[Read]{.confirm}

# Part A

## A1 {#a1 .numeric points="2" answer="1"}

{{answer}}

## A2 {#a2 .essay points="3"}

Explain.

# Part B

## B1 {#b1 .short-text points="4"}

Describe.''', 9)
        rows = self.report("questions")
        self.assertEqual([(r["id"], r["type"], r["points"]) for r in rows], [
            ("notice", "document", "0"), ("confirm", "acknowledgement", "0"),
            ("a1", "numeric", "2"), ("a2", "essay", "3"), ("b1", "short-text", "4"),
        ])
        self.assertEqual(rows[-1]["title"], "B1")
        self.assertEqual(rows[-1]["section"], "Part B")
        check = self.report("check")
        self.assertEqual([(s["section_number"], s["section"], s["points"]) for s in check["sections"]],
                         [(1, "Problem", "0"), (2, "Part A", "5"), (3, "Part B", "4")])
        self.assertEqual(check["computed_total"], "9")
        self.assertEqual(check["declared_total"], "9")
        self.assertEqual(check["status"], "match")

    def test_decimal_maxima_and_total_status(self):
        questions = ('## A {#a .essay points="0.1"}\n\nExplain.\n\n'
                     '## B {#b .short-text points="0.2"}\n\nDescribe.')
        output = self.source.with_suffix(".zip")
        for declared, status in (("0.3", "match"), ("1", "mismatch"), (None, "undeclared")):
            with self.subTest(status=status):
                self.write_exam(questions, declared)
                rows = self.report("questions")
                self.assertEqual([row["points"] for row in rows], ["0.1", "0.2"])
                check = self.report("check", expected_exit=0 if status == "match" else 1)
                self.assertEqual(Decimal(check["computed_total"]), Decimal("0.3"))
                self.assertEqual(check["declared_total"], declared)
                self.assertEqual(check["status"], status)
                output.unlink(missing_ok=True)
                result = cli("build_exam.py", self.source, "-o", output)
                self.assertEqual(result.returncode == 0, status != "mismatch", result.stderr)
                self.assertEqual(output.is_file(), status != "mismatch")

    def test_invalid_question_cannot_contribute_to_a_passing_total(self):
        for header in ('.essay', '.essay points="NaN"', '.essay points="-1"',
                       '.document points="3"', '.unknown points="2"'):
            with self.subTest(header=header):
                self.write_exam(f"## A {{#a {header}}}\n\nExplain.", "0")
                for command in ("questions", "check"):
                    result = cli("exam_points.py", command, self.source)
                    self.assertEqual(result.returncode, 2)
                    self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
