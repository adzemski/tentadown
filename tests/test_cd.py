"""Verify that the command printed by tentadown cd can be pasted as one line."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tentadown.cli import main
from tests.support import run_cli


class CdTest(unittest.TestCase):
    def select(self, folder):
        stdout, stderr = StringIO(), StringIO()
        start = Path.cwd()
        with patch("tentadown.cli.choose_folder", return_value=folder), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(["cd"])
        self.assertEqual(Path.cwd(), start)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_help_and_cancel(self):
        self.assertIn("tentadown cd", run_cli("cd", "--help").stdout)
        status, output, message = self.select(None)
        self.assertEqual(status, 1)
        self.assertEqual(output, "")
        self.assertIn("Cancelled", message)

    @unittest.skipIf(os.name == "nt", "requires a POSIX shell")
    def test_paste_in_shell(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "Åsa's course [1] $(echo unwanted); $HOME "
            folder.mkdir()
            status, command, message = self.select(folder)
            self.assertEqual(status, 0)
            self.assertIn("paste", message)
            self.assertEqual(len(command.splitlines()), 1)
            for shell in ("sh", "bash", "zsh"):
                executable = shutil.which(shell)
                if executable:
                    with self.subTest(shell=shell):
                        result = subprocess.run([executable, "-c", command.rstrip("\n") + " && pwd -P"],
                                                cwd=work, capture_output=True, encoding="utf-8")
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout, str(folder.resolve()) + "\n")

    @patch.object(sys, "platform", "win32")
    def test_powershell_literal_path(self):
        folder = PureWindowsPath(r"C:\Exam [1]\O'Brien’s $notes")
        status, command, message = self.select(folder)
        self.assertEqual(status, 0)
        self.assertIn("PowerShell", message)
        self.assertEqual(command, r"Set-Location -LiteralPath 'C:\Exam [1]\O''Brien’’s $notes'" + "\n")
