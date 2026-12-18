"""Choose an existing folder using the desktop's folder dialog."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from typing import Optional


TITLE = "Choose a folder for Tentadown"
MAC_DIALOG = f'''
ObjC.import("AppKit")
function run() {{
    $.NSApplication.sharedApplication.activateIgnoringOtherApps(true)
    const panel = $.NSOpenPanel.openPanel
    panel.title = "{TITLE}"
    panel.canChooseDirectories = true
    panel.canChooseFiles = false
    panel.allowsMultipleSelection = false
    // The Objective-C bridge can expose the constant as a string.
    if (Number(panel.runModal) !== Number($.NSModalResponseOK)) return ""
    return ObjC.unwrap(panel.URLs.objectAtIndex(0).path)
}}
'''
WINDOWS_DIALOG = f'''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = '{TITLE}'
if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {{
    [Console]::WriteLine($dialog.SelectedPath)
}}
'''


def _dialog(*command, cancel_code=None):
    try:
        result = subprocess.run(command, capture_output=True, encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Could not open the folder dialog: {exc}") from exc
    if result.returncode == cancel_code:
        return None
    if result.returncode:
        raise ValueError("Could not open the folder dialog. Open a terminal in the folder instead.")
    # Remove the line ending printed by the dialog, preserving spaces in filenames.
    return result.stdout.removesuffix("\n")


def _linux_dialog():
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise ValueError("The folder dialog needs a graphical desktop.")
    if shutil.which("zenity"):
        return _dialog("zenity", "--file-selection", "--directory", "--title", TITLE, cancel_code=1)
    if shutil.which("kdialog"):
        return _dialog("kdialog", "--title", TITLE, "--getexistingdirectory", ".", cancel_code=1)
    try:
        from tkinter import filedialog, TclError
    except ImportError as exc:
        raise ValueError("Install Zenity or KDialog, or open a terminal in the folder.") from exc
    try:
        return filedialog.askdirectory(title=TITLE, mustexist=True)
    except TclError as exc:
        raise ValueError("Could not open the folder dialog. Open a terminal in the folder instead.") from exc


def choose_folder() -> Optional[Path]:
    """Return the chosen absolute directory, or None if the user cancelled."""
    if sys.platform == "darwin":
        selected = _dialog("/usr/bin/osascript", "-l", "JavaScript", "-e", MAC_DIALOG)
    elif sys.platform == "win32":
        powershell = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
        selected = _dialog(powershell, "-NoProfile", "-STA", "-Command", WINDOWS_DIALOG)
    else:
        selected = _linux_dialog()
    if not selected:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 or c in "\u2028\u2029" for c in selected):
        raise ValueError("Choose a folder without line breaks or control characters in its name.")
    folder = Path(selected)
    if not folder.is_absolute() or not folder.is_dir() or not os.access(folder, os.X_OK):
        raise ValueError(f"Cannot access the selected folder: {folder}")
    return folder


def folder_command(folder: Path) -> str:
    """Quote an absolute path for the terminal used in the setup instructions."""
    if sys.platform == "win32":
        # PowerShell also treats curly single quotes as string delimiters.
        literal = "".join(c * 2 if c in "'‘’‚‛" else c for c in str(folder))
        return f"Set-Location -LiteralPath '{literal}'"
    return "cd " + shlex.quote(str(folder))
