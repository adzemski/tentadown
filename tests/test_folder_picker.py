"""Exercise the platform pickers without opening a desktop dialog."""
import os
from pathlib import Path
import subprocess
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

    @patch.dict(os.environ, DISPLAY=":0")
    @patch("tentadown.folder_picker.subprocess.run")
    def test_native_selection_and_cancel(self, run):
        for system, tool in (("darwin", "osascript"), ("win32", "powershell.exe"),
                             ("linux", "zenity"), ("linux", "kdialog")):
            with self.subTest(tool=tool), patch.object(sys, "platform", system), \
                    patch("shutil.which", side_effect=lambda name: name == tool):
                run.return_value = subprocess.CompletedProcess([], 0, str(self.folder) + "\n")
                self.assertEqual(choose_folder(), self.folder)
                self.assertTrue(run.call_args.args[0][0].endswith(tool))
                run.return_value = subprocess.CompletedProcess([], int(system == "linux"), "")
                self.assertIsNone(choose_folder())

    @patch.object(sys, "platform", "linux")
    @patch.dict(os.environ, WAYLAND_DISPLAY="wayland-0")
    @patch("shutil.which", return_value=None)
    def test_tk_fallback(self, which):
        tk = Mock()
        with patch.dict(sys.modules, tkinter=tk):
            tk.filedialog.askdirectory.return_value = str(self.folder)
            self.assertEqual(choose_folder(), self.folder)
            tk.filedialog.askdirectory.return_value = ""
            self.assertIsNone(choose_folder())
        with patch.dict(sys.modules, tkinter=None), self.assertRaisesRegex(ValueError, "Zenity"):
            choose_folder()

    @patch.object(sys, "platform", "linux")
    @patch.dict(os.environ, DISPLAY="", WAYLAND_DISPLAY="")
    def test_headless(self):
        with self.assertRaisesRegex(ValueError, "graphical desktop"):
            choose_folder()

    @patch.object(sys, "platform", "darwin")
    @patch("tentadown.folder_picker.subprocess.run")
    def test_dialog_failure(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, "")
        with self.assertRaisesRegex(ValueError, "dialog"):
            choose_folder()
        run.side_effect = FileNotFoundError("missing")
        with self.assertRaisesRegex(ValueError, "dialog"):
            choose_folder()

    @patch.object(sys, "platform", "darwin")
    @patch("tentadown.folder_picker.subprocess.run")
    def test_invalid_selection(self, run):
        exam = self.folder / "exam.md"
        exam.touch()
        for path in (exam, self.folder / "missing", "."):
            with self.subTest(path=path), self.assertRaises(ValueError):
                run.return_value = subprocess.CompletedProcess([], 0, str(path) + "\n")
                choose_folder()
        for char in ("\n", "\t", "\x1b", "\u2028"):
            with self.subTest(char=char), self.assertRaisesRegex(ValueError, "control characters"):
                run.return_value = subprocess.CompletedProcess([], 0, str(self.folder) + char + "\n")
                choose_folder()
