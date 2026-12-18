"""Import QTI packages that differ from the exporter's exact ZIP layout."""
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tentadown.exporter import export_exam
from tests.support import INSPERA, PNG, QTI, run_cli, score_response


class ImportPackageTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.output = self.directory / "exam.md"
        self.archive = self.directory / "exam.zip"
        source = self.directory / "original.md"
        source.write_text(r"""---
title: "Statistics: α & β"
---
# Part 1

## Name &#91;A&#93; {#name .text-entry points="1.5" answers="a b|x\"y|A&B"}

![Chart](plot.png)

Which name? {{answer}}
""", encoding="utf-8")
        (self.directory / "plot.png").write_bytes(PNG)
        export_exam(source, self.archive)
        with ZipFile(self.archive) as archive:
            self.members = {name: archive.read(name) for name in archive.namelist()}
        self.path, = [name for name in self.members if name.startswith("item_")]
        self.item = ET.fromstring(self.members[self.path])
        self.img = self.item.find(".//" + QTI + "img")

    def rewrite(self):
        self.members[self.path] = ET.tostring(self.item)
        with ZipFile(self.archive, "w") as archive:
            for name, data in self.members.items():
                archive.writestr(name, data)

    def rejected(self):
        result = run_cli("import", self.archive)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.directory / "exam-assets").exists())
        return result.stderr

    def test_relative_image_and_native_space_matching(self):
        for match in self.item.iter(QTI + "stringMatch"):
            match.set(INSPERA + "ignoredCharacters", " ")
        new_path = "items/question.xml"
        for path in ("imsmanifest.xml", "assessment.xml"):
            self.members[path] = self.members[path].replace(self.path.encode(), new_path.encode())
        self.members.pop(self.path)
        self.path = new_path
        self.img.set("src", "../" + self.img.get("src"))
        self.rewrite()
        result = run_cli("import", self.archive)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.output.read_text(encoding="utf-8")
        self.assertIn('ignore-spaces="true"', text)
        self.assertIn("{{answer}}", text)
        rebuilt = self.directory / "rebuilt.zip"
        export_exam(self.output, rebuilt)
        with ZipFile(rebuilt) as archive:
            path, = [name for name in archive.namelist() if name.startswith("item_")]
            item = ET.fromstring(archive.read(path))
        for answer in ("AB", 'x"y', "A&B"):
            self.assertEqual(score_response(item, answer)[0], 1.5)

    def test_unsupported_grading_fails_before_writing(self):
        # A substring match must never become an exact answer silently.
        for match in self.item.iter(QTI + "stringMatch"):
            match.set("substring", "true")
        self.rewrite()
        self.assertIn("response processing", self.rejected())

    def test_invalid_packages(self):
        self.archive.write_bytes(b"not a zip")
        self.assertIn("zip", self.rejected().lower())
        self.img.set("src", "../outside.png")
        self.rewrite()
        self.assertIn("escapes package", self.rejected())
        del self.members["imsmanifest.xml"]
        self.rewrite()
        self.assertIn("imsmanifest.xml", self.rejected())

    def test_no_overwrites(self):
        self.output.write_text("notes", encoding="utf-8")
        self.assertEqual(run_cli("import", self.archive).returncode, 1)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "notes")
        self.output.unlink()
        folder = self.directory / "exam-assets"
        folder.mkdir()
        (folder / "asset-1.png").write_bytes(b"existing")
        self.assertEqual(run_cli("import", self.archive).returncode, 1)
        self.assertFalse(self.output.exists())
        self.assertEqual((folder / "asset-1.png").read_bytes(), b"existing")

    def test_confirmed_reimport_keeps_previous_attachments(self):
        self.assertEqual(run_cli("import", self.archive).returncode, 0)
        prior = self.directory / "exam-assets" / "asset-1.png"
        prior.write_bytes(b"local edit")
        result = run_cli("import", self.archive, answers="yes\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(prior.read_bytes(), b"local edit")
        self.assertIn("exam-assets-2/asset-1.png", self.output.read_text(encoding="utf-8"))
        self.assertEqual((self.directory / "exam-assets-2" / "asset-1.png").read_bytes(), PNG)
