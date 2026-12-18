"""Language-specific content must share one key and one maximum per item."""
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tentadown.compare import compare_files
from tentadown.exporter import TEST_EXT, export_exam
from tentadown.importer import import_exam
from tentadown.markdown import read_exam
from tests.support import INSPERA, PNG, QTI, run_cli, score_response


HEADER = """---
title: Languages
lang: [sv-SE, en-US]
---
# Start

"""

CHOICE = """## Colour {#colour .multiple-choice points="2" shuffle="true"}

::: {lang="en-US" prompt="Select one:"}
What colour is snow?

- [x] White
- [ ] Green
:::

::: {lang="sv-SE" prompt="Välj ett alternativ:"}
Vilken färg har snö?

- [x] Vit
- [ ] Grön
:::
"""


class LanguagesTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.source = self.directory / "source.md"
        self.original = self.directory / "original.zip"
        self.editable = self.directory / "editable.md"

    def export(self, content):
        self.source.write_text(content, encoding="utf-8")
        export_exam(self.source, self.original)
        with ZipFile(self.original) as archive:
            self.members = {name: archive.read(name) for name in archive.namelist()}
        test = ET.fromstring(self.members["assessment.xml"])
        self.assertEqual(test.get(f"{{{TEST_EXT}}}supportedLanguages"), "sv_se,en_us")
        self.paths = [ref.attrib["href"] for ref in test.iter(QTI + "assessmentItemRef")]
        return [ET.fromstring(self.members[path]) for path in self.paths]

    def round_trip(self):
        import_exam(self.original, self.editable)
        rebuilt = self.directory / "rebuilt.zip"
        export_exam(self.editable, rebuilt)
        errors, _ = compare_files(self.original, rebuilt)
        self.assertEqual(errors, [])
        return self.editable.read_text(encoding="utf-8")

    def test_native_choice_layout_and_marks(self):
        item, = self.export(HEADER + CHOICE)
        body = item.find(QTI + "itemBody")
        self.assertEqual(body.get(INSPERA + "defaultLanguage"), "sv_se")
        self.assertEqual(body.get(INSPERA + "supportedLanguages"), "sv_se,en_us")
        self.assertEqual((body[1].get("lang"), body[1].get("style"), body[1].text),
                         ("en_us", "display: none;", "What colour is snow?"))
        self.assertIsNone(body[2].get("lang"))
        self.assertEqual(body[2].text, "Vilken färg har snö?")
        control, = body.findall(QTI + "choiceInteraction")
        self.assertEqual((control.get("shuffle"), control.get("orientation")), ("true", "vertical"))
        label = INSPERA + "label-lang-en_us"
        self.assertEqual([(n.text, n.get(label)) for n in control],
                         [("Välj ett alternativ:", "Select one:"), ("Vit", "White"), ("Grön", "Green")])
        self.assertEqual(control[1][0].get(label), "")
        self.assertEqual([p.text for p in body[-2:]], ["\u00a0", None])
        for answer, points, feedback in ((None, 0, "unanswered"), ("choice_1", 2, "correct"),
                                         ("choice_2", 0, "wrong")):
            self.assertEqual(score_response(item, answer), (points, "feedback_" + feedback))
        text = self.round_trip()
        self.assertIn('shuffle="true"', text)
        self.assertIn('lang="en-US" instruction="Select one:"', text)
        self.assertIn("- [x] White", text)
        self.assertIn("- [x] Vit", text)

    def test_mixed_languages_and_text_keys(self):
        (self.directory / "map.png").write_bytes(PNG)
        numeric, essay, words = self.export(HEADER.replace("---\n#", "total-points: 12\n---\n#") + """
## Distance {#d .numeric lang="en-US" scoring="per-field" points="1" answer-min="6" answer-max="9"}

The distance is {{answer}} km.

## Explain {#e .essay lang="sv-SE" points="10" prompt="Skriv här."}

Förklara ditt svar.

![Karta](map.png){.main}

## Words {#w .text-entry lang="en-US,sv-SE" points="1" answers="two words|två ord" ignore-spaces="true"}

::: {lang="sv-SE"}
Skriv {{answer}} här.
:::

::: {lang="en-US"}
Type {{answer}} here.
:::
""")
        for item, expected in zip((numeric, essay, words), ("en_us", "sv_se", "en_us,sv_se")):
            body = item.find(QTI + "itemBody")
            self.assertEqual(body.get(INSPERA + "supportedLanguages"), expected)
            self.assertEqual(body.get(INSPERA + "defaultLanguage"), expected.split(",")[0])
        self.assertEqual(essay.findtext(".//" + QTI + "prompt"), "Skriv här.")
        self.assertEqual(essay.find(QTI + "itemBody")[0][0].get("alt"), "Karta")
        for value, score in ((None, 0), (5, 0), (6, 1), (9, 1), (10, 0)):
            self.assertEqual(score_response(numeric, value)[0], score)
        fields = list(words.iter(QTI + "textEntryInteraction"))
        self.assertEqual([f.get("responseIdentifier") for f in fields], ["RESPONSE-1"] * 2)
        self.assertEqual(len(words.findall(QTI + "responseDeclaration")), 1)
        for value, score in (("TWOwords", 1), ("två ord", 1), ("other", 0), (None, 0)):
            self.assertEqual(score_response(words, value)[0], score)
        text = self.round_trip()
        self.assertIn('lang="en-US,sv-SE"', text)
        self.assertIn('answers="two words|två ord"', text)
        self.assertIn("total-points: 12", text)
        self.assertEqual(len(json.loads(run_cli("questions", self.editable).stdout)), 3)
        self.assertEqual(json.loads(run_cli("check", self.editable).stdout)["status"], "match")

    def test_three_languages_all_types_and_assets(self):
        sections = []
        for i, (kind, content) in enumerate((
            ("document", "**Map**"),
            ("acknowledgement", "[Read the rules.]{.confirm}"),
            ('numeric points="2" answer="3"', "![Map](map.png)\n\n$x$ = {{answer}}"),
            ('text-entry points="1" answer="a"', "Text {{answer}}."),
            ('multiple-choice points="1"', "- [ ] B\n- [x] A"),
            ('multiple-response scoring="per-true" wrong="-1" max-selections="2" points="4"',
             "- [x] A\n- [ ] B\n- [x] C\n\nHint."),
            ('true-false points="1" answer="true"', "Earth is round."),
            ('code points="1"', "Write code."),
            ('short-text points="1"', "Explain.\n\n{{answer}}\n\nHint."),
            ('essay points="1"', "Discuss."),
        )):
            sections.append(f"## Question {i} {{#q{i} .{kind}}}")
            if kind == "document":
                sections.append("![Map](map.png){.main width=600px}")
            for lang in ("sv-SE", "en-US", "de-DE"):
                sections.append(f'::: {{lang="{lang}"}}\n{lang}\n\n{content}\n:::')
        source = HEADER.replace("en-US]", "en-US, de-DE]") + "\n\n".join(sections)
        self.source.write_text(source, encoding="utf-8")
        self.assertEqual(len(json.loads(run_cli("questions", self.source).stdout)), 10)
        (self.directory / "map.png").write_bytes(PNG)
        export_exam(self.source, self.original)
        repeat = self.directory / "repeat.zip"
        export_exam(self.source, repeat)
        self.assertEqual(self.original.read_bytes(), repeat.read_bytes())
        with ZipFile(self.original) as archive:
            self.assertEqual(sum(name.endswith(".png") for name in archive.namelist()), 1)
            test = ET.fromstring(archive.read("assessment.xml"))
            self.assertEqual(test.get(f"{{{TEST_EXT}}}supportedLanguages"), "sv_se,en_us,de_de")
        text = self.round_trip()
        self.assertEqual(text.count(".main"), 1)
        self.assertLess(text.index("{.main width=600px}"), text.index("::: {lang="))
        self.assertEqual(text.count('::: {lang="de-DE"'), 10)
        self.assertIn("total-points: 12", text)

    def test_shared_main_and_localized_inline_pictures(self):
        (self.directory / "map.png").write_bytes(PNG)
        (self.directory / "sv.png").write_bytes(PNG + b"sv")
        (self.directory / "en.png").write_bytes(PNG + b"en")
        source = CHOICE.replace(":::", "![Map](map.png){.main}\n\n:::", 1)
        source = source.replace("What colour", "![Snow](en.png)\n\nWhat colour")
        source = source.replace("Vilken färg", "![Snö](sv.png)\n\nVilken färg")
        item, = self.export(HEADER + source)
        body = item.find(QTI + "itemBody")
        main, = body.findall(QTI + "div[@class='question-main-illustration']")
        self.assertIsNone(main.get("lang"))
        self.assertEqual(self.members[main[0].get("src")], PNG)
        pictures = [(p.get("lang"), img.get("alt"), self.members[img.get("src")])
                    for p in body.findall(QTI + "p") for img in p.findall(QTI + "img")]
        self.assertEqual(pictures, [("en_us", "Snow", PNG + b"en"), (None, "Snö", PNG + b"sv")])
        self.assertEqual(self.round_trip().count(".main"), 1)

    def test_reject_main_pictures_inside_language_blocks(self):
        picture = "![Snow](snow.png){.main}"
        english = CHOICE.replace("What colour", picture + "\n\nWhat colour")
        for source in (english, english.replace("Vilken färg", picture + "\n\nVilken färg"),
                       CHOICE.replace("What colour", "- " + picture + "\n\nWhat colour"),
                       CHOICE.replace("White", "White " + picture)):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, r"colour: en-US: .*\.main"):
                self.source.write_text(HEADER + source, encoding="utf-8")
                read_exam(self.source)

    def test_reject_duplicate_or_misplaced_shared_main_picture(self):
        picture = "![Snow](snow.png){.main}\n\n"
        for source in (CHOICE.replace(":::", picture * 2 + ":::", 1), CHOICE + "\n" + picture):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, r"colour: .*\.main.*before"):
                self.source.write_text(HEADER + source, encoding="utf-8")
                read_exam(self.source)

    def test_reject_incomplete_or_conflicting_translations(self):
        for source, problem in (
            (HEADER.replace("en-US", "SV_se") + CHOICE, "Duplicate language"),
            (HEADER.replace("[sv-SE, en-US]", "[]") + CHOICE, "at least one"),
            (HEADER + CHOICE.split('::: {lang="sv-SE"')[0], "missing translation"),
            (HEADER + CHOICE.replace('lang="sv-SE"', 'lang="en-US"'), "duplicate translation"),
            (HEADER + CHOICE.replace('lang="sv-SE"', 'lang="fr-FR"'), "undeclared language"),
            (HEADER + CHOICE + "\nOutside the blocks.\n", "inside"),
            (HEADER + CHOICE.replace("] White", "] White\n- [ ] Blue"), "same number"),
            (HEADER + CHOICE.replace("[x] White", "[ ] White").replace("[ ] Green", "[x] Green"),
             "checked positions"),
            (HEADER + CHOICE.replace("shuffle=", 'lang="fr-FR" shuffle='), "undeclared language"),
            (HEADER + CHOICE.replace('"true"', '"sometimes"'), "shuffle"),
        ):
            with self.subTest(problem=problem), self.assertRaisesRegex(ValueError, problem):
                self.source.write_text(source, encoding="utf-8")
                read_exam(self.source)

    def test_localized_controls_keep_stable_answer_ids(self):
        statement, confirm, essay = self.export(HEADER + """
## Statement {#s .true-false points="1" answer="false"}

::: {lang="sv-SE" true="Sant" false="Falskt"}
Två är udda.
:::

::: {lang="en-US"}
Two is odd.
:::

## Confirm {#c .acknowledgement}

::: {lang="sv-SE" yes="Ja" no="Nej"}
[Jag har läst reglerna.]{.confirm}
:::

::: {lang="en-US"}
[I have read the rules.]{.confirm}
:::

## Explain {#e .essay points="3"}

::: {lang="sv-SE" prompt="Skriv här."}
Förklara.
:::

::: {lang="en-US" prompt="Write here."}
Explain.
:::
""")
        label = INSPERA + "label-lang-en_us"
        choices = list(statement.iter(QTI + "simpleChoice"))
        self.assertEqual([(n.text, n.get(label)) for n in choices], [("Sant", "True"), ("Falskt", "False")])
        self.assertEqual(score_response(statement, choices[1].get("identifier"))[0], 1)
        self.assertEqual(confirm.find(".//" + QTI + "prompt").get(label), "I have read the rules.")
        self.assertEqual(essay.find(".//" + QTI + "prompt").get(label), "Write here.")
        text = self.round_trip()
        for setting in ('answer="false"', 'true="Sant" false="Falskt"', 'yes="Ja" no="Nej"', 'instruction="Write here."'):
            self.assertIn(setting, text)

    def test_missing_field_identifies_question_and_language_before_writing(self):
        self.source.write_text(HEADER + """
## Count {#count .numeric points="2" answer="1"}

::: {lang="sv-SE"}
Antal: {{answer}}
:::

::: {lang="en-US"}
Count:
:::
""", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "count: en_us: numeric"):
            export_exam(self.source, self.original)
        self.assertFalse(self.original.exists())

    def test_translation_changes_and_missing_labels_are_detected(self):
        item, = self.export(HEADER + CHOICE)
        option = item.find(".//" + QTI + "simpleChoice")
        label = INSPERA + "label-lang-en_us"
        for value in ("Blue", None):
            if value is not None:
                option.set(label, value)
            else:
                del option.attrib[label]
            self.members[self.paths[0]] = ET.tostring(item)
            changed = self.directory / "changed.zip"
            with ZipFile(changed, "w") as archive:
                for path, data in self.members.items():
                    archive.writestr(path, data)
            self.assertTrue(compare_files(self.original, changed)[0])
        with self.assertRaisesRegex(ValueError, "missing en_us"):
            import_exam(changed, self.editable)
        self.assertFalse(self.editable.exists())
