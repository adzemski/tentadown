"""Set up the editable files shared by new and imported exams."""
from contextlib import ExitStack
from importlib.resources import files
import json
from pathlib import Path
from string import Template
import sys

from .output import output_file
from .qti_body import languages


TEMPLATES = files(__package__) / "templates"


def add_examples_option(command):
    command.add_argument("--with-examples", action="store_true",
                         help="include author-only sample questions matching the exam languages")


def starter_markdown(langs, *, with_examples, markdown=None):
    """Render a new exam or append samples to an import without parsing Markdown."""
    if markdown is not None and not with_examples:
        return markdown
    texts = json.loads((TEMPLATES / "starter.json").read_text(encoding="utf-8"))
    versions, missing = {}, []
    for lang in langs:
        primary = lang.partition("-")[0]
        if primary not in texts:
            missing.append(lang)
        versions[lang] = texts.get(primary, texts["en"])
    if missing:
        print(f"Using English sample wording for {', '.join(missing)}. Translate it before use.",
              file=sys.stderr)

    def content(key, suffix=""):
        if len(langs) == 1:
            return versions[langs[0]][key] + suffix
        blocks = []
        for lang, text in versions.items():
            settings = f'lang="{lang}"'
            instruction = text.get(key + "_instruction")
            if instruction:
                settings += " instruction=" + json.dumps(instruction, ensure_ascii=False)
            blocks.append(f"::: {{{settings}}}\n{text[key]}{suffix}\n:::")
        return "\n\n".join(blocks)

    def render(filename, **fields):
        template = Template((TEMPLATES / filename).read_text(encoding="utf-8"))
        return template.substitute(versions[langs[0]], **fields)

    if markdown is None:
        # Quote bare codes such as "no" that YAML can interpret as booleans.
        lang = langs[0] if "-" in langs[0] else json.dumps(langs[0])
        if len(langs) > 1:
            lang = json.dumps(langs)
        markdown = render("exam.md", lang=lang, instructions=content("instructions"))
    if with_examples:
        # Translated choice labels are plain text in Inspera.
        fractions = "\n\n- [x] $1/2$\n- [ ] $2/5$\n- [x] $3/6$"
        if len(langs) > 1:
            fractions = fractions.replace("$", "")
        markdown += "\n" + render(
            "examples.md", speed=content("speed"), maximum=content("maximum"),
            median=content("median", "\n\n- [ ] 2\n- [x] 4\n- [ ] 5"),
            fractions=content("fractions", fractions), survey=content("survey", "\n\n{{answer}}"),
        )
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
    langs = languages([code.strip() for value in (args.lang or ["en-US"]) for code in value.split(",")])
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

    starter = starter_markdown(langs, with_examples=args.with_examples)

    for path in folders:
        path.mkdir(parents=True, exist_ok=True)
    write_exam_files(exam, starter)
    print(f"Created {exam} and {agents}. Open {exam} to start writing.")
    return 0


def add_init_command(commands):
    description = "Create an exam folder with exam.md, AGENTS.md, figures/ and handouts/"
    command = commands.add_parser("init", help=description, description=description,
                                  usage="%(prog)s [directory] [--lang CODE [CODE ...]] [--with-examples]")
    command.add_argument("directory", nargs="?", type=Path, default=Path("."),
                         help="exam folder to create or use (default: current folder)")
    command.add_argument("--lang", "--languages", dest="lang", nargs="+", action="extend", metavar="CODE",
                         help="one or more language codes, default first (e.g. --lang sv-SE en-US). "
                              "Put the folder before this option. Defaults to en-US")
    add_examples_option(command)
    command.set_defaults(handler=initialize)
