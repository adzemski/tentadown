"""Exercise the two choice formats through Markdown, the points CLI and the QTI ZIP."""
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from test_author_only import PNG
from test_true_false import QTI, run_script, score_response


class ChoiceTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.output = self.source.with_suffix(".zip")

    def write_exam(self, items, total):
        self.source.write_text(f"---\ntitle: Choices\ntotal-points: {total}\n---\n\n# Part\n\n{items}\n",
                               encoding="utf-8")

    def test_controls_keys_assets_and_points(self):
        (self.source.parent / "figure.png").write_bytes(PNG)
        self.write_exam('''## Formula {#formula .multiple-choice points="1.5"}

Which option represents the plot?

- Horizontal axis in years
- Vertical axis in euros

Choose one answer.

- [ ] ![Regression output](figure.png)
- [x] $y=2x$
- [ ] *Neither*

This hint follows the choices.

## Statements {#statements .multiple-response points="4"}

Select all true statements.

- [x] First
- [ ] Second
- [x] Third''', "5.5")
        rows = run_script("exam_points.py", "questions", self.source)
        self.assertEqual(rows.returncode, 0, rows.stderr)
        self.assertEqual([(r["id"], r["type"], r["points"]) for r in json.loads(rows.stdout)],
                         [("formula", "multiple-choice", "1.5"), ("statements", "multiple-response", "4")])
        total = run_script("exam_points.py", "check", self.source)
        self.assertEqual(total.returncode, 0, total.stderr)
        self.assertEqual(json.loads(total.stdout)["computed_total"], "5.5")
        built = run_script("build_exam.py", self.source, "-o", self.output)
        self.assertEqual(built.returncode, 0, built.stderr)
        with ZipFile(self.output) as archive:
            assessment = ET.fromstring(archive.read("assessment.xml"))
            hrefs = [ref.attrib["href"] for ref in assessment.iter(QTI + "assessmentItemRef")]
            manifest = ET.fromstring(archive.read("imsmanifest.xml"))
            for href in hrefs:
                resource = manifest.find(f".//{{*}}resource[@href='{href}']")
                self.assertEqual(resource.findtext(".//{*}interactionType"), "choiceInteraction")
            items = [ET.fromstring(archive.read(href)) for href in hrefs]
            self.assertEqual([item.get("title") for item in items], ["Formula", "Statements"])
            for item, cardinality, keys in zip(items, ("single", "multiple"),
                                               (["choice_2"], ["choice_1", "choice_3"])):
                with self.subTest(cardinality=cardinality):
                    decl = item.find(QTI + "responseDeclaration")
                    self.assertEqual((decl.get("cardinality"), decl.get("baseType")), (cardinality, "identifier"))
                    self.assertEqual([v.text for v in decl.findall(QTI + "correctResponse/" + QTI + "value")], keys)
                    body = item.find(QTI + "itemBody")
                    control, = body.findall(QTI + "choiceInteraction")
                    self.assertEqual(control.get("responseIdentifier"), decl.get("identifier"))
                    self.assertEqual(control.get("shuffle"), "false")
                    options = control.findall(QTI + "simpleChoice")
                    self.assertEqual([c.get("identifier") for c in options], ["choice_1", "choice_2", "choice_3"])
                    for option in options:
                        self.assertNotIn("keyed", option.attrib)
                        self.assertNotRegex("".join(option.itertext()), "[☒☐]")
                    if cardinality == "single":
                        self.assertEqual(control.get("maxChoices"), "1")
                        self.assertIn("Horizontal axis in years", "".join(body.find(QTI + "ul").itertext()))
                        img = options[0].find(".//" + QTI + "img")
                        self.assertEqual((img.get("alt"), archive.read(img.attrib["src"])), ("Regression output", PNG))
                        self.assertEqual(options[1].findtext(f".//{QTI}span[@class='math-tex']"), r"\(y=2x\)")
                        self.assertEqual(options[2].findtext(".//" + QTI + "em"), "Neither")
                        following = list(body)[list(body).index(control) + 1:]
                        self.assertIn("This hint follows the choices.", "".join(t for e in following for t in e.itertext()))
                    else:
                        self.assertIn(control.get("maxChoices"), ("0", "3"))

        single, exact = items
        for value, score, feedback in [(None, 0, "unanswered"), ("choice_1", 0, "wrong"),
                                       ("choice_2", Decimal("1.5"), "correct"), ("choice_3", 0, "wrong")]:
            with self.subTest(value=value):
                self.assertEqual(score_response(single, value), (score, "feedback_" + feedback))
        for selected, score, feedback in [((), 0, "unanswered"), ((2,), 0, "wrong"), ((1,), 0, "wrong"),
                                          ((3, 1), 4, "correct"), ((1, 2, 3), 0, "wrong")]:
            with self.subTest(selected=selected):
                self.assert_score(exact, selected, score, feedback)

    def assert_score(self, item, selected, score, feedback):
        ids = [f"choice_{i}" for i in selected]
        self.assertEqual(score_response(item, ids), (score, "feedback_" + feedback))

    def test_per_true_credit_caps_penalties_and_thirds(self):
        self.write_exam('''## Capped {#capped .multiple-response points="4" scoring="per-true" wrong="-1" max-selections="2"}

- [x] A
- [ ] B
- [x] C
- [ ] D

## Thirds {#thirds .multiple-response points="1" scoring="per-true" max-selections="unlimited"}

- [ ] W
- [x] X
- [x] Y
- [x] Z''', "5")
        built = run_script("build_exam.py", self.source, "-o", self.output)
        self.assertEqual(built.returncode, 0, built.stderr)
        with ZipFile(self.output) as archive:
            assessment = ET.fromstring(archive.read("assessment.xml"))
            capped, thirds = [ET.fromstring(archive.read(ref.attrib["href"]))
                              for ref in assessment.iter(QTI + "assessmentItemRef")]
        self.assertEqual(capped.find(".//" + QTI + "choiceInteraction").get("maxChoices"), "2")
        self.assertIn(thirds.find(".//" + QTI + "choiceInteraction").get("maxChoices"), ("0", "4"))
        for selected, score, feedback in [((), 0, "unanswered"), ((2, 4), 0, "wrong"), ((1,), 2, "partially_correct"),
                                          ((2, 3), 1, "partially_correct"), ((3, 1), 4, "correct")]:
            with self.subTest(capped=selected):
                self.assert_score(capped, selected, score, feedback)
        for selected, score, feedback in [((), 0, "unanswered"), ((1,), 0, "wrong"),
                                          ((1, 2), Decimal(1) / 3, "partially_correct"),
                                          ((2, 4), Decimal(2) / 3, "partially_correct"),
                                          ((4, 2, 3), 1, "correct"), ((1, 2, 3, 4), 1, "partially_correct")]:
            with self.subTest(thirds=selected):
                self.assert_score(thirds, selected, score, feedback)

    def test_rejects_invalid_keys_options_and_scoring(self):
        single = ".multiple-choice"
        multi = ".multiple-response"
        two_keys = "- [x] First\n- [ ] Second\n- [x] Third"
        one_key = "- [x] First\n- [ ] Second"
        examples = [
            (single, two_keys), (single, "- [ ] A\n- [ ] B"), (multi, "- [ ] A\n- [ ] B"),
            (multi, "- [x] A\n- B"), (multi, "- [x] A"), (multi, "Plain prompt."),
            (multi, "- [x] A\n- [ ]"), (multi, "- Preamble\n    - [x] A\n    - [ ] B"),
            (multi, one_key + "\n\nSecond group.\n\n" + one_key),
            (single, one_key + "\n\n{{answer}}"), (multi, "- [x] {{answer}}\n- [ ] B"),
            (multi + ' scoring="per-true" max-selections="1"', two_keys),
            (multi + ' scoring="per-true" max-selections="4"', two_keys),
            (multi + ' scoring="per-true"', two_keys),
            (multi + ' scoring="per-true" max-selections="unlimited" wrong="1"', two_keys),
        ]
        for attrs, content in examples:
            with self.subTest(attrs=attrs, content=content):
                self.write_exam(f'## Invalid {{#invalid {attrs} points="4"}}\n\n{content}', 4)
                built = run_script("build_exam.py", self.source, "-o", self.output)
                self.assertNotEqual(built.returncode, 0)
                self.assertIn("invalid", built.stderr)
                self.assertFalse(self.output.exists())

        self.write_exam('## Invalid {#bad-key .multiple-choice points="4"}\n\n' + two_keys, 4)
        for command in ("questions", "check"):
            with self.subTest(command=command):
                result = run_script("exam_points.py", command, self.source)
                self.assertEqual(result.returncode, 2)
                self.assertIn("bad-key", result.stderr)


if __name__ == "__main__":
    unittest.main()
