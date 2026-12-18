"""Verify student instructions at the QTI control and in editable imports."""
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tentadown.exporter import export_exam
from tentadown.importer import import_exam
from tests.support import INSPERA, QTI, score_response


ITEMS = (
    ("document", "Read the rules."),
    ("acknowledgement", "[I agree.]{.confirm}"),
    ('numeric points="1" answer="4"', "Distance: {{answer}} km."),
    ('text-entry points="1" answer="word"', "Type {{answer}} here."),
    ('multiple-choice points="2"', "- [ ] A\n- [x] B"),
    ('multiple-response points="3"', "- [x] A\n- [x] B\n- [ ] C"),
    ('true-false points="1" answer="false"', "Two is odd."),
    ('short-text points="1"', "Explain.\n\n{{answer}}\n\nHint."),
    ('essay points="1"', "Discuss."),
    ('code points="1"', "Write a function."),
)


class InstructionTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.archive = self.source.with_suffix(".zip")

    def export(self, content, languages="sv-SE"):
        self.source.write_text(f"---\ntitle: Quiz\nlang: {languages}\n---\n\n# Start\n\n{content}\n",
                               encoding="utf-8")
        export_exam(self.source, self.archive)
        with ZipFile(self.archive) as archive:
            test = ET.fromstring(archive.read("assessment.xml"))
            return [ET.fromstring(archive.read(ref.attrib["href"])) for ref in test.iter(QTI + "assessmentItemRef")]

    def imported(self):
        # import_exam verifies the re-export against the original before writing.
        output = self.source.with_name("imported.md")
        import_exam(self.archive, output)
        text = output.read_text(encoding="utf-8")
        self.assertNotIn(' prompt="', text)
        return text

    def check_all_types(self, translated):
        questions = []
        labels = {"acknowledgement": ' yes="Ja" no="Nej"', "true-false": ' true="Sant" false="Falskt"'}
        for i, (settings, body) in enumerate(ITEMS):
            questions.append(f'## Test {{#q{i} .{settings} instruction="Läs noga."}}')
            if translated:
                options = labels.get(settings.split()[0], "")
                body = (f'::: {{lang="sv-SE"{options}}}\n{body}\n:::\n\n'
                        f'::: {{lang="en-US" instruction="Read carefully."}}\n{body}\n:::')
            questions.append(body)
        items = self.export("\n\n".join(questions), "[sv-SE, en-US]" if translated else "sv-SE")
        self.assertEqual(len(items), len(ITEMS))
        correct = {"numeric": (4, 1), "text-entry": ("word", 1), "multiple-choice": ("choice_2", 2),
                   "multiple-response": (["choice_1", "choice_2"], 3), "true-false": ("False", 1)}
        for (settings, _), item in zip(ITEMS, items):
            kind = settings.split()[0]
            with self.subTest(kind=kind):
                body = item.find(QTI + "itemBody")
                if kind in ("document", "acknowledgement", "numeric", "text-entry"):
                    if kind == "document":
                        body = body.find(QTI + "div")
                    self.assertEqual(body[1].get("class"), "tentadown-instruction")
                    notes = body.findall(QTI + "p[@class='tentadown-instruction']")
                    expected = [(None, "Läs noga.")]
                    if translated:
                        expected.insert(0, ("en_us", "Read carefully."))
                    self.assertEqual([(n.get("lang"), n.text) for n in notes], expected)
                    if kind == "acknowledgement":
                        self.assertEqual(body.findtext(".//" + QTI + "prompt"), "I agree.")
                    else:
                        self.assertIsNone(body.find(".//" + QTI + "prompt"))
                else:
                    control, = [node for node in body if node.tag.endswith("Interaction")]
                    prompt, = control.findall(QTI + "prompt")
                    self.assertIs(control[0], prompt)
                    self.assertEqual(prompt.text, "Läs noga.")
                    self.assertEqual(prompt.get(INSPERA + "label-lang-en_us"),
                                     "Read carefully." if translated else None)
                if kind in correct:
                    answer, score = correct[kind]
                    self.assertEqual(score_response(item, answer)[0], score)
                    self.assertEqual(score_response(item, None)[0], 0)
        text = self.imported()
        self.assertEqual(text.count('instruction="Läs noga."'), len(ITEMS))
        self.assertEqual(text.count('instruction="Read carefully."'), len(ITEMS) if translated else 0)
        self.assertIn("[I agree.]{.confirm}", text)

    def test_single_language(self):
        self.check_all_types(False)

    def test_shared_heading_and_translation_override(self):
        self.check_all_types(True)

    def test_choice_prompt_alias_round_trips_special_characters(self):
        item, = self.export(r'''## Select {#select .multiple-choice points="1" prompt="Choose \"A\" & explain."}

- [x] A
- [ ] B''')
        self.assertEqual(item.findtext(".//" + QTI + "prompt"), 'Choose "A" & explain.')
        self.assertIn('instruction="Choose ', self.imported())

    def test_prompt_alias_and_instruction_in_only_one_language(self):
        item, = self.export('''## Explain {#short .short-text points="1"}

::: {lang="sv-SE"}
Förklara.
:::

::: {lang="en-US" prompt="Give reasons."}
Explain.
:::''', "[sv-SE, en-US]")
        prompt = item.find(".//" + QTI + "prompt")
        self.assertIsNone(prompt.text)
        self.assertEqual(prompt.get(INSPERA + "label-lang-en_us"), "Give reasons.")
        text = self.imported()
        self.assertIn('instruction="Give reasons."', text)
        self.assertEqual(text.count("instruction="), 1)

    def test_reject_conflicting_or_empty_settings(self):
        for settings in ('instruction="A" prompt="B"', 'instruction=""', 'instruction="  "'):
            for translated in (False, True):
                with self.subTest(settings=settings, translated=translated):
                    if translated:
                        question = ('## Note {#note .document}\n\n::: {lang="sv-SE"}\nText.\n:::\n\n'
                                    f'::: {{lang="en-US" {settings}}}\nText.\n:::')
                    else:
                        question = f'## Note {{#note .document {settings}}}\n\nText.'
                    with self.assertRaisesRegex(ValueError, "note"):
                        self.export(question, "[sv-SE, en-US]" if translated else "sv-SE")
                    self.assertFalse(self.archive.exists())
