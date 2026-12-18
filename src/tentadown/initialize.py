"""Create a Tentadown exam folder from bundled templates."""
from importlib.resources import files
from pathlib import Path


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

    templates = files(__package__) / "templates"
    starter = (templates / "exam.md").read_text(encoding="utf-8")
    if args.with_examples:
        starter += "\n" + (templates / "examples.md").read_text(encoding="utf-8")
    instructions = (templates / "AGENTS.md.in").read_text(encoding="utf-8")

    for path in folders:
        path.mkdir(parents=True, exist_ok=True)
    for path, content in ((exam, starter), (agents, instructions)):
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(content)
    print(f"Created {exam} and {agents}. Open {exam} to start writing.")
    return 0


def add_init_command(commands):
    description = "Create an exam folder with exam.md, AGENTS.md, figures/ and handouts/"
    command = commands.add_parser("init", help=description, description=description)
    command.add_argument("directory", nargs="?", type=Path, default=Path("."),
                         help="exam folder to create or use (default: current folder)")
    command.add_argument("--with-examples", action="store_true",
                         help="include sample questions in an author-only block")
    command.set_defaults(handler=initialize)
