"""Compare the student content and grading of two Inspera QTI 2.2 question sets."""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile


QTI = "{http://www.imsglobal.org/xsd/imsqti_v2p2}"
CP = "{http://www.imsglobal.org/xsd/imscp_v1p1}"
XSI = "{http://www.w3.org/2001/XMLSchema-instance}"
ITEM_NS = "{http://www.inspera.no/qti}"


def tag(node):
    return node.tag.rsplit("}", 1)[-1]


def required(parent, name):
    child = parent.find(QTI + name)
    if child is None:
        raise ValueError(f"Missing {name} in {parent.tag}")
    return child


def resolve(owner, href):
    if not href or href.startswith("/") or ":" in href or "\\" in href:
        raise ValueError(f"Invalid package reference {href!r} from {owner}")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(owner), href))
    if path.startswith("../") or path == "..":
        raise ValueError(f"Reference escapes package from {owner}: {href}")
    return path


class Package:
    def __init__(self, archive, strict):
        self.archive = archive
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate ZIP member")
        try:
            bad = archive.testzip()
        except RuntimeError as exc:
            raise ValueError(f"Cannot read ZIP: {exc}") from exc
        if bad:
            raise ValueError(f"Bad ZIP checksum for {bad}")
        manifest = self.xml("imsmanifest.xml")
        entries = manifest.findall(f"{CP}resources/{CP}resource")
        tests = [entry for entry in entries if entry.get("type") == "imsqti_test_xmlv2p2"]
        if len(tests) != 1:
            raise ValueError(f"Expected one QTI 2.2 test, found {len(tests)}")
        ids = {e.attrib["identifier"] for e in entries}
        if len(ids) != len(entries):
            raise ValueError("Duplicate manifest identifier")
        self.registered = {}
        members = {"imsmanifest.xml"}
        for entry in entries:
            path = resolve("imsmanifest.xml", entry.attrib["href"])
            if path in self.registered:
                raise ValueError(f"Duplicate manifest resource path {path}")
            self.registered[path] = entry.get("type")
            for child in entry.findall(CP + "file"):
                name = resolve("imsmanifest.xml", child.attrib["href"])
                archive.getinfo(name)
                members.add(name)
            if strict:
                for dep in entry.findall(CP + "dependency"):
                    if dep.get("identifierref") not in ids:
                        raise ValueError(f"Unresolved manifest dependency in {path}")
        if strict:
            files = {name for name in names if not name.endswith("/")}
            if files != members:
                raise ValueError(f"ZIP / manifest inventory mismatch: {sorted(files ^ members)}")
        self.assessment_path = resolve("imsmanifest.xml", tests[0].attrib["href"])
        self.assessment = self.xml(self.assessment_path)
        if self.assessment.tag != QTI + "assessmentTest":
            raise ValueError("Assessment root is not a QTI 2.2 assessmentTest")

    def xml(self, name):
        try:
            return ET.fromstring(self.archive.read(name))
        except (ET.ParseError, LookupError) as exc:
            raise ValueError(f"{name}: {exc}") from exc

    def asset(self, owner, href):
        data = self.archive.read(resolve(owner, href))
        return len(data), sha256(data).hexdigest()


def remap_ids(value, ids):
    return ids.get(value, value)


def normalized_attrs(node, ids, omit=()):
    return tuple(sorted((key, value if key.startswith(ITEM_NS + "label-lang-") else remap_ids(value, ids))
                        for key, value in node.attrib.items()
                        if key not in omit))


def compact(value):
    return " ".join((value or "").split())


def scoring_tree(node, ids, base_type=None):
    base_type = node.get("baseType", base_type)
    name = tag(node)
    if base_type == "string" and name in {"baseValue", "value"}:
        # Text-entry keys can depend on spaces, capitalization and leading zeros.
        text = node.text or ""
    else:
        text = remap_ids(compact(node.text), ids)
        if name in {"baseValue", "value"} and re.fullmatch(r"-?\d+(?:\.\d+)?", text):
            text = str(Decimal(text).normalize())
    attr_ids = {} if base_type == "string" and name == "mapEntry" else ids
    return (node.tag, normalized_attrs(node, attr_ids), text,
            tuple(scoring_tree(c, ids, base_type) for c in node))


def choice_ids(body):
    # Choices and their corresponding feedback/references can receive fresh IDs.
    ids = {}
    for i, choice in enumerate(body.iter(QTI + "simpleChoice")):
        old = choice.attrib["identifier"]
        if old in ids:
            raise ValueError(f"Duplicate choice {old}")
        ids[old] = f"CHOICE-{i + 1}"
    return ids


def body_events(package, path, body, ids):
    events = []
    style_tags = {"b": "strong", "strong": "strong", "i": "em", "em": "em",
                  "u": "u", "code": "code", "sup": "sup", "sub": "sub"}

    def text(value, styles):
        for token in re.findall(r"\w+|[^\w\s]", value or ""):
            events.append(("text", token, tuple(sorted(styles))))

    def visit(node, styles=(), main=False):
        name = tag(node)
        if node.tag != QTI + name:
            raise ValueError(f"{path}: unexpected body namespace: {node.tag}")
        if "lang" in node.attrib:
            events.append(("translation", name, node.get("lang"), compact(node.get("style"))))
        if name == "div" and node.get("class") == "question-main-illustration":
            main = True
        if name == "img":
            digest = package.asset(path, node.attrib["src"])
            dims = (node.get("width"), node.get("height"))
            events.append(("image", main, node.get("alt", ""), *dims, *digest))
            return
        if name == "span" and node.get("class") == "math-tex":
            expr = compact("".join(node.itertext()))
            # Any spaces just inside the TeX delimiters are editor padding.
            if expr.startswith(r"\(") and expr.endswith(r"\)"):
                expr = expr[2:-2].strip()
            else:
                raise ValueError(f"Unrecognized formula representation in {path}: {expr!r}")
            events.append(("math", expr, tuple(sorted(styles))))
            return
        if name == "br":
            events.append(("line break",))
            return
        if name == "p" and not len(node) and not (node.text or "").strip():
            events.append(("spacer" if "\u00a0" in (node.text or "") else "empty paragraph",
                           node.get("class", "")))
            return
        if name in style_tags:
            styles = (*styles, style_tags[name])
        elif name in {"li", "ol", "ul", "p"}:
            events.append(("open", name, normalized_attrs(node, ids, ["style"])))
        elif name not in {"itemBody", "div", "span"}:
            events.append(("open", name, normalized_attrs(node, ids)))

        text(node.text, styles)
        for child in node:
            visit(child, styles, main)
            text(child.tail, styles)

        if name not in style_tags and name not in {"itemBody", "div", "span"}:
            events.append(("close", name))

    visit(body)
    return events


def resource_signature(package):
    resources = package.assessment.find(QTI + "additionalResources")
    found = []
    for entry in resources if resources is not None else ():
        fields = []
        for child in entry:
            value = child.text or ""
            if tag(child) == "link" and entry.get("type") == "file":
                value = package.asset(package.assessment_path, value)
            fields.append((child.tag, value))
        found.append((entry.tag, normalized_attrs(entry, {}), fields))
    return found


def readable_text(node):
    """Keep meaningful spaces even across adjacent emphasis spans and punctuation."""
    name = tag(node)
    blocks = {"li", "p", "br", "ol", "ul", "div", "img", "itemBody", "prompt", "simpleChoice"}
    separator = " " if name in blocks or name.endswith("Interaction") else ""
    if name == "span" and node.get("class") == "math-tex":
        # Formulas have their own comparison; do not hide surrounding word spacing.
        return "[equation]"
    return (separator + (node.text or "")
            + "".join(readable_text(child) + (child.tail or "") for child in node)
            + separator)


def find_first_difference(old, new, path=""):
    if old == new:
        return None
    if isinstance(old, (list, tuple)) and isinstance(new, (list, tuple)):
        for i, (left, right) in enumerate(zip(old, new)):
            if left != right:
                return find_first_difference(left, right, f"{path}[{i}]")
        return f"{path}: {len(old)} entries in reference, {len(new)} in comparison"
    return f"{path}: {str(old)[:150]!r} versus {str(new)[:150]!r}"


def item_points(root):
    body = required(root, "itemBody")
    maximum = root.findtext(f"{QTI}templateDeclaration[@identifier='SCORE_ALL_CORRECT']/"
                            f"{QTI}defaultValue/{QTI}value", default="").strip()
    control = {
        "content_question_qti2_text_entry": "textEntryInteraction",
        "content_question_qti2_text_entry_numeric": "textEntryInteraction",
        "content_question_qti2_multiple_choice": "choiceInteraction",
    }.get(root.get(ITEM_NS + "objectType"))
    fields = list(body.iter(QTI + control)) if control else []
    langs = body.get(ITEM_NS + "supportedLanguages", "").split(",")
    translated = (control == "textEntryInteraction" and len(fields) == len(langs)
                  and len({field.attrib.get("responseIdentifier") for field in fields}) == 1)
    if not maximum and (len(fields) == 1 or translated):
        # Native per-answer scoring leaves the all-correct override empty.
        maximum = root.findtext(
            f"{QTI}responseProcessing/{QTI}responseCondition[@{ITEM_NS}type='max_score_upper_bound']/"
            f"{QTI}responseIf/{QTI}setOutcomeValue[@identifier='SCORE']/{QTI}baseValue",
            default="",
        ).strip()
    return Decimal(maximum or "0")


def item_signature(package, item_path):
    root = package.xml(item_path)
    if root.tag != QTI + "assessmentItem":
        raise ValueError(f"{item_path} is not a QTI 2.2 assessmentItem")
    body = required(root, "itemBody")
    ids = choice_ids(body)
    language = tuple(sorted((key, value) for node in body.iter()
                            for key, value in node.attrib.items()
                            if "language" in key.lower()))
    nonbody = [scoring_tree(child, ids) for child in root if child is not body]
    return {
        "item attributes": normalized_attrs(root, ids, {"identifier", XSI + "schemaLocation"}),
        "language": language,
        "word spacing": compact(readable_text(body)),
        "body": body_events(package, item_path, body, ids),
        "declarations, response processing and feedback": nonbody,
    }, item_points(root)


def compare(old, new, expected_title=None):
    """Return a list of differences and, on success, a summary of the match."""
    errors = []

    def check(label, left, right):
        difference = find_first_difference(left, right)
        if difference is not None:
            errors.append(f"{label} {difference}")

    old_root, new_root = old.assessment, new.assessment
    check("Test title", expected_title if expected_title is not None else old_root.get("title"),
          new_root.get("title"))
    check("Test attributes", normalized_attrs(old_root, {}, {"identifier", "title"}),
          normalized_attrs(new_root, {}, {"identifier", "title"}))
    check("Exam-wide resources", resource_signature(old), resource_signature(new))
    parts = old_root.findall(QTI + "testPart"), new_root.findall(QTI + "testPart")
    check("Test part count", len(parts[0]), len(parts[1]))
    count = Counter()
    total = Decimal(0)
    generated_items = set()
    for part1, part2 in zip(*parts):
        check("Part navigation and submission", normalized_attrs(part1, {}, {"identifier"}),
              normalized_attrs(part2, {}, {"identifier"}))
        sections = part1.findall(QTI + "assessmentSection"), part2.findall(QTI + "assessmentSection")
        check("Section count", len(sections[0]), len(sections[1]))
        for sec1, sec2 in zip(*sections):
            label = sec1.attrib["title"]
            check(f"{label} section settings", normalized_attrs(sec1, {}, {"identifier"}),
                  normalized_attrs(sec2, {}, {"identifier"}))
            refs1 = sec1.findall(QTI + "assessmentItemRef")
            refs2 = sec2.findall(QTI + "assessmentItemRef")
            check(f"{label} item count", len(refs1), len(refs2))
            count["sections"] += 1
            for i, (ref1, ref2) in enumerate(zip(refs1, refs2), 1):
                paths = [resolve(pkg.assessment_path, ref.attrib["href"])
                         for pkg, ref in ((old, ref1), (new, ref2))]
                for pkg, item_path in zip((old, new), paths):
                    if pkg.registered.get(item_path) != "imsqti_item_xmlv2p2":
                        raise ValueError(f"Unregistered question {item_path}")
                generated_items.add(paths[1])
                check(f"{label}, item {i}, reference settings",
                      normalized_attrs(ref1, {}, {"identifier", "href"}),
                      normalized_attrs(ref2, {}, {"identifier", "href"}))
                source, points = item_signature(old, paths[0])
                target, _ = item_signature(new, paths[1])
                for field in source:
                    check(f"{label}, item {i}, {field}", source[field], target[field])
                count["items"] += 1
                count["scored"] += int(points > 0)
                count["equations"] += sum(e[0] == "math" for e in source["body"])
                count["pictures"] += sum(e[0] == "image" for e in source["body"])
                total += points

    item_resources = {path for path, typ in new.registered.items() if typ == "imsqti_item_xmlv2p2"}
    check("Referenced question resources", tuple(sorted(generated_items)), tuple(sorted(item_resources)))
    if errors:
        return errors, ""
    summary = (
        f"Matched {count['sections']} ordered sections and {count['items']} items "
        f"({count['scored']} scored, {total} points).\n"
        f"Matched question content, paragraph spacing, line breaks, controls, scoring, {count['equations']} equations, "
        f"{count['pictures']} picture placements, and {len(resource_signature(old))} exam resources."
    )
    return errors, summary


def compare_files(reference, generated, expected_title=None):
    """Compare a reference export with a strictly validated generated package."""
    with ZipFile(reference) as ref, ZipFile(generated) as result:
        return compare(Package(ref, strict=False), Package(result, strict=True), expected_title)
