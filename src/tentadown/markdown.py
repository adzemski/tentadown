"""Read editable exam Markdown and render its prompts in Inspera's QTI dialect."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import struct
import subprocess
from typing import Optional
import xml.etree.ElementTree as ET

from .qti_body import BINARY_LABELS, CHOICE_KINDS, languages, qti as q
from .qti_items import choice_scoring, normalize_instruction

READER = "markdown-smart-implicit_figures-auto_identifiers+tex_math_single_backslash"
AUTHOR_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})[ \t]*(?:author-only|\{\.author-only\})[ \t]*")


def inline_text(nodes):
    parts = []
    for node in nodes:
        if node["t"] == "Str":
            parts.append(node["c"])
        elif node["t"] in ("Space", "SoftBreak"):
            parts.append(" ")
        else:
            raise ValueError(f"Expected plain text, found {node['t']}")
    return "".join(parts)


def metadata(node):
    kind, value = node["t"], node["c"]
    if kind == "MetaInlines":
        return inline_text(value)
    if kind == "MetaList":
        return [metadata(entry) for entry in value]
    if kind == "MetaMap":
        return {key: metadata(entry) for key, entry in value.items()}
    raise ValueError(f"Unsupported exam metadata: {kind}")


@dataclass
class Translation:
    blocks: list
    labels: dict = field(default_factory=dict)


@dataclass
class Item:
    id: str
    title: str
    kind: str
    attrs: dict
    blocks: list = field(default_factory=list)
    translations: dict = field(default_factory=dict)
    shared_main: Optional[list] = None


@dataclass
class Section:
    title: str
    items: list = field(default_factory=list)


def without_author_notes(markdown):
    # Pandoc can turn an unclosed code fence into ordinary student-facing prose.
    lines = iter(enumerate(markdown.split("\n"), start=1))
    kept = []
    for number, line in lines:
        opening = AUTHOR_FENCE.fullmatch(line)
        if opening is None:
            kept.append(line)
            continue
        fence = opening[1]
        closing = re.compile(rf" {{0,3}}{fence}{fence[0]}*[ \t]*")
        for _, note_line in lines:
            if closing.fullmatch(note_line):
                break
        else:
            raise ValueError(f"Unclosed author-only fence on line {number}")
        kept.append("")
    return "\n".join(kept)


def task_option(entry):
    if not entry or entry[0]["t"] not in ("Plain", "Para"):
        return None
    inlines = entry[0]["c"]
    if not inlines or inlines[0]["t"] != "Str":
        return None
    # Pandoc turns a Markdown task marker into one character followed by a space.
    marker = inlines[0]["c"]
    if marker not in ("☒", "☐"):
        # Without a label Pandoc leaves the original brackets in the syntax tree.
        if marker.lower() == "[x]" or inlines[:3] == [
                {"t": "Str", "c": "["}, {"t": "Space"}, {"t": "Str", "c": "]"}]:
            raise ValueError("put the alternative text on the same line as its checkbox")
        return None
    if len(entry) != 1 or len(inlines) < 3 or inlines[1]["t"] != "Space":
        raise ValueError("each alternative needs one nonempty paragraph following its checkbox")
    return marker == "☒", inlines[2:]


def task_lists(blocks, nested=False):
    for block in blocks:
        if block["t"] not in ("BulletList", "OrderedList"):
            continue
        ordered = block["t"] == "OrderedList"
        entries = block["c"][1] if ordered else block["c"]
        options = [task_option(entry) for entry in entries]
        if any(option is not None for option in options):
            if nested or ordered:
                raise ValueError("write alternatives as a top-level bullet task list")
            if None in options:
                raise ValueError("each alternative must start with [x] or [ ]")
            yield block, options
        else:
            for entry in entries:
                yield from task_lists(entry, nested=True)


def prepare_choice_options(item, blocks):
    lists = list(task_lists(blocks))
    if len(lists) != 1:
        raise ValueError("supply exactly one task list of alternatives")
    block, options = lists[0]
    choice_scoring(item.kind, item.attrs, len(options), sum(correct for correct, _ in options))
    block.update(t="ChoiceOptions", c=options)
    return [correct for correct, _ in options]


def is_main_image(node):
    return node.get("t") == "Image" and "main" in node["c"][0][1]


def is_main_paragraph(block):
    return (block["t"] in ("Para", "Plain") and len(block["c"]) == 1
            and is_main_image(block["c"][0]))


def contains_main_image(node):
    # Pandoc can also put images inside lists, table cells and formatted text.
    if isinstance(node, list):
        return any(contains_main_image(child) for child in node)
    if isinstance(node, dict):
        return is_main_image(node) or contains_main_image(node.get("c"))
    return False


def read_translations(item, langs):
    if len(langs) == 1:
        if any(block["t"] == "Div" for block in item.blocks):
            raise ValueError("use language blocks only for questions with multiple languages")
        return {langs[0]: Translation(item.blocks)}

    binary = set(BINARY_LABELS.get(item.kind, ()))
    allowed = binary | {"instruction"}
    translations = {}
    for block in item.blocks:
        if is_main_paragraph(block):
            if item.shared_main is not None or translations:
                raise ValueError("place one shared {.main} picture before the language blocks")
            item.shared_main = block["c"][0]["c"]
            continue
        if block["t"] != "Div":
            raise ValueError('put each translation inside ::: {lang="..."} and :::')
        (identifier, classes, pairs), content = block["c"]
        attrs = dict(pairs)
        if identifier or classes or len(pairs) != len(attrs) or "lang" not in attrs:
            raise ValueError("expected a translation with one lang setting")
        lang, = languages(attrs.pop("lang"))
        normalize_instruction(attrs)
        if lang not in langs:
            raise ValueError(f"undeclared language {lang}")
        if lang in translations:
            raise ValueError(f"duplicate translation for {lang}")
        if not content:
            raise ValueError(f"empty translation for {lang}")
        if contains_main_image(content):
            raise ValueError(f"{lang}: {{.main}} is not allowed inside a language block. "
                             "Move the picture before the first language block to share it, "
                             "or remove .main for an inline picture.")
        if attrs.keys() - allowed or any(not value.strip() for value in attrs.values()):
            raise ValueError(f"{lang}: unexpected or empty translation setting")
        labels = {attrs[key] for key in binary if key in attrs}
        if labels and len(labels) != 2:
            raise ValueError(f"{lang}: supply two distinct labels for {' and '.join(BINARY_LABELS[item.kind])}")
        translations[lang] = Translation(content, attrs)
    for lang in langs:
        if lang not in translations:
            raise ValueError(f"missing translation for {lang}")
    return {lang: translations[lang] for lang in langs}


def prepare_item(item, exam_langs):
    normalize_instruction(item.attrs)
    langs = exam_langs
    if "lang" in item.attrs:
        langs = languages([code.strip() for code in item.attrs.pop("lang").split(",")])
        for lang in langs:
            if lang not in exam_langs:
                raise ValueError(f"undeclared language {lang}")
    item.translations = read_translations(item, langs)
    if item.kind in CHOICE_KINDS:
        key = None
        for lang, translation in item.translations.items():
            try:
                options = prepare_choice_options(item, translation.blocks)
            except ValueError as exc:
                raise ValueError(f"{lang}: {exc}") from exc
            if key is not None and options != key:
                raise ValueError(f"{lang} must have the same number of alternatives "
                                 f"and checked positions as {langs[0]}")
            key = options


def run_pandoc(*args, text=""):
    try:
        run = subprocess.run(["pandoc", *args], input=text,
                             capture_output=True, encoding="utf-8")
    except FileNotFoundError as exc:
        raise ValueError("Pandoc is missing. Install Pandoc 3 and reopen your terminal. "
                         "See https://pandoc.org/installing.html") from exc
    if run.returncode:
        raise ValueError(run.stderr.strip())
    return run.stdout


def has_format_marker(source: Path):
    """Look only in the opening YAML block, never in examples in the body."""
    try:
        with source.open(encoding="utf-8-sig") as file:
            if file.readline().rstrip() != "---":
                return False
            marked = False
            for line in file:
                if line.rstrip() in ("---", "..."):
                    return marked
                if re.fullmatch(r'''format:[ \t]+(["']?)tentadown\1(?:[ \t]+#.*)?''', line.rstrip()):
                    marked = True
    except (OSError, UnicodeError):
        pass
    return False


def read_exam(source: Path):
    markdown = without_author_notes(source.read_text(encoding="utf-8"))
    doc = json.loads(run_pandoc("-f", READER, "-t", "json", text=markdown))
    meta = {key: metadata(node) for key, node in doc["meta"].items()}
    if not meta.get("title"):
        raise ValueError("Exam must have a title")
    if "format" in meta and meta["format"] != "tentadown":
        raise ValueError("Unsupported exam format. Use 'format: tentadown' or omit the field")
    unknown = meta.keys() - {"format", "title", "lang", "resources", "total-points"}
    if unknown:
        raise ValueError(f"Unknown exam metadata: {', '.join(sorted(unknown))}")
    langs = languages(meta.get("lang", "en-US"))
    sections, ids = [], set()
    for block in doc["blocks"]:
        if block["t"] == "Header":
            level, (id_, types, pairs), title_nodes = block["c"]
            title = inline_text(title_nodes)
            if level == 1:
                if types or pairs:
                    raise ValueError(f"Unexpected section settings: {title}")
                sections.append(Section(title))
            elif level == 2 and sections:
                if len(types) != 1 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", id_):
                    raise ValueError(f"Supply a stable ID and one question type for {title}")
                if id_ in ids or len(dict(pairs)) != len(pairs):
                    raise ValueError(f"Duplicate ID or attribute at {id_}")
                ids.add(id_)
                sections[-1].items.append(Item(id_, title, types[0], dict(pairs)))
            else:
                raise ValueError(f"Unexpected heading level {level} at {title}")
        elif sections and sections[-1].items:
            sections[-1].items[-1].blocks.append(block)
        else:
            raise ValueError("Place student-facing text inside an item")
    if not sections or any(not section.items for section in sections):
        raise ValueError("Every exam must contain sections and every section must contain items")
    for section in sections:
        for item in section.items:
            try:
                prepare_item(item, langs)
            except ValueError as exc:
                raise ValueError(f"{item.id}: {exc}") from exc
    return meta, sections


def add_text(parent, value):
    if len(parent):
        parent[-1].tail = (parent[-1].tail or "") + value
    else:
        parent.text = (parent.text or "") + value


class Prompt:
    def __init__(self, add_asset, shared_main=None):
        self.main = ET.Element(q("div"), {"class": "question-main-illustration"})
        self.add_asset = add_asset
        if shared_main is not None:
            self.image(self.main, shared_main, main=True)

    def render(self, blocks):
        body = ET.Element(q("itemBody"))
        body.append(self.main)
        self.blocks(body, blocks)
        return body

    def image(self, parent, value, main=False):
        (id_, classes, pairs), alt, (source, title) = value
        allowed = ["main"] if main else []
        sizes = dict(pairs)
        if id_ or classes != allowed or title or sizes.keys() - {"width", "height"}:
            raise ValueError(f"Unsupported image attributes for {source}")
        filename, data = self.add_asset(source)
        attrs = {"src": filename, "alt": inline_text(alt)}
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
            raise ValueError(f"Expected a PNG image: {source}")
        width, height = struct.unpack(">II", data[16:24])
        if main:
            if len(self.main):
                raise ValueError("Only one main illustration is allowed per item")
            attrs.update({"data-orgwidth": str(width), "data-orgheight": str(height), "data-align": ""})
        else:
            attrs.update({"class": "insertedImage", "extension": "png"})
        for name, size in sizes.items():
            if not re.fullmatch(r"[1-9][0-9]*(px)?", size):
                raise ValueError(f"Invalid image {name} for {source}: {size}")
            attrs[name] = size.removesuffix("px")
        ET.SubElement(parent, q("img"), attrs)

    def inlines(self, parent, nodes):
        formats = {"Strong": "strong", "Emph": "em", "Underline": "u",
                   "Subscript": "sub", "Superscript": "sup"}
        for node in nodes:
            kind, value = node["t"], node.get("c")
            if kind == "Str":
                parts = value.split("{{answer}}")
                add_text(parent, parts[0])
                for part in parts[1:]:
                    ET.SubElement(parent, "answer-slot")
                    add_text(parent, part)
            elif kind in ("Space", "SoftBreak"):
                add_text(parent, " ")
            elif kind == "LineBreak":
                ET.SubElement(parent, q("br"))
            elif kind in formats:
                self.inlines(ET.SubElement(parent, q(formats[kind])), value)
            elif kind == "Code":
                ET.SubElement(parent, q("code")).text = value[1]
            elif kind == "Math":
                ET.SubElement(parent, q("span"), {"class": "math-tex"}).text = r"\(" + value[1] + r"\)"
            elif kind == "Image":
                self.image(parent, value)
            elif kind == "Span" and value[0] == ["", ["confirm"], []]:
                self.inlines(ET.SubElement(parent, "confirm-slot"), value[1])
            else:
                raise ValueError(f"Unsupported inline Markdown: {kind}")

    def table(self, parent, value):
        _, caption, _, head, bodies, foot = value
        if caption != [None, []] or len(bodies) != 1 or foot[1]:
            raise ValueError("Expected a simple Markdown pipe table")
        _, row_head_columns, intermediate_head, body_rows = bodies[0]
        if row_head_columns or intermediate_head:
            raise ValueError("Table body headers are unsupported")
        table = ET.SubElement(parent, q("table"))
        for group, rows, tag in (("thead", head[1], "th"), ("tbody", body_rows, "td")):
            if not rows:
                continue
            section = ET.SubElement(table, q(group))
            for _, cells in rows:
                row = ET.SubElement(section, q("tr"))
                for index, (_, _, rowspan, colspan, content) in enumerate(cells):
                    if (rowspan, colspan) != (1, 1):
                        raise ValueError("Merged table cells are unsupported")
                    cell = ET.SubElement(row, q(tag))
                    self.blocks(cell, content)
                    if index < len(cells) - 1:
                        # Keep a visible column gap even in views that strip CSS.
                        add_text(cell, "\u00a0" * 5)

    def blocks(self, parent, blocks):
        for block in blocks:
            kind, value = block["t"], block["c"]
            if kind in ("Para", "Plain"):
                if is_main_paragraph(block):
                    self.image(self.main, value[0]["c"], main=True)
                else:
                    dest = ET.SubElement(parent, q("p")) if kind == "Para" else parent
                    self.inlines(dest, value)
            elif kind == "Table":
                self.table(parent, value)
            elif kind in ("OrderedList", "BulletList"):
                ordered = kind == "OrderedList"
                dest = ET.SubElement(parent, q("ol" if ordered else "ul"))
                if ordered and value[0][0] != 1:
                    dest.set("start", str(value[0][0]))
                for entry in (value[1] if ordered else value):
                    self.blocks(ET.SubElement(dest, q("li")), entry)
            elif kind == "ChoiceOptions":
                options = ET.SubElement(parent, "choice-options")
                for number, (correct, label) in enumerate(value, 1):
                    choice = ET.SubElement(options, q("simpleChoice"), identifier=f"choice_{number}")
                    if correct:
                        choice.set("keyed", "true")
                    self.inlines(choice, label)
                    if not "".join(choice.itertext()).strip() and choice.find(".//" + q("img")) is None:
                        raise ValueError("empty alternative")
            else:
                raise ValueError(f"Unsupported Markdown block: {kind}")
