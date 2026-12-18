"""Set up the editable files shared by new and imported exams."""
from contextlib import ExitStack
from importlib.resources import files
from pathlib import Path

from .output import output_file


TEMPLATES = files(__package__) / "templates"


def add_examples_option(command):
    command.add_argument("--with-examples", action="store_true",
                         help="include sample questions in an author-only block")


def exam_markdown(markdown, *, with_examples):
    if with_examples:
        markdown += "\n" + (TEMPLATES / "examples.md").read_text(encoding="utf-8")
    return markdown


def write_exam_files(output, markdown, *, overwrite=False):
    """Keep local instructions when importing into an existing project."""
    agents = output.parent / "AGENTS.md"
    if output.name.casefold() == agents.name.casefold():
        raise ValueError("AGENTS.md is reserved for instructions. Choose another name with -o")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        if not agents.exists() and not agents.is_symlink():
            with agents.open("xb") as file:
                cleanup.callback(agents.unlink)
                file.write((TEMPLATES / "AGENTS.md.in").read_bytes())
        with output_file(output, overwrite=overwrite) as file:
            file.write(markdown.encode("utf-8"))
        cleanup.pop_all()


def initialize(args):
    root = args.directory
    folders = (root / "figures", root / "handouts")
    exam, agents = root / "exam.md", root / "AGENTS.md"

    # Check every destination before creating even the first folder.
    for path in (root, *folders):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f"{path} is a file or symbolic link. Choose another exam folder")
    for path in (exam, agents):
        if path.is_symlink() or path.exists():
            raise ValueError(f"{path} already exists. Choose another exam folder")

    starter = (TEMPLATES / "exam.md").read_text(encoding="utf-8")
    starter = exam_markdown(starter, with_examples=args.with_examples)

    for path in folders:
        path.mkdir(parents=True, exist_ok=True)
    write_exam_files(exam, starter)
    print(f"Created {exam} and {agents}. Open {exam} to start writing.")
    return 0


def add_init_command(commands):
    description = "Create an exam folder with exam.md, AGENTS.md, figures/ and handouts/"
    command = commands.add_parser("init", help=description, description=description)
    command.add_argument("directory", nargs="?", type=Path, default=Path("."),
                         help="exam folder to create or use (default: current folder)")
    add_examples_option(command)
    command.set_defaults(handler=initialize)
