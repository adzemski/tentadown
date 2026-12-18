"""Install the bundled authoring skill for a local agent."""
from importlib.resources import files
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .folder_picker import choose_folder


AGENTS = {
    "codex": ("Codex", ".agents/skills"),
    "copilot": ("GitHub Copilot", ".copilot/skills"),
    "claude": ("Claude Code", ".claude/skills"),
}


def choose_agent():
    """Return an agent name, or None to browse for a skills folder."""
    print("Where should the Tentadown skill be installed?", file=sys.stderr)
    choices = {}
    for number, (agent, (label, directory)) in enumerate(AGENTS.items(), 1):
        print(f"  {number}. {label} (~/{directory})", file=sys.stderr)
        choices[str(number)] = agent
        choices[label.lower()] = agent
    browse = str(len(AGENTS) + 1)
    print(f"  {browse}. Choose another skills folder (adds tentadown/SKILL.md)", file=sys.stderr)
    while True:
        print("Enter a number or press Enter to cancel: ", end="", file=sys.stderr, flush=True)
        try:
            answer = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if not answer:
            raise ValueError("Cancelled")
        if answer == browse:
            return None
        agent = choices.get(answer, answer)
        if agent in AGENTS:
            return agent
        print(f"Choose a number from 1 to {browse}.", file=sys.stderr)


def skills_directory(args):
    if args.skills_dir is not None:
        if not args.skills_dir.strip():
            raise ValueError("Specify a folder with --skills-dir")
        try:
            return Path(args.skills_dir).expanduser()
        except RuntimeError as exc:
            raise ValueError(f"Cannot expand the home directory in {args.skills_dir}") from exc
    agent = args.agent or choose_agent()
    if agent is not None:
        return Path.home() / AGENTS[agent][1]
    folder = choose_folder(title="Choose the folder that holds your agent's skills",
                           fallback="Use tentadown install-skill --skills-dir FOLDER instead.")
    if folder is None:
        raise ValueError("Cancelled")
    return folder


def install_skill(args):
    folder = skills_directory(args) / "tentadown"
    source = files(__package__) / "skills" / "tentadown" / "SKILL.md"
    content = source.read_bytes()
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
    print(f"Installed Tentadown skill at {target}")
    return 0


def add_skill_command(commands):
    command = commands.add_parser(
        "install-skill", help="Install the Tentadown skill for writing and reviewing exams",
        description="Choose an agent or a skills folder when prompted, or specify a destination below.",
    )
    destination = command.add_mutually_exclusive_group()
    destination.add_argument("--agent", choices=AGENTS, help="install for the named agent without prompting")
    destination.add_argument("--skills-dir", metavar="FOLDER",
                             help="install tentadown/SKILL.md inside this skills folder without prompting")
    command.add_argument("--force", action="store_true", help="replace a differing SKILL.md")
    command.set_defaults(handler=install_skill)
