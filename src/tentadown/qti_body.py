"""Inspera language codes and translated QTI item bodies."""
from copy import deepcopy
import re
from xml.etree import ElementTree as ET

QTI = "http://www.imsglobal.org/xsd/imsqti_v2p2"
INSPERA = "http://www.inspera.no/qti"
CHOICE_KINDS = ("multiple-choice", "multiple-response")
INLINE_ENTRIES = ("numeric", "text-entry")
BINARY_LABELS = {"true-false": ("true", "false"), "acknowledgement": ("yes", "no")}
# Inline entries and documents have no prompt. An acknowledgement uses its
# prompt for the statement the student confirms.
PARAGRAPH_INSTRUCTION = (*INLINE_ENTRIES, "document", "acknowledgement")
INSTRUCTION_CLASS = "tentadown-instruction"


def qti(name):
    return f"{{{QTI}}}{name}"


def native(name):
    return f"{{{INSPERA}}}{name}"


def locale(lang):
    return lang.lower().replace("-", "_")


def languages(value):
    codes = value if isinstance(value, list) else [value]
    if not codes:
        raise ValueError("lang needs at least one language")
    result = []
    for code in codes:
        if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z]+(?:[-_][a-zA-Z0-9]+)*", code):
            raise ValueError(f"Invalid language code {code!r}. Use a code such as sv-SE")
        language, *region = locale(code).split("_")
        lang = "-".join([language, *(part.upper() for part in region)])
        if lang in result:
            raise ValueError(f"Duplicate language {lang}")
        result.append(lang)
    return result


def translated_blocks(groups):
    """Inspera puts hidden translations before the untagged default blocks."""
    default, *others = groups
    for code in [*others, default]:
        for block in groups[code]:
            if code != default:
                block.set("lang", code)
                block.set("style", "display: none;")
            else:
                block.set("style", "")
            yield block


def merge_control(controls):
    control = next(iter(controls.values()))
    for code, variant in list(controls.items())[1:]:
        label = native("label-lang-" + code)
        if len(variant) != len(control):
            raise ValueError(f"{code}: inconsistent response alternatives")
        for node, translation in zip(control, variant):
            if node.tag == qti("prompt") and (len(node) or len(translation)):
                raise ValueError("use plain text for translated prompts")
            node.set(label, translation.text or "")
    return control


def merge_bodies(bodies, kind):
    """Block controls are shared. Inline fields repeat with one response ID."""
    body = next(iter(bodies.values()))
    main = body[0]
    before, controls, after = {}, {}, {}
    for code, variant in bodies.items():
        if variant[0] is not main and ET.tostring(variant[0]) != ET.tostring(main):
            raise ValueError("expected one shared main illustration across languages")
        blocks = variant[1:]
        if kind in ("document", *INLINE_ENTRIES):
            before[code] = blocks
            continue
        indices = [i for i, block in enumerate(blocks) if block.tag in (
            "choice-options", qti("choiceInteraction"), qti("extendedTextInteraction"))]
        if len(indices) != 1:
            raise ValueError(f"{code}: expected one top-level response")
        i = indices[0]
        before[code], controls[code], after[code] = blocks[:i], blocks[i], blocks[i + 1:]
        if kind in CHOICE_KINDS and not after[code]:
            # The native choice editor leaves one trailing paragraph in each language.
            tail = ET.Element(qti("p"))
            if variant is not body:
                tail.text = "\u00a0"
            after[code].append(tail)
    body[:] = [main, *translated_blocks(before)]
    if controls:
        body.append(merge_control(controls))
        body.extend(translated_blocks(after))
    return body


def localize_control(control, code, default):
    """Recover the text for one language from Inspera's shared choice control."""
    for node in control:
        if node.tag not in (qti("prompt"), qti("simpleChoice")):
            raise ValueError("unexpected child in translated control")
        if code != default:
            attr = native("label-lang-" + code)
            if attr not in node.attrib:
                raise ValueError(f"missing {code} translation of a choice or prompt")
            node.text = node.attrib[attr]
        for feedback in node.findall(qti("feedbackInline")):
            if len(feedback) or (feedback.text or "").strip() or any(
                    v for k, v in feedback.attrib.items() if k.startswith(native("label-lang-"))):
                raise ValueError("translated choice feedback is unsupported")
            node.remove(feedback)


def split_bodies(body, exam_langs):
    """Keep the shared illustration separate from the ordered translations."""
    wrapper = body.find(qti("div") + "[@data-supportedlanguages]")
    if wrapper is not None:
        body = wrapper
        supported = body.get("data-supportedlanguages")
        default = body.get("data-defaultlanguage")
    else:
        supported = body.get(native("supportedLanguages"))
        default = body.get(native("defaultLanguage"))
    if not supported or not default:
        raise ValueError("missing item language settings")
    langs = languages(supported.split(","))
    if default != locale(langs[0]) or not set(langs) <= set(exam_langs):
        raise ValueError(f"inconsistent item languages {supported!r} with default {default!r}")
    if len(langs) == 1:
        return None, {langs[0]: body}

    main = None
    variants = {lang: ET.Element(qti("itemBody")) for lang in langs}
    for block in body:
        if block.tag == qti("div") and block.get("class") == "question-main-illustration":
            if main is not None or block.get("lang"):
                raise ValueError("expected one shared main illustration across languages")
            main = block
        elif block.tag in (qti("choiceInteraction"), qti("extendedTextInteraction")):
            for lang, variant in variants.items():
                control = deepcopy(block)
                localize_control(control, locale(lang), default)
                variant.append(control)
        else:
            lang, = languages(block.get("lang", default))
            if lang not in variants:
                raise ValueError(f"undeclared translation for {lang}")
            variants[lang].append(block)
    for variant in variants.values():
        if (len(variant) >= 2 and variant[-2].tag == qti("choiceInteraction")
                and variant[-1].tag == qti("p") and not len(variant[-1])
                and not (variant[-1].text or "").strip()):
            variant.remove(variant[-1])
    return main, variants
