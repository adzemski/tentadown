"""Install the bundled authoring skill for a local agent."""
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory


AGENT_DIRS = {"codex": ".agents", "copilot": ".copilot"}


def install_skill(args):
    source = files(__package__) / "skills" / "tentadown" / "SKILL.md"
    content = source.read_bytes()
    folder = Path.home() / AGENT_DIRS[args.agent] / "skills" / "tentadown"
    target = folder / "SKILL.md"
    if folder.is_symlink() or target.is_symlink():
        raise ValueError(f"Refusing to install through a symbolic link at {folder} or {target}")
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if not target.is_file():
            raise ValueError(f"{target} is not a regular file")
        if target.read_bytes() == content:
            print(f"Already installed at {target}")
            return 0
        if not args.force:
            raise ValueError(f"{target} differs from the bundled skill. Back up your edits "
                             "and use --force to replace it.")
        # Replace just this file, leaving other files and hard links intact.
        with TemporaryDirectory(dir=folder) as temp:
            replacement = Path(temp) / target.name
            replacement.write_bytes(content)
            replacement.replace(target)
    else:
        with target.open("xb") as file:
            file.write(content)
    print(f"Installed {args.agent} skill at {target}")
    return 0


def add_skill_command(commands):
    command = commands.add_parser("install-skill", help="Install an exam-writing skill for your user account")
    command.add_argument("--agent", choices=AGENT_DIRS, default="codex",
                         help="agent to install for (default: codex)")
    command.add_argument("--force", action="store_true", help="replace a differing SKILL.md")
    command.set_defaults(handler=install_skill)
