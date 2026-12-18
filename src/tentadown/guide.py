"""Use the authoring sections of Tentadown's own README as the offline guide."""
from importlib.metadata import PackageNotFoundError, metadata
from pathlib import Path


TOPICS = {
    "header": "### Exam header",
    "resources": "### Exam header",  # Includes the YAML example above the resource rules.
    "sections": "### Sections and problem headings",
    "instructions": "### Question instructions",
    "languages": "### Multiple languages",
    "formatting": "### Formatting questions",
    "pictures": "#### Pictures",
    "math": "#### Mathematics",
    "author-only": "### Author-only notes",
    "document": "#### Document",
    "acknowledgement": "#### Acknowledgement",
    "numeric": "#### Numeric answers",
    "text-entry": "#### Automatically graded text entry",
    "true-false": "#### True or False",
    "multiple-choice": "#### Multiple choice",
    "multiple-response": "#### Multiple response",
    "short-text": "#### Short text",
    "essay": "#### Essay",
    "code": "#### Code",
}


def readme():
    # In a checkout, prefer the editable README to possibly stale installed metadata.
    src = Path(__file__).resolve().parents[1]
    if src.name == "src" and (src.parent / "pyproject.toml").is_file():
        return (src.parent / "README.md").read_text(encoding="utf-8")
    try:
        info = metadata("tentadown")
    except PackageNotFoundError as exc:
        raise ValueError("Missing Tentadown documentation. Reinstall Tentadown.") from exc
    # Python 3.9 exposes the long description as the message body.
    return info.get("Description") or info.get_payload() or ""


def guide_text(topic):
    lines = readme().splitlines()
    try:
        guide = lines[lines.index("## Markdown format"):lines.index("## One-time setup")]
        if topic is None:
            guide += lines[lines.index("### Check"):lines.index("### Import from QTI")]
            return "\n".join(guide).strip()

        # Exam examples use # and ## inside fences. Only ### and #### delimit topics.
        heading = TOPICS[topic]
        start = guide.index(heading)
        ends = ("### ", "#### ") if heading.startswith("#### ") else ("### ",)
        section = [heading]
        for line in guide[start + 1:]:
            if line.startswith(ends):
                break
            section.append(line)
    except ValueError as exc:
        raise ValueError("Incomplete authoring guide. Reinstall Tentadown.") from exc

    # The README gives these shared rules once, under the first type of each group.
    if topic == "multiple-response":
        section.extend(line for line in guide if line.startswith("**For both choice types**"))
    if topic in ("essay", "code"):
        section.extend(line for line in guide if line.startswith("**For all three manually graded types**"))
    return "\n".join(section).strip()


def show_guide(args):
    print(guide_text(args.topic))
    return 0


def add_guide_command(commands):
    description = "Read the offline Markdown authoring guide and question examples"
    command = commands.add_parser("guide", help=description,
                                  description=description + ". Omit TOPIC for the full guide.")
    command.add_argument("topic", nargs="?", choices=TOPICS, metavar="TOPIC",
                         help="Choose one from " + ", ".join(TOPICS))
    command.set_defaults(handler=show_guide)
