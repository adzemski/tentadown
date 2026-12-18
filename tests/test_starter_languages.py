"""Use the language-specific starter questions as real exam content."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from tentadown.markdown import read_exam
from tentadown.points import check_total, question_points
from tests.support import run_cli


class StarterLanguagesTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def cli(self, *args):
        result = run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)

    def checked_items(self, exam, languages, total):
        meta, sections = read_exam(exam)
        self.assertEqual(meta["lang"], languages[0] if len(languages) == 1 else languages)
        report = check_total(question_points(sections), meta)
        self.assertEqual(report["computed_total"], total)
        self.assertEqual(report["status"], "match")
        self.cli("export", exam)
        return sections[0].items

    def check_examples(self, exam, languages, initial_points):
        # Copy the whole group just as an author would. The examples must fit
        # the exam's language order and have IDs distinct from imported items.
        source = exam.read_text(encoding="utf-8")
        notes = source.split("```author-only\n", 1)[1].split("\n```", 1)[0]
        start = re.search(r"^## ", notes, re.MULTILINE)
        self.assertIsNotNone(start)
        total = initial_points + 9
        active = exam.with_name("active.md")
        updated = source.replace(f"total-points: {initial_points}", f"total-points: {total}", 1)
        active.write_text(updated + "\n\n" + notes[start.start():] + "\n", encoding="utf-8")
        items = self.checked_items(active, languages, total)
        self.assertEqual(len({item.id for item in items}), 6)
        self.assertCountEqual([item.kind for item in items[1:]], [
            "numeric", "text-entry", "multiple-choice", "multiple-response", "short-text",
        ])
        for item in items[1:]:
            self.assertEqual(list(item.translations), languages)

    def test_init_language_options_and_copyable_examples(self):
        for name, options, languages in (
            ("single", ["--lang", "sv-SE"], ["sv-SE"]),
            ("pair", ["--lang", "sv-SE", "en-US"], ["sv-SE", "en-US"]),
            ("three", ["--lang", "de-DE,en-US,sv-SE"], ["de-DE", "en-US", "sv-SE"]),
        ):
            with self.subTest(name=name):
                folder = self.root / name
                with patch.dict("os.environ", PATH=""):  # init must work without Pandoc.
                    self.cli("init", folder, *options, "--with-examples")
                exam = folder / "exam.md"
                instructions, = self.checked_items(exam, languages, 0)
                self.assertEqual(list(instructions.translations), languages)
                self.check_examples(exam, languages, 0)

    def test_repeated_lang_without_examples(self):
        self.cli("init", self.root, "--lang", "en-US", "--lang", "sv-SE")
        exam = self.root / "exam.md"
        self.assertNotIn("author-only", exam.read_text(encoding="utf-8"))
        instructions, = self.checked_items(exam, ["en-US", "sv-SE"], 0)
        self.assertEqual(list(instructions.translations), ["en-US", "sv-SE"])

    def test_swedish_and_english_wording_and_language_order(self):
        self.cli("init", self.root, "--languages", "SV_se", "en-GB", "--with-examples")
        source = (self.root / "exam.md").read_text(encoding="utf-8")
        intro, examples = source.split("```author-only")
        self.assertIn("title: Tentamen", intro)
        self.assertIn('::: {lang="sv-SE"}\nLäs varje uppgift noggrant.', intro)
        self.assertIn('::: {lang="en-GB"}\nRead each question carefully.', intro)
        self.assertIn('lang="sv-SE" instruction="Välj ett alternativ."', examples)
        self.assertIn('lang="en-GB" instruction="Select one alternative."', examples)
        self.assertEqual(re.findall(r'::: \{lang="([^"]+)"', examples), ["sv-SE", "en-GB"] * 5)

    def test_bare_language_code_is_a_string_and_fallback_is_reported(self):
        result = run_cli("init", self.root, "--lang", "no", "--with-examples")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("English sample wording for no", result.stderr)
        exam = self.root / "exam.md"
        self.assertNotIn("::: {lang=", exam.read_text(encoding="utf-8"))
        self.checked_items(exam, ["no"], 0)

    def test_import_examples_follow_assessment_languages(self):
        for languages in (["sv-SE", "en-US"], ["de-DE", "sv-SE", "en-US"]):
            with self.subTest(languages=languages):
                source = self.root / f"exam-{len(languages)}.md"
                source.write_text(f"""---
title: Quiz
lang: {json.dumps(languages)}
total-points: 2
---
# Start

## Count {{#count .numeric points="2" lang="en-US" answer="4"}}

2 + 2 = {{{{answer}}}}
""", encoding="utf-8")
                self.cli("export", source)
                archive = source.with_suffix(".qti.zip")
                exam = self.root / source.stem / "imported.md"
                self.cli("import", archive, "-o", exam, "--with-examples")
                original, = self.checked_items(exam, languages, 2)
                self.assertEqual(list(original.translations), ["en-US"])
                self.cli("compare", archive, exam.with_suffix(".qti.zip"))
                self.check_examples(exam, languages, 2)

    def test_invalid_languages_do_not_create_project(self):
        folder = self.root / "missing"
        for codes in (["sv-SE", "SV_se"], ["en-US,,sv-SE"], ["en-US", "bad!"]):
            with self.subTest(codes=codes):
                result = run_cli("init", folder, "--lang", *codes, "--with-examples")
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(folder.exists())
