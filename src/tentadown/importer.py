"""Convert an Inspera QTI 2.2 question set into a verified Markdown source."""
from contextlib import ExitStack
from decimal import InvalidOperation
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

from .compare import CP, Package, compare, required, resolve, tag
from .exporter import TEST_EXT, export_exam
from .import_items import read_item
from .import_prompt import PromptWriter, escape
from .initialize import starter_markdown, write_exam_files
from .points import sum_points
from .qti_body import (BINARY_LABELS, INSTRUCTION_CLASS, PARAGRAPH_INSTRUCTION,
                       languages, qti, split_bodies)
from .qti_items import maximum_points


def is_question_set(source):
    """Inspect only the manifest during discovery. Validate the selected ZIP on import."""
    try:
        with ZipFile(source) as archive, archive.open("imsmanifest.xml") as file:
            manifest = ET.parse(file)
            tests = manifest.findall(f"{CP}resources/{CP}resource[@type='imsqti_test_xmlv2p2']")
            return len(tests) == 1
    except (OSError, BadZipFile, LookupError, RuntimeError, ValueError, ET.ParseError, zlib.error):
        return False


def markdown_path(source):
    stem = source.stem
    if stem.lower().endswith(".qti"):
        stem = stem[:-4]
    return source.with_name(stem + ".md")


class ImportedAssets:
    def __init__(self, package, output, overwrite):
        self.package = package
        stem = re.sub(r"[^A-Za-z0-9-]+", "-", output.stem).strip("-") or "exam"
        self.folder = stem + "-assets"
        # Consent to replace Markdown never extends to the original attachments.
        if overwrite:
            number = 1
            while (output.parent / self.folder).exists() or (output.parent / self.folder).is_symlink():
                number += 1
                self.folder = f"{stem}-assets-{number}"
        self.paths = {}
        self.files = {}

    def add(self, owner, href):
        member = resolve(owner, href)
        if member not in self.paths:
            # Never use an archive member name as a filesystem path.
            suffix = Path(member).suffix.lower()
            if not re.fullmatch(r"\.[a-z0-9]+", suffix):
                raise ValueError(f"Missing or invalid asset extension: {member}")
            path = f"{self.folder}/asset-{len(self.paths) + 1}{suffix}"
            self.files[path] = self.package.archive.read(member)
            self.paths[member] = path
        return self.paths[member]


def children(node, *allowed):
    for child in node:
        if child.tag not in allowed:
            raise ValueError(f"Unsupported {tag(child)} in {tag(node)}")
        yield child


def header(package, total, assets, langs):
    # Pandoc parses Markdown inside YAML strings, even quoted ones.
    def quote(text):
        return json.dumps(escape(text), ensure_ascii=False)

    test = package.assessment
    lang = quote(langs[0]) if len(langs) == 1 else json.dumps(langs)
    lines = ["---", "format: tentadown", "title: " + quote(test.attrib["title"]),
             "lang: " + lang, f"total-points: {total:f}"]
    resources = test.find(qti("additionalResources"))
    if resources is not None and len(resources):
        lines.append("resources:")
        for resource in children(resources, qti("resource")):
            lines.append("  - title: " + quote(required(resource, "title").text))
            link = required(resource, "link").text
            if resource.get("type") == "file":
                lines.append("    file: " + quote(assets.add(package.assessment_path, link)))
            elif resource.get("type") == "link":
                lines.append("    url: " + quote(link))
                for field, attr in (("linkMatch", "match"), ("rootUrl", "rootUrl")):
                    value = resource.findtext(qti(field))
                    if value is not None:
                        lines.append(f"    {attr}: " + quote(value))
            else:
                raise ValueError("Expected a file or link resource")
    return "\n".join([*lines, "---"])


def settings(attrs):
    fields = []
    for key, value in attrs.items():
        if any(c in value for c in "\r\n\t"):
            raise ValueError(f"Expected a single line for {key}")
        value = re.sub(r'([\\&"])', r'\\\1', value)
        fields.append(f'{key}="{value}"')
    return " ".join(fields)


def heading(title, identifier, kind, attrs):
    fields = [f"#{identifier}", f".{kind}", settings(attrs)]
    return "## " + escape(title) + " {" + " ".join(filter(None, fields)) + "}"


def take_instruction(kind, body):
    """Keep instructions separate from question prose and confirmation statements."""
    if kind in PARAGRAPH_INSTRUCTION:
        node = body.find(qti("p") + f"[@class='{INSTRUCTION_CLASS}']")
        if node is None:
            return None
        body.remove(node)
    else:
        node = body.find(".//" + qti("choiceInteraction") + "/" + qti("prompt"))
        if node is None:
            node = body.find(".//" + qti("extendedTextInteraction") + "/" + qti("prompt"))
        if node is None:
            return None
    if len(node):
        raise ValueError("expected plain text in the instruction")
    return node.text


def translated_prompt(prompt, variants, instructions):
    if len(variants) == 1:
        return prompt.block(next(iter(variants.values())))
    parts = []
    for lang, variant in variants.items():
        attrs = {"lang": lang}
        if instructions[lang]:
            attrs["instruction"] = instructions[lang]
        if prompt.kind in BINARY_LABELS:
            names = BINARY_LABELS[prompt.kind]
            labels = [node.text for node in required(variant, "choiceInteraction").findall(qti("simpleChoice"))]
            if len(labels) != 2 or not all(labels):
                raise ValueError(f"{lang}: expected two binary labels")
            if labels != [name.capitalize() for name in names]:
                attrs.update(zip(names, labels))
        parts.append("::: {" + settings(attrs) + "}\n" + prompt.block(variant) + "\n:::")
    return "\n\n".join(parts)


def to_markdown(package, assets, *, with_examples=False):
    test = package.assessment
    supported = test.get(f"{{{TEST_EXT}}}supportedLanguages")
    if not supported:
        raise ValueError("Export QTI 2.2 with 'Include Inspera namespaces and content' enabled")
    langs = languages(supported.split(","))
    parts = [child for child in children(test, qti("additionalResources"), qti("testPart"))
             if child.tag == qti("testPart")]
    if len(parts) != 1 or len(test.findall(qti("additionalResources"))) > 1:
        raise ValueError("Expected one test part and at most one resource list")
    blocks, scores = [], []
    sections = list(children(parts[0], qti("assessmentSection")))
    for section in sections:
        blocks.append("# " + escape(section.attrib["title"]))
        for ref in children(section, qti("assessmentItemRef")):
            path = resolve(package.assessment_path, ref.attrib["href"])
            if package.registered.get(path) != "imsqti_item_xmlv2p2":
                raise ValueError(f"Unregistered question {path}")
            if len(ref):
                raise ValueError(f"{path}: unsupported item reference settings")
            item = package.xml(path)
            title = item.attrib["title"]
            try:
                main, variants = split_bodies(required(item, "itemBody"), langs)
                kind, attrs, keys = read_item(item, next(iter(variants.values())))
                instructions = {lang: take_instruction(kind, body) for lang, body in variants.items()}
                if len(variants) == 1:
                    instruction, = instructions.values()
                    if instruction:
                        attrs["instruction"] = instruction
                if list(variants) != langs:
                    attrs["lang"] = ",".join(variants)
                scores.append({"points": maximum_points(kind, attrs)})
                blocks.append(heading(title, f"q{len(scores)}", kind, attrs))
                prompt = PromptWriter(kind, keys, lambda href: assets.add(path, href))
                if main is not None:
                    blocks.append(prompt.block(main))
                blocks.append(translated_prompt(prompt, variants, instructions))
            except (ValueError, KeyError, InvalidOperation) as exc:
                raise ValueError(f"{title} ({path}): {exc}") from exc
    total = sum_points(scores)
    blocks.insert(0, header(package, total, assets, langs))
    markdown = "\n\n".join(filter(None, blocks)) + "\n"
    markdown = starter_markdown(langs, markdown=markdown, with_examples=with_examples)
    return markdown, len(sections), len(scores), total


def verify(package, markdown, assets):
    # Validate exactly what the author will export. Restrict asset reads to
    # the imported files even if some input was interpreted as new markup.
    with TemporaryDirectory() as work:
        source = Path(work) / "exam.md"
        source.write_text(markdown, encoding="utf-8")
        rebuilt = source.with_suffix(".zip")
        export_exam(source, rebuilt, read_asset=assets.files.__getitem__)
        with ZipFile(rebuilt) as archive:
            errors, _ = compare(package, Package(archive, strict=True))
        if errors:
            raise ValueError("Cannot reproduce this question set in Markdown. " + errors[0])


def save(output, markdown, assets, overwrite):
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects existing exams, including dangling symlinks.
    with ExitStack() as cleanup:
        if assets.files:
            folder = output.parent / assets.folder
            folder.mkdir()
            cleanup.callback(folder.rmdir)
        for name, data in assets.files.items():
            path = output.parent / name
            with path.open("xb") as file:
                cleanup.callback(path.unlink)
                file.write(data)
        write_exam_files(output, markdown, overwrite=overwrite)
        cleanup.pop_all()


def import_exam(source: Path, output=None, *, overwrite=False, with_examples=False) -> str:
    """Write the Markdown file and any assets after a round-trip check."""
    if output is None:
        output = markdown_path(source)
    if source.resolve() == output.resolve():
        raise ValueError("Use different paths for the input ZIP and Markdown file")
    if output.is_symlink() or (output.exists() and not overwrite):
        raise ValueError(f"{output} already exists. Choose a new path with -o")
    with ZipFile(source) as archive:
        package = Package(archive, strict=False)
        assets = ImportedAssets(package, output, overwrite)
        markdown, sections, items, total = to_markdown(package, assets, with_examples=with_examples)
        folder = output.parent / assets.folder
        if assets.files and (folder.exists() or folder.is_symlink()):
            raise ValueError(f"{folder} already exists. Choose a new path with -o")
        verify(package, markdown, assets)
    save(output, markdown, assets, overwrite)
    return f"{output} — {sections} sections, {items} items, {total:f} marks, {len(assets.files)} assets"
