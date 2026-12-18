"""Create and check Markdown exams and import, export or compare Inspera QTI 2.2 ZIP files."""
import argparse
from decimal import InvalidOperation
import json
from pathlib import Path
import platform
import sys
from zipfile import BadZipFile

from .compare import compare_files
from .exporter import export_exam
from .folder_picker import choose_folder, folder_command
from .guide import add_guide_command
from .importer import import_exam, is_question_set, markdown_path
from .initialize import add_examples_option, add_init_command
from .markdown import has_format_marker, read_exam, run_pandoc
from .points import check_total, question_points
from .skill import add_skill_command


EXAMPLE = """---
format: tentadown
title: Practice exam
total-points: 3
---

# Part 1

## Mean {#mean .numeric points="2" answer="5"}

The mean of 2, 4 and 9 is {{answer}}.

## Median {#median .multiple-choice points="1"}

What is the median of 2, 4 and 9?

- [ ] 2
- [x] 4
- [ ] 5
"""


def write_example(args):
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("x", encoding="utf-8", newline="\n") as file:
            file.write(EXAMPLE)
    except FileExistsError as exc:
        raise ValueError(f"{output} already exists. Choose a new path with -o") from exc
    print(f"Created {output}")
    return 0


def select_folder(_args):
    folder = choose_folder()
    if folder is None:
        raise ValueError("Cancelled")
    terminal = "PowerShell" if sys.platform == "win32" else "this terminal"
    print(f"Copy the next line, paste it into {terminal} and press Enter.", file=sys.stderr)
    print(folder_command(folder))
    return 0


def check_installation(_args):
    print(f"Python {platform.python_version()} ({sys.executable})")
    version = run_pandoc("--version").partition("\n")[0]
    print(version)
    if not version.partition(" ")[2].startswith("3."):
        raise ValueError("Install Pandoc 3 from https://pandoc.org/installing.html")
    print("Tentadown is ready.")
    return 0


def report_points(args):
    meta, sections = read_exam(args.markdown)
    result = question_points(sections)
    code = 0
    if args.command == "check":
        result = check_total(result, meta)
        if result["status"] != "match":
            code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, default=lambda value: format(value, "f")))
    return code


def confirm(question):
    print(f"{question} [y/N] ", end="", file=sys.stderr, flush=True)
    try:
        answer = input()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip().lower() not in ("y", "yes"):
        raise ValueError("Cancelled")


def choose_source(command):
    if command == "export":
        suffix, matches, description = ".md", has_format_marker, "Markdown exam with 'format: tentadown'"
    else:
        suffix, matches, description = ".zip", is_question_set, "QTI 2.2 question set ZIP"
    candidates = sorted(path for path in Path(".").iterdir()
                        if path.suffix.lower() == suffix and path.is_file() and matches(path))
    if not candidates:
        raise ValueError(f"No {description} found in this folder. Specify the input file by name.")
    if len(candidates) > 1:
        names = ", ".join(path.name for path in candidates)
        raise ValueError(f"Multiple matches: {names}. Specify the input file by name.")
    source, = candidates
    confirm(f"{command.capitalize()} '{source}'?")
    return source


def convert(args):
    source = args.source or choose_source(args.command)
    exporting = args.command == "export"
    output = args.output or (source.with_suffix(".qti.zip") if exporting else markdown_path(source))
    overwrite = output.exists()
    if output.is_symlink() or (overwrite and not output.is_file()):
        raise ValueError(f"Cannot replace {output}. Choose a new file with -o")
    if overwrite:
        if source.samefile(output):
            raise ValueError("Use different paths for the input and output files")
        warning = "" if exporting else " Any edits and author-only notes will be lost."
        confirm(f"'{output}' already exists.{warning} Overwrite it?")
    if exporting:
        print(export_exam(source, output, overwrite=overwrite))
    else:
        print(import_exam(source, output, overwrite=overwrite, with_examples=args.with_examples))
    return 0


def compare_zips(args):
    errors, summary = compare_files(args.reference, args.generated, args.expected_title)
    if errors:
        print(*errors, sep="\n", file=sys.stderr)
        return 1
    print(summary)
    return 0


def add_points_commands(commands):
    for name, description in (
        ("questions", "List questions and maximum points as JSON"),
        ("check", "Compare the sum of question points with total-points"),
    ):
        command = commands.add_parser(name, help=description, description=description)
        command.add_argument("markdown", type=Path, help="Markdown exam file")
        command.set_defaults(handler=report_points)


def run(parser, argv=None):
    # On Windows, redirected streams otherwise use the system code page.
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty() and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, ValueError, BadZipFile, InvalidOperation, KeyError) as exc:
        print(f"tentadown {args.command}: {exc}", file=sys.stderr)
        return 2 if args.command in ("questions", "check") else 1


def points_main():
    """Keep the original exam_points.py launcher limited to the two reporting commands."""
    parser = argparse.ArgumentParser(description="Report and check maximum points.")
    add_points_commands(parser.add_subparsers(dest="command", required=True))
    return run(parser)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tentadown", description=__doc__,
                                     epilog="Run 'tentadown guide' for the Markdown format and examples.")
    commands = parser.add_subparsers(dest="command", required=True)
    cd_help = "Choose a folder in a dialog and print the command to paste into this terminal"
    cd = commands.add_parser("cd", help=cd_help, description=cd_help)
    cd.set_defaults(handler=select_folder)

    add_init_command(commands)
    add_guide_command(commands)

    doctor = commands.add_parser("doctor", help="Check Python and Pandoc without an exam")
    doctor.set_defaults(handler=check_installation)

    add_skill_command(commands)

    example = commands.add_parser("example", help="Create a practice exam with two questions")
    example.add_argument("-o", "--output", type=Path, default=Path("example.md"),
                         help="new file to create (default: example.md in the current folder)")
    example.set_defaults(handler=write_example)

    add_points_commands(commands)

    overwrite_help = "Tentadown asks before replacing an existing output file."
    export = commands.add_parser("export", help="Convert a Markdown exam to an Inspera QTI 2.2 ZIP",
                                 epilog=overwrite_help)
    export.add_argument("source", nargs="?", type=Path, metavar="markdown",
                        help="omit to confirm the only .md with 'format: tentadown' in this folder")
    export.add_argument("-o", "--output", type=Path,
                        help="output ZIP (default: .qti.zip beside the Markdown file)")
    export.set_defaults(handler=convert)

    load = commands.add_parser("import", help="Convert an Inspera QTI 2.2 question set to Markdown",
                               epilog=overwrite_help)
    load.add_argument("source", nargs="?", type=Path,
                      help="omit to confirm the only QTI 2.2 question set ZIP in this folder")
    load.add_argument("-o", "--output", type=Path,
                      help="Markdown file (default: replace .qti.zip or .zip with .md)")
    add_examples_option(load)
    load.set_defaults(handler=convert)

    compare = commands.add_parser("compare", help="Compare an original QTI ZIP with a new export")
    compare.add_argument("reference", type=Path, help="original Inspera QTI ZIP")
    compare.add_argument("generated", type=Path, help="new QTI ZIP")
    compare.add_argument("--expected-title", help="expected title if you renamed the exam")
    compare.set_defaults(handler=compare_zips)

    return run(parser, argv)
