"""Exercise automatic text entry from Markdown through the packaged scoring rules."""
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tentadown.compare import Package
from tests.support import INSPERA, QTI, run_cli, score_response


def single_item(path):
    with ZipFile(path) as archive:
        package = Package(archive, strict=False)
        ref, = package.assessment.iter(QTI + "assessmentItemRef")
        return package.xml(ref.attrib["href"])


class TextEntryTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.output = self.source.with_suffix(".zip")

    def write_exam(self, items, total):
        self.source.write_text(
            f"---\ntitle: Terms\ntotal-points: {total}\n---\n\n# Part\n\n{items}\n", encoding="utf-8")

    def test_native_text_entry_scoring_structure(self):
        self.write_exam('## Reply {#reply .text-entry points="1" answers="red|blue"}\n\n{{answer}}', 1)
        exported = run_cli("export", self.source, "-o", self.output)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        item = single_item(self.output)
        self.assertEqual(item.get(INSPERA + "objectType"), "content_question_qti2_text_entry")
        # Native Text Entry leaves the override empty and caps points in response processing.
        defaults = {node.get("identifier"): node.findtext(f"{QTI}defaultValue/{QTI}value")
                    for node in item.findall(QTI + "templateDeclaration")}
        self.assertEqual(defaults["SCORE_ALL_CORRECT"], "")
        self.assertEqual(Decimal(defaults["SCORE_EACH_CORRECT"]), 1)
        self.assertEqual(Decimal(defaults["SCORE_EACH_WRONG"]), 0)
        self.assertEqual(Decimal(defaults["SCORE_UNANSWERED"]), 0)
        cap = item.findtext(
            f"{QTI}responseProcessing/{QTI}responseCondition[@{INSPERA}type='max_score_upper_bound']/"
            f"{QTI}responseIf/{QTI}setOutcomeValue[@identifier='SCORE']/{QTI}baseValue")
        self.assertEqual(Decimal(cap), 1)
        self.assertEqual({node.get("identifier") for node in item.findall(QTI + "modalFeedback")},
                         {"feedback_correct", "feedback_wrong", "feedback_unanswered", "feedback_partially_correct"})
        for match in item.iter(QTI + "stringMatch"):
            self.assertNotIn(INSPERA + "ignoredCharacters", match.attrib)
        self.assertEqual(score_response(item, "BLUE"), (1, "feedback_correct"))
        self.assertEqual(score_response(item, "BL UE"), (0, "feedback_wrong"))

    def test_scores_every_listed_answer_in_response_processing(self):
        answers = ("the red box", "red box", "red cube", "the red cube")
        self.write_exam('''## Label {#label .text-entry points="6" answers="the red box|red box|red cube|the red cube"}

Label: {{answer}}
''', 6)
        exported = run_cli("export", self.source, "-o", self.output)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        item = single_item(self.output)

        model_answers = item.findall(f"{QTI}responseDeclaration/{QTI}correctResponse/{QTI}value")
        self.assertEqual([answer.text for answer in model_answers], [answers[0]])
        match_groups = [group for group in item.iter(QTI + "or") if group.find(QTI + "stringMatch") is not None]
        self.assertEqual(len(match_groups), 3)  # Score, correct feedback, and partial-credit feedback.
        for group in match_groups:
            self.assertEqual([match.findtext(f"{QTI}baseValue[@baseType='string']") for match in group],
                             list(answers))
        for answer in (*answers, "THE RED CUBE"):
            with self.subTest(answer=answer):
                self.assertEqual(score_response(item, answer), (6, "feedback_correct"))
        for answer in ("cube", "the red cubes", "a label for the red box", "red  box"):
            with self.subTest(answer=answer):
                self.assertEqual(score_response(item, answer), (0, "feedback_wrong"))
        self.assertEqual(score_response(item, None), (0, "feedback_unanswered"))

    def test_inline_field_and_scoring(self):
        self.write_exam('''## Regression {#stage .text-entry points="2.5" answers="first stage | first-stage regression" input-width="24"}

The name of this regression is {{answer}}.

## Literal {#literal .text-entry points="1" answer="A&B|<C>" case-sensitive="true"}

The code is {{answer}}.
''', 3.5)
        listed = run_cli("questions", self.source)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual([(r["type"], r["points"]) for r in json.loads(listed.stdout)],
                         [("text-entry", "2.5"), ("text-entry", "1")])
        checked = run_cli("check", self.source)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(json.loads(checked.stdout)["computed_total"], "3.5")

        exported = run_cli("export", self.source, "-o", self.output)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        with ZipFile(self.output) as archive:
            assessment = ET.fromstring(archive.read("assessment.xml"))
            hrefs = [ref.attrib["href"] for ref in assessment.iter(QTI + "assessmentItemRef")]
            manifest = ET.fromstring(archive.read("imsmanifest.xml"))
            for href in hrefs:
                resource = manifest.find(f".//{{*}}resource[@href='{href}']")
                self.assertEqual(resource.findtext(".//{*}interactionType"), "textEntryInteraction")
            stage, literal = [ET.fromstring(archive.read(href)) for href in hrefs]
        for item in (stage, literal):
            decl = item.find(QTI + "responseDeclaration")
            self.assertEqual((decl.get("baseType"), decl.get("cardinality")), ("string", "single"))
            control, = item.iter(QTI + "textEntryInteraction")
            self.assertEqual(control.get("responseIdentifier"), decl.get("identifier"))
        paragraph = stage.find(f".//{QTI}itemBody/{QTI}p")
        control, = paragraph
        self.assertEqual((paragraph.text, control.get("expectedLength"), control.tail),
                         ("The name of this regression is ", "24", "."))
        self.assertNotIn("first stage", "".join(stage.find(QTI + "itemBody").itertext()).lower())
        self.assertNotIn("A&B|<C>", "".join(literal.find(QTI + "itemBody").itertext()))

        for answer in ("first stage", "FIRST STAGE", "first-stage regression"):
            with self.subTest(answer=answer):
                self.assertEqual(score_response(stage, answer), (Decimal("2.5"), "feedback_correct"))
        for answer in ("first", "a first stage", "first  stage", "first-stage regression."):
            with self.subTest(answer=answer):
                self.assertEqual(score_response(stage, answer), (0, "feedback_wrong"))
        self.assertEqual(score_response(stage, None), (0, "feedback_unanswered"))
        self.assertEqual(score_response(literal, "A&B|<C>"), (1, "feedback_correct"))
        for answer in ("a&b|<c>", "A&B", "<C>"):
            with self.subTest(answer=answer):
                self.assertEqual(score_response(literal, answer), (0, "feedback_wrong"))

    def test_invalid_keys_and_markers(self):
        marker = "{{answer}}"
        cases = [
            ("", marker), ('answer=""', marker), ('answer="x" answers="y|z"', marker),
            ('answers="x||y"', marker), ('answers="x|"', marker), ('answers="x| x"', marker),
            ('answers="GDP|gdp"', marker), ('answer="x" case-sensitive="maybe"', marker),
            ('answer="x" ignore-spaces="maybe"', marker),
            ('answers="OLS|O LS" ignore-spaces="true"', marker),
            (f'answer="{"x" * 501}"', marker), ('answer="x" input-width="0"', marker),
            ('answer="x"', "Missing."), ('answer="x"', marker + " and " + marker),
        ]
        for attrs, prompt in cases:
            with self.subTest(attrs=attrs, prompt=prompt):
                self.write_exam(f'## Term {{#term .text-entry points="1" {attrs}}}\n\n{prompt}', 1)
                exported = run_cli("export", self.source, "-o", self.output)
                self.assertNotEqual(exported.returncode, 0)
                self.assertIn("term", exported.stderr)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
