"""Write editable Tentadown Markdown from a QTI question body."""
import re
from textwrap import indent

from .compare import required, tag
from .qti_items import CHOICE_KINDS, needs_spacer, qti


def escape(text):
    """Quote literal punctuation before Pandoc can treat it as markup."""
    value = re.sub(r"[ \t\r\n]+", " ", text or "")
    value = re.sub(r"([\\`*~^$#@<>{}|]|(?<!\w)_|_(?!\w)|&(?=\w+;))", r"\\\1", value)
    # Backslash-escaped square brackets delimit display math in our reader.
    return value.replace("[", "&#91;").replace("]", "&#93;").replace("\u00a0", "&nbsp;")


def paragraph(text):
    # Protect list markers, horizontal rules and other block syntax.
    return re.sub(r"^((?:\d+|[A-Za-z])?)([.)]|[-+=:])(?=\s|[-=]|$)", r"\1\\\2", text.strip())


def prompt_blocks(parent):
    """Omit just the spacers that the exporter will insert again."""
    for i, block in enumerate(parent):
        if (block.tag == qti("p") and not len(block) and (block.text or "").strip(" \n\t") == "\u00a0"
                and i > 0):
            if (block.get("class") == "blockInteraction"
                    and parent[i - 1].tag == qti("extendedTextInteraction")):
                continue
            if i + 1 < len(parent) and needs_spacer(parent[i - 1], parent[i + 1]):
                continue
        yield block


class PromptWriter:
    def __init__(self, kind, keys, asset):
        self.kind = kind
        self.keys = keys
        self.asset = asset

    def image(self, node, main=False):
        source = self.asset(node.attrib["src"])
        settings = [".main"] if main else []
        for dim in ("width", "height"):
            if dim in node.attrib:
                size = node.attrib[dim]
                if not re.fullmatch(r"[1-9][0-9]*", size):
                    raise ValueError(f"Unsupported image {dim} {size!r}")
                settings.append(f"{dim}={size}px")
        suffix = "{" + " ".join(settings) + "}" if settings else ""
        return f"![{escape(node.get('alt'))}]({source}){suffix}"

    def inlines(self, node):
        return escape(node.text) + "".join(self.inline(child) + escape(child.tail) for child in node)

    def inline(self, node):
        name = tag(node)
        if name == "textEntryInteraction":
            return "{{answer}}"
        if name == "br":
            return "\\\n"
        if name == "img":
            return self.image(node)
        if name == "span" and node.get("class") == "math-tex":
            expr = "".join(node.itertext()).strip()
            if not (expr.startswith(r"\(") and expr.endswith(r"\)")):
                raise ValueError("Expected a TeX formula delimited by \\( and \\)")
            return "$" + expr[2:-2].strip() + "$"
        if name == "code":
            text = node.text or ""
            ticks = "`" * (1 + max(map(len, re.findall("`+", text)), default=0))
            if text.startswith(("`", " ")) or text.endswith(("`", " ")):
                text = f" {text} "
            return ticks + text + ticks
        content = self.inlines(node)
        if name == "span":
            return content
        if name == "u":
            return f"[{content}]{{.underline}}"
        marks = {"strong": "**", "b": "**", "em": "*", "i": "*", "sub": "~", "sup": "^"}
        if name not in marks:
            raise ValueError(f"Unsupported inline element {name}")
        if name in ("sub", "sup"):
            content = content.replace(" ", "\\ ")
        return marks[name] + content + marks[name]

    def interaction(self, node):
        if self.kind == "acknowledgement":
            return "[" + self.inlines(required(node, "prompt")) + "]{.confirm}"
        if self.kind in CHOICE_KINDS:
            lines = []
            for option in node.findall(qti("simpleChoice")):
                key = "x" if option.attrib["identifier"] in self.keys else " "
                lines.append(f"- [{key}] " + self.inlines(option).strip())
            return "\n".join(lines)
        return "{{answer}}"

    def listing(self, node):
        ordered = tag(node) == "ol"
        loose = any(child.find(qti("p")) is not None for child in node)
        sep = "\n\n" if loose else "\n"
        entries = []
        for i, entry in enumerate(node, int(node.get("start", "1"))):
            if tag(entry) != "li":
                raise ValueError("Expected a list entry")
            lines = [escape(entry.text)]
            for child in entry:
                if tag(child) in ("p", "ol", "ul"):
                    lines.append(self.block(child))
                else:
                    lines[-1] += self.inline(child)
                lines[-1] += escape(child.tail)
            label = f"{i}. " if ordered else "- "
            content = sep.join(line.strip() for line in lines if line.strip())
            entries.append(label + indent(content, "    ").lstrip())
        return sep.join(entries)

    def table(self, node):
        rows = list(node.iter(qti("tr")))
        if not rows or not len(rows[0]) or tag(rows[0][0]) != "th":
            raise ValueError("Expected a table with a header row")
        lines = []
        for i, row in enumerate(rows):
            cells = [self.inlines(cell).removesuffix("&nbsp;" * 5).strip() for cell in row]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("|" + " --- |" * len(cells))
        return "\n".join(lines)

    def block(self, node):
        name = tag(node)
        if name == "p":
            return paragraph(self.inlines(node))
        if name in ("ol", "ul"):
            return self.listing(node)
        if name == "table":
            return self.table(node)
        if name in ("choiceInteraction", "extendedTextInteraction"):
            return self.interaction(node)
        if name == "div" and node.get("class") == "question-main-illustration":
            return "\n\n".join(self.image(img, main=True) for img in node.iter(qti("img")))
        if name in ("itemBody", "div"):
            blocks = []
            if (node.text or "").strip():
                blocks.append(paragraph(escape(node.text)))
            for child in prompt_blocks(node):
                blocks.append(self.block(child))
                if (child.tail or "").strip():
                    blocks.append(paragraph(escape(child.tail)))
            return "\n\n".join(filter(None, blocks))
        raise ValueError(f"Unsupported prompt block {name}")
