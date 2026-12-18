"""Generate Inspera QTI 2.2 item declarations, native controls and scoring."""

import re
from copy import deepcopy
from decimal import Decimal, InvalidOperation, localcontext
from importlib.resources import files
from string import Template
from xml.etree import ElementTree as ET

from .qti_body import (CHOICE_KINDS, INLINE_ENTRIES, INSPERA, INSTRUCTION_CLASS,
                       PARAGRAPH_INSTRUCTION, QTI, locale, merge_bodies, native, qti)

XSI = "http://www.w3.org/2001/XMLSchema-instance"
TEMPLATES = files(__package__) / "templates"

OBJECT_TYPES = {
    "document": "content_nativehtml",
    "acknowledgement": "content_question_qti2_composite_form",
    # The reference only identifies the enclosing object type for an ungraded form.
    # Let the importer classify a graded choice from its QTI interaction and variant.
    "true-false": None,
    "multiple-choice": "content_question_qti2_multiple_choice",
    # Let the importer recognize the multiple-cardinality QTI interaction.
    "multiple-response": None,
    "numeric": "content_question_qti2_text_entry_numeric",
    "text-entry": "content_question_qti2_text_entry",
    "essay": "content_question_qti2_extendedtext",
    "short-text": "content_question_qti2_text_area",
    "code": "content_question_qti2_code_editor",
}
ALLOWED = {
    "document": set(),
    "acknowledgement": set(),
    "true-false": {"points", "answer"},
    "multiple-choice": {"points", "shuffle"},
    "multiple-response": {"points", "scoring", "wrong", "max-selections"},
    "numeric": {"points", "answer", "tolerance", "answer-min", "answer-max", "input-width", "scoring"},
    "text-entry": {"points", "answer", "answers", "case-sensitive", "ignore-spaces", "input-width"},
    "essay": {"points", "input-height"},
    "short-text": {"points", "input-height"},
    "code": {"points"},
}
LEGACY_ATTRIBUTES = {
    "min": "answer-min",
    "max": "answer-max",
    "width": "input-width",
    "lines": "input-height",
}


def add(parent, name, **attrs):
    return ET.SubElement(parent, qti(name), attrs)


def declaration(item, name, key, base_type, default=None, cardinality="single"):
    entry = add(item, name, identifier=key, cardinality=cardinality, baseType=base_type)
    if default is not None:
        add(add(entry, "defaultValue"), "value").text = default
    return entry


def decimal_field(attrs, key):
    raw = attrs.get(key)
    if not isinstance(raw, str):
        raise ValueError(f"{key} must be a finite decimal number")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f"{key} must be a finite decimal number") from None
    if not value.is_finite():
        raise ValueError(f"{key} must be a finite decimal number")
    return value


def maximum_points(kind, attrs):
    if kind not in ALLOWED:
        raise ValueError(f"unsupported item type {kind!r}")
    if "points" not in ALLOWED[kind]:
        if "points" in attrs:
            raise ValueError(f"{kind} is ungraded and cannot declare points")
        return Decimal(0)
    points = decimal_field(attrs, "points")
    if points <= 0:
        raise ValueError("points must be positive")
    return points


def positive_integer(attrs, key, default):
    raw = attrs.get(key, str(default))
    if not re.fullmatch(r"[1-9][0-9]*", raw):
        raise ValueError(f"{key} must be a positive integer")
    return raw


def normalize_instruction(attrs):
    """Accept the original prompt spelling on headings and language blocks."""
    if "prompt" in attrs:
        if "instruction" in attrs:
            raise ValueError("use only one of instruction and prompt")
        attrs["instruction"] = attrs.pop("prompt")
    if "instruction" in attrs:
        value = attrs["instruction"]
        if not value.strip() or any(c in value for c in "\r\n\t"):
            raise ValueError("instruction must be a nonempty single line of plain text")


def normalize_attributes(kind, attrs):
    attrs = attrs.copy()
    normalize_instruction(attrs)
    for old, new in LEGACY_ATTRIBUTES.items():
        if old in attrs and new in ALLOWED[kind]:
            if new in attrs:
                raise ValueError(f"use only one of {new} and {old}")
            attrs[new] = attrs.pop(old)
    return attrs


def validate_attributes(kind, attrs):
    unknown = set(attrs) - ALLOWED[kind] - {"instruction"}
    if unknown:
        raise ValueError(f"unexpected {kind} attributes: {', '.join(sorted(unknown))}")


def choice_scoring(kind, attrs, option_count, key_count):
    """Return QTI maxChoices (0 means unlimited) and the partial-credit penalty, if any."""
    validate_attributes(kind, attrs)
    if option_count < 2:
        raise ValueError(f"{kind} needs at least two alternatives")
    if kind == "multiple-choice":
        if attrs.get("shuffle", "false") not in ("true", "false"):
            raise ValueError('shuffle must be "true" or "false"')
        if key_count != 1:
            raise ValueError("multiple-choice requires exactly one checked alternative")
        return "1", None
    if not key_count:
        raise ValueError("multiple-response requires at least one checked alternative")
    policy = attrs.get("scoring", "exact")
    if policy not in ("exact", "per-true"):
        raise ValueError('scoring must be "exact" or "per-true"')
    limit = "0"
    if attrs.get("max-selections", "unlimited") != "unlimited":
        limit = positive_integer(attrs, "max-selections", option_count)
        if not key_count <= int(limit) <= option_count:
            raise ValueError(f"max-selections must be between {key_count} and {option_count}")
    if policy == "exact":
        if "wrong" in attrs:
            raise ValueError('wrong is only used with scoring="per-true"')
        return limit, None
    if "max-selections" not in attrs:
        raise ValueError('per-true requires max-selections (an integer or "unlimited")')
    penalty = decimal_field(attrs, "wrong") if "wrong" in attrs else Decimal(0)
    if penalty > 0:
        raise ValueError("wrong must be zero or a negative mark adjustment")
    return limit, penalty


def map_single_choice(control, choices, key, response, decl, maximum, values):
    """Match Inspera's native mapping and per-alternative feedback checks."""
    control.set("orientation", "vertical")
    mapping = add(decl, "mapping", defaultValue="0")
    add(mapping, "mapEntry", mapKey=key, mappedValue=format(maximum, "f"))
    wrong = ET.Element(qti("or"))
    for choice in choices:
        identifier = choice.attrib["identifier"]
        feedback = add(choice, "feedbackInline", identifier=identifier,
                       outcomeIdentifier=response, showHide="show")
        for name in choice.attrib:
            if name.startswith(native("label-lang-")):
                feedback.set(name, "")
        if identifier != key:
            member = add(wrong, "member")
            add(member, "baseValue", baseType="identifier").text = identifier
            add(member, "variable", identifier=response)
    values.update(key=key, wrong=ET.tostring(wrong, encoding="unicode"))


def configure_choices(body, kind, attrs, response, decl, maximum, mapped, values):
    options = body.findall("choice-options")
    if len(options) != 1:
        raise ValueError(f"{kind} requires one task list of alternatives")
    if any(node.tag in ("answer-slot", "confirm-slot") for node in body.iter()):
        raise ValueError("remove the separate answer marker since the task list places the choices")
    control = options[0]
    choices = control.findall(qti("simpleChoice"))
    keys = []
    for option in choices:
        if option.attrib.pop("keyed", None) == "true":
            keys.append(option.attrib["identifier"])
    limit, penalty = choice_scoring(kind, attrs, len(choices), len(keys))
    control.tag = qti("choiceInteraction")
    control.attrib.update(responseIdentifier=response, maxChoices=limit, shuffle=attrs.get("shuffle", "false"))
    correct = add(decl, "correctResponse")
    for identifier in keys:
        add(correct, "value").text = identifier
    if mapped:
        map_single_choice(control, choices, keys[0], response, decl, maximum, values)
        return None
    if penalty is None:
        return None
    # Map in units of 1 / key_count marks. Dividing the sum once permits equal
    # shares even when points / key_count is a repeating decimal.
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, len(penalty.as_tuple().digits) + len(str(len(keys))))
        wrong_weight = penalty * len(keys)
    mapping = add(decl, "mapping", defaultValue="0", lowerBound="0")
    for opt in choices:
        identifier = opt.attrib["identifier"]
        weight = maximum if identifier in keys else wrong_weight
        add(mapping, "mapEntry", mapKey=identifier, mappedValue=format(weight, "f"))
    return len(keys)


def numeric_limits(attrs):
    # This helper can also be called directly with settings from older exams.
    if "min" in attrs or "max" in attrs:
        attrs = normalize_attributes("numeric", attrs)
    if "tolerance" in attrs and "answer" not in attrs:
        raise ValueError("tolerance requires an answer")
    if "answer" in attrs:
        if "answer-min" in attrs or "answer-max" in attrs:
            raise ValueError("use answer with optional tolerance, or use answer-min and answer-max")
        answer = decimal_field(attrs, "answer")
        tolerance = decimal_field(attrs, "tolerance") if "tolerance" in attrs else Decimal(0)
        if tolerance < 0:
            raise ValueError("tolerance must be nonnegative")
        if tolerance.is_zero():
            return format(answer, "f"), format(answer, "f")
        # Keep the least significant decimal place of both inputs, plus room for a carry.
        lowest = min(answer.as_tuple().exponent, tolerance.as_tuple().exponent)
        highest = max(answer.adjusted(), tolerance.adjusted())
        with localcontext() as ctx:
            ctx.prec = max(ctx.prec, highest - lowest + 2)
            return format(answer - tolerance, "f"), format(answer + tolerance, "f")
    lower, upper = decimal_field(attrs, "answer-min"), decimal_field(attrs, "answer-max")
    if lower > upper:
        raise ValueError("answer-min exceeds answer-max")
    return format(lower, "f"), format(upper, "f")


def configure_text_entry(decl, attrs):
    if ("answer" in attrs) == ("answers" in attrs):
        raise ValueError("text-entry requires exactly one of answer or answers")
    raw_answers = [attrs["answer"]] if "answer" in attrs else attrs["answers"].split("|")
    answers = [answer.strip() for answer in raw_answers]
    case_sensitive = attrs.get("case-sensitive", "false")
    if case_sensitive not in ("true", "false"):
        raise ValueError('case-sensitive must be "true" or "false"')
    ignore_spaces = attrs.get("ignore-spaces", "false")
    if ignore_spaces not in ("true", "false"):
        raise ValueError('ignore-spaces must be "true" or "false"')
    if any(not answer or len(answer) > 500 or any(c in answer for c in "\t\r\n") for answer in answers):
        raise ValueError("each accepted answer must be a single line of 1 to 500 characters")
    keys = answers if case_sensitive == "true" else [answer.casefold() for answer in answers]
    if ignore_spaces == "true":
        keys = [key.replace(" ", "") for key in keys]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate accepted text answer under the selected matching settings")

    # Inspera puts the first answer in correctResponse and compares every
    # accepted literal in responseProcessing, including the first one.
    add(add(decl, "correctResponse"), "value").text = answers[0]
    alternatives = ET.Element(qti("or"))
    for answer in answers:
        match = add(alternatives, "stringMatch", caseSensitive=case_sensitive)
        if ignore_spaces == "true":
            match.set(native("ignoredCharacters"), " ")
        add(match, "baseValue", baseType="string").text = answer
        add(match, "variable", identifier=decl.attrib["identifier"])
    condition = alternatives[0] if len(answers) == 1 else alternatives
    width = positive_integer(attrs, "input-width", max(20, max(map(len, answers))))
    return width, condition


def manual_control(kind, response, attrs):
    settings = {"responseIdentifier": response}
    if kind == "code":
        settings.update({native("variant"): "code", native("codeMode"): "", native("showGutter"): "true"})
    else:
        plain = kind == "short-text"
        settings.update({
            "autoExpand": "true",
            "usePlainText": str(plain).lower(),
            "initialNumberOfLines": positive_integer(attrs, "input-height", 3 if plain else 17),
            native("showWordCount"): str(not plain).lower(),
        })
        if plain:
            settings.update({native("variant"): "textarea", native("fieldWidth"): "100%"})
        else:
            settings.update({"expectedLength": "0", native("editorToolbar"): "default", native("maxWords"): ""})
    control = ET.Element(qti("extendedTextInteraction"), settings)
    if kind != "short-text" or "instruction" in attrs:
        add(control, "prompt").text = attrs.get("instruction")
    return control


def binary_control(response, labels, attrs, prompt_slot=None):
    control = ET.Element(qti("choiceInteraction"), {
        native("variant"): "true_false", "responseIdentifier": response,
        "maxChoices": "1", "shuffle": "false",
    })
    prompt = add(control, "prompt")
    if prompt_slot is not None:
        prompt.text = prompt_slot.text
        prompt.extend(list(prompt_slot))
    else:
        prompt.text = attrs.get("instruction")
    for label in labels:
        choice = add(control, "simpleChoice", identifier=label)
        choice.text = attrs.get(label.lower(), label)
        add(choice, "feedbackInline", identifier=label, outcomeIdentifier=response, showHide="show")
    return control


def place_control(body, kind, attrs, response, entry_width):
    required = kind in INLINE_ENTRIES or kind == "acknowledgement"
    marker = "confirm-slot" if kind == "acknowledgement" else "answer-slot"
    slots = [(p, e) for p in body.iter() for e in p if e.tag in {"answer-slot", "confirm-slot"}]
    if any(e.tag != marker for _, e in slots) or len(slots) > 1 or (required and not slots):
        raise ValueError(f"{kind} requires {'exactly' if required else 'at most'} one {marker}")
    if kind == "document":
        if slots:
            raise ValueError("a document cannot contain an answer field")
        return
    if kind == "acknowledgement":
        control = binary_control(response, ("Yes", "No"), attrs, slots[0][1])
    elif kind == "true-false":
        control = binary_control(response, ("True", "False"), attrs)
    elif kind in INLINE_ENTRIES:
        control = ET.Element(qti("textEntryInteraction"), responseIdentifier=response)
        if kind == "numeric":
            control.set(native("type"), "numeric")
        if entry_width is not None:
            control.set("expectedLength", entry_width)
    else:
        control = manual_control(kind, response, attrs)

    if slots:
        parent, target = slots[0]
        # Block interactions must be siblings of paragraphs, with no incidental paragraph wrapper.
        if kind not in INLINE_ENTRIES and parent.tag == qti("p"):
            if (parent.text or "").strip() or (target.tail or "").strip() or len(parent) != 1:
                raise ValueError("place the block response on its own paragraph")
            target = parent
            parent = next(p for p in body.iter() if target in list(p))
        index = list(parent).index(target)
        control.tail = target.tail
        parent.remove(target)
        parent.insert(index, control)
    else:
        body.append(control)


def needs_spacer(previous, block):
    """Does the DISA editor add a visible blank line between these blocks?"""
    p, br, table = qti("p"), qti("br"), qti("table")
    if block.tag == qti("extendedTextInteraction") and block.findtext(qti("prompt")):
        return False

    def is_blank(node):
        return node.tag == p and not len(node) and not (node.text or "").strip()

    # Lists and standalone figures can sit directly below their introductory text.
    if (previous is None or previous.tag not in (p, qti("ol"), qti("ul"), table)
            or block.tag not in (p, qti("extendedTextInteraction"), qti("choiceInteraction"), table)
            or is_blank(previous) or is_blank(block)):
        return False
    starts_with_break = (len(block) > 0 and block[0].tag == br
                         and not (block.text or "").strip())
    ends_with_break = (len(previous) > 0 and previous[-1].tag == br
                       and not (previous[-1].tail or "").strip())
    picture_only = (len(block) == 1 and block[0].tag == qti("img")
                    and not "".join(block.itertext()).strip())
    return not (starts_with_break or ends_with_break or picture_only)


def space_prompt_blocks(body):
    """Use the same rendered blank line as DISA's editor between prompt paragraphs."""
    p, editor = qti("p"), qti("extendedTextInteraction")

    def spacer(css_class=None):
        node = ET.Element(p, {"class": css_class} if css_class else {})
        node.text = "\u00a0"
        return node

    result = []
    previous = None
    for block in body:
        if needs_spacer(previous, block):
            result.append(spacer())
        result.append(block)
        if block.tag == editor:
            result.append(spacer("blockInteraction"))
        previous = block
    body[:] = result


def declare_scores(item, kind, points, mapped, per_field):
    if per_field:
        hints = declaration(item, "responseDeclaration", "HINTREQUEST", "identifier", cardinality="multiple")
        add(hints, "mapping", defaultValue="0")
    score = declaration(item, "outcomeDeclaration", "SCORE", "float", "0")
    if kind in CHOICE_KINDS and not mapped:
        score.set("normalMaximum", points)
    declaration(item, "outcomeDeclaration", "FEEDBACK", "identifier")
    if per_field:
        declaration(item, "outcomeDeclaration", "HINT_FEEDBACK", "identifier")
        declaration(item, "outcomeDeclaration", "HINT_SCORE", "float")
    if kind in INLINE_ENTRIES:
        declaration(item, "outcomeDeclaration", "isCorrect_RESPONSE-1", "string")
    if per_field:
        for name, value in (("EACH_CORRECT", points), ("EACH_WRONG", "0"), ("ALL_CORRECT", ""),
                            ("UNANSWERED", "0"), ("MINIMUM", "")):
            template = declaration(item, "templateDeclaration", "SCORE_" + name, "float")
            add(template, "defaultValue").text = value
        return
    if kind in INLINE_ENTRIES or mapped:
        declaration(item, "templateDeclaration", "SCORE_EACH_CORRECT", "float",
                    points if kind == "text-entry" or mapped else "0")
        declaration(item, "templateDeclaration", "SCORE_EACH_WRONG", "float", "0")
    if kind != "acknowledgement":
        declaration(item, "templateDeclaration", "SCORE_ALL_CORRECT", "float",
                    "" if kind == "text-entry" or mapped else points)
    if kind in INLINE_ENTRIES or mapped:
        declaration(item, "templateDeclaration", "SCORE_MINIMUM", "float", "")
        declaration(item, "templateDeclaration", "SCORE_UNANSWERED", "float", "0")


def use_per_field_scoring(processing):
    """Native numeric fields award SCORE_EACH_CORRECT and have an empty hint map."""
    for branch in processing.iter(qti("responseElseIf")):
        for override in branch.findall(qti("setOutcomeValue") + "[@identifier='SCORE']"):
            branch.remove(override)
    first = processing[0]
    first.remove(first.find(qti("responseElse")))
    hints = ET.Element(qti("responseCondition"))
    branch = add(hints, "responseIf")
    add(branch, "variable", identifier="HINTREQUEST")
    add(add(branch, "setOutcomeValue", identifier="HINT_SCORE"), "mapResponse", identifier="HINTREQUEST")
    processing.insert(0, hints)


def build_item(identifier: str, title: str, kind: str, attrs: dict[str, str],
               body: ET.Element, lang: str) -> bytes:
    """Build a single-language item without changing the caller's prompt."""
    code = locale(lang)
    return build_translated_item(identifier, title, kind, attrs, {code: deepcopy(body)}, {code: {}})


def build_translated_item(identifier, title, kind, attrs, bodies, labels):
    """Consume ordered QTI prompts and create one set of declarations and scoring."""
    maximum = maximum_points(kind, attrs)
    attrs = normalize_attributes(kind, attrs)
    validate_attributes(kind, attrs)
    instructions = {code: labels[code].get("instruction", attrs.get("instruction")) for code in bodies}
    has_instruction = any(instructions.values())
    default = next(iter(bodies))
    supported = ",".join(bodies)
    mapped = kind == "multiple-choice" and len(bodies) > 1
    per_field = kind == "numeric" and "scoring" in attrs
    if per_field and attrs["scoring"] != "per-field":
        raise ValueError('numeric scoring must be "per-field"')
    item = ET.Element(qti("assessmentItem"), {
        "identifier": identifier, "title": title, "adaptive": "false", "timeDependent": "false",
    })
    if OBJECT_TYPES[kind] is not None:
        item.set(native("objectType"), OBJECT_TYPES[kind])
    item.set(f"{{{XSI}}}schemaLocation", f"{QTI} http://www.imsglobal.org/xsd/qti/qtiv2p2/imsqti_v2p2.xsd")
    if any(variant.tag != qti("itemBody") for variant in bodies.values()):
        raise ValueError("expected a QTI itemBody")
    body = bodies[default]
    response = "RESPONSE" if kind in ("code", "essay", *CHOICE_KINDS) and not mapped else "RESPONSE-1"
    values = {"response": response, "maximum": "0.0"}
    entry_width = None
    partial_key_count = None
    points = format(maximum, "f")
    if maximum:
        values["maximum"] = points if "." in points else points + ".0"

    if kind != "document":
        base_type = {"numeric": "float", "acknowledgement": "identifier",
                     "true-false": "identifier", "multiple-choice": "identifier",
                     "multiple-response": "identifier"}.get(kind, "string")
        cardinality = "multiple" if kind == "multiple-response" else "single"
        decl = declaration(item, "responseDeclaration", response, base_type, cardinality=cardinality)
        if kind == "numeric":
            lower, upper = numeric_limits(attrs)
            if not per_field or "input-width" in attrs:
                entry_width = positive_integer(attrs, "input-width", max(len(lower), len(upper)))
            values.update(lower=lower, upper=upper)
            add(add(decl, "correctResponse"), "value").text = lower
        elif kind == "text-entry":
            entry_width, condition = configure_text_entry(decl, attrs)
            values["accepted_response"] = ET.tostring(condition, encoding="unicode")
        elif kind == "true-false":
            answer = attrs.get("answer", "").strip().lower()
            if answer not in ("true", "false"):
                raise ValueError('true-false requires answer="true" or answer="false"')
            add(add(decl, "correctResponse"), "value").text = answer.capitalize()
        elif kind in CHOICE_KINDS:
            if len(bodies) > 1 or has_instruction:
                for code, variant in bodies.items():
                    choices = variant.find("choice-options")
                    if choices is None:
                        raise ValueError(f"{code}: expected one task list of alternatives")
                    if len(bodies) > 1 and any(len(choice) for choice in choices):
                        raise ValueError(f"{code}: use plain text for translated alternatives")
                    prompt = ET.Element(qti("prompt"))
                    prompt.text = instructions[code]
                    choices.insert(0, prompt)
            if len(bodies) > 1:
                body = merge_bodies(bodies, kind)
            partial_key_count = configure_choices(body, kind, attrs, response, decl, maximum, mapped, values)
        declare_scores(item, kind, points, mapped, per_field)

    if kind not in CHOICE_KINDS:
        for code, variant in bodies.items():
            settings = {**attrs, **labels[code]}
            # A shared editor needs a prompt node even when only one language
            # supplies text. Keep the old short-text layout when none does.
            if kind == "short-text" and has_instruction:
                settings.setdefault("instruction", "")
            try:
                place_control(variant, kind, settings, response, entry_width)
            except ValueError as exc:
                raise ValueError(f"{code}: {exc}") from exc
            space_prompt_blocks(variant)
            if kind in PARAGRAPH_INSTRUCTION and instructions[code]:
                paragraph = ET.Element(qti("p"), {"class": INSTRUCTION_CLASS})
                paragraph.text = instructions[code]
                variant.insert(1, paragraph)  # After the main illustration.
        if len(bodies) > 1:
            body = merge_bodies(bodies, kind)
    elif len(bodies) == 1:
        space_prompt_blocks(body)
    if kind == "document":
        wrapper = ET.Element(qti("div"), {"data-defaultlanguage": default, "data-supportedlanguages": supported})
        wrapper.text = body.text
        wrapper.extend(list(body))
        body.clear()
        body.append(wrapper)
    else:
        body.set(native("defaultLanguage"), default)
        body.set(native("supportedLanguages"), supported)
    item.append(body)
    if kind != "document":
        if kind in INLINE_ENTRIES or mapped:
            template = "mapped-choice-scoring.xml" if mapped else f"{kind}-scoring.xml"
            feedback = ("unanswered", "wrong", "correct", "partially_correct")
        elif partial_key_count is not None:
            template = "per-true-scoring.xml"
            values["key_count"] = str(partial_key_count)
            feedback = ("unanswered", "wrong", "correct", "partially_correct")
        elif kind == "true-false" or kind in CHOICE_KINDS:
            template = "exact-choice-scoring.xml"
            feedback = ("unanswered", "wrong", "correct")
        else:
            template = "manual-scoring.xml"
            feedback = () if kind == "acknowledgement" else ("unanswered", "answered")
        # Text-entry literals are escaped by ElementTree before template substitution.
        scoring = Template((TEMPLATES / template).read_text(encoding="utf-8"))
        processing = ET.fromstring(scoring.substitute(values))
        if per_field:
            use_per_field_scoring(processing)
        item.append(processing)
        for name in feedback:
            add(item, "modalFeedback", identifier="feedback_" + name, outcomeIdentifier="FEEDBACK", showHide="show")
    ET.register_namespace("", QTI)
    ET.register_namespace("inspera", INSPERA)
    ET.register_namespace("xsi", XSI)
    return ET.tostring(item, encoding="utf-8", xml_declaration=True)
