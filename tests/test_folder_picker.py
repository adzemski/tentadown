"""Exercise the shared folder picker without requiring a graphical desktop."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tentadown.folder_picker import choose_folder


class FolderPickerTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        name = "Lärarens $5 [test] O'Brien" + ("" if os.name == "nt" else " ")
        self.folder = Path(work.name) / name
        self.folder.mkdir()

        tk = Mock(TclError=RuntimeError)
        self.askdirectory = tk.filedialog.askdirectory
        modules = patch.dict(sys.modules, tkinter=tk)
        modules.start()
        self.addCleanup(modules.stop)

    def test_select_existing_directory(self):
        self.askdirectory.return_value = str(self.folder)
        self.assertEqual(choose_folder(), self.folder)
        self.askdirectory.assert_called_once_with(title="Choose a folder for Tentadown", mustexist=True)

    def test_cancel(self):
        for result in ("", (), None):
            with self.subTest(result=result):
                self.askdirectory.return_value = result
                self.assertIsNone(choose_folder())

    def test_missing_tkinter(self):
        with patch.dict(sys.modules, tkinter=None), self.assertRaisesRegex(ValueError, "Tkinter.*Open a terminal"):
            choose_folder()

    def test_no_display(self):
        self.askdirectory.side_effect = RuntimeError("no display")
        with self.assertRaisesRegex(ValueError, "dialog.*Open a terminal"):
            choose_folder()

    def test_invalid_selection(self):
        exam = self.folder / "exam.md"
        exam.touch()
        for path in (exam, self.folder / "missing", "."):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Cannot access"):
                self.askdirectory.return_value = str(path)
                choose_folder()
        for char in ("\n", "\t", "\x1b", "\u2028"):
            with self.subTest(char=char), self.assertRaisesRegex(ValueError, "control characters"):
                self.askdirectory.return_value = str(self.folder) + char
                choose_folder()
