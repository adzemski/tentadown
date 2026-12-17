"""Check candidate controls and execute the scoring rules written to the QTI ZIP."""
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tests.support import INSPERA, QTI, run_cli, score_response


class TrueFalseTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.output = self.source.with_suffix(".zip")

    def write_exam(self, items, total):
        self.source.write_text(f"---\ntitle: Pilot\ntotal-points: {total}\n---\n\n# Part\n\n{items}\n",
                               encoding="utf-8")

    def test_scored_controls_and_points_in_generated_package(self):
        self.write_exam(
            '## First {#first .true-false points="2.5" answer="TRUE"}\n\nOne plus one equals two.\n\n'
            '## Second {#second .true-false points="3" answer="false"}\n\nZero equals one.\n\n'
            '{{answer}}\n\nThis hint follows the response.\n\n'
            '## Rules {#rules .acknowledgement}\n\n[I have read the rules.]{.confirm}', 5.5)
        report = run_cli("questions", self.source)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual([(r["id"], r["points"]) for r in json.loads(report.stdout)],
                         [("first", "2.5"), ("second", "3"), ("rules", "0")])
        exported = run_cli("export", self.source, "-o", self.output)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        with ZipFile(self.output) as z:
            assessment = ET.fromstring(z.read("assessment.xml"))
            items = [ET.fromstring(z.read(ref.attrib["href"]))
                     for ref in assessment.iter(QTI + "assessmentItemRef")]
        self.assertEqual([i.attrib["title"] for i in items], ["First", "Second", "Rules"])
        for item, key, points in zip(items[:2], ("True", "False"), (Decimal("2.5"), Decimal("3"))):
            with self.subTest(key=key):
                body = item.find(QTI + "itemBody")
                [control] = body.findall(QTI + "choiceInteraction")
                self.assertEqual(control.get(INSPERA + "variant"), "true_false")
                self.assertEqual(control.get("maxChoices"), "1")
                self.assertEqual(control.get("shuffle"), "false")
                decl = item.find(QTI + "responseDeclaration")
                self.assertEqual(decl.get("identifier"), control.get("responseIdentifier"))
                self.assertEqual((decl.get("baseType"), decl.get("cardinality")), ("identifier", "single"))
                choices = {choice.text.strip(): choice.attrib["identifier"]
                           for choice in control.findall(QTI + "simpleChoice")}
                self.assertEqual(list(choices), ["True", "False"])
                self.assertEqual(len(set(choices.values())), 2)
                self.assertEqual(decl.findtext(QTI + "correctResponse/" + QTI + "value"), choices[key])
                for label, identifier in choices.items():
                    expected = (points, "feedback_correct") if label == key else (0, "feedback_wrong")
                    self.assertEqual(score_response(item, identifier), expected)
                self.assertEqual(score_response(item, None), (0, "feedback_unanswered"))
                index = list(body).index(control)
                following = "".join("".join(e.itertext()) for e in list(body)[index + 1:]).strip()
                self.assertEqual(following, "" if key == "True" else "This hint follows the response.")
        ack = items[-1]
        self.assertIsNone(ack.find(f".//{QTI}correctResponse"))
        self.assertEqual([c.text.strip() for c in ack.iter(QTI + "simpleChoice")], ["Yes", "No"])

    def test_invalid_keys_and_field_placement(self):
        for attrs, prompt in [("", "Decide."), ('answer="maybe"', "Decide."),
                              ('answer="yes"', "Decide."), ('answer="true"', "Here {{answer}} now."),
                              ('answer="false"', "{{answer}}\n\n{{answer}}")]:
            with self.subTest(attrs=attrs, prompt=prompt):
                self.write_exam(f'## Decide {{#statement .true-false points="1" {attrs}}}\n\n{prompt}', 1)
                result = run_cli("export", self.source, "-o", self.output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("statement", result.stderr)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
