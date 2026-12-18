"""Choose an existing folder using the desktop's folder dialog."""
import os
from pathlib import Path
import shlex
import sys
from typing import Optional


TITLE = "Choose a folder for Tentadown"


def choose_folder(*, title=TITLE, fallback="Open a terminal in the folder instead.") -> Optional[Path]:
    """Return the chosen absolute directory, or None if the user cancelled."""
    # Only load Python's optional Tk support when opening a dialog.
    try:
        from tkinter import filedialog, TclError
    except ImportError as exc:
        raise ValueError(f"Tkinter is unavailable. {fallback}") from exc

    try:
        selected = filedialog.askdirectory(title=title, mustexist=True)
    except TclError as exc:
        raise ValueError(f"Could not open the folder dialog. {fallback}") from exc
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
