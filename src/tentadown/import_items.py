"""Recover Markdown question settings from Inspera QTI controls and scoring."""
from decimal import Decimal, localcontext

from .compare import item_points, required, tag
from .qti_items import OBJECT_TYPES, native, qti


def number(value):
    # Bound fixed-point expansion before formatting an exponent supplied by a ZIP.
    value = Decimal(value)
    if not value.is_finite() or abs(value.as_tuple().exponent) > 10000:
        raise ValueError("Invalid or oversized scoring value")
    return format(value, "f")


def entry_settings(kind, root, attrs):
    # The first scoring condition tests the answer. Later ones repeat the
    # comparisons for feedback and cap the score with another numeric bound.
    processing = required(root, "responseProcessing")
    test = required(required(processing, "responseCondition"), "responseIf")
    if kind == "numeric":
        if root.find(qti("responseDeclaration") + "[@identifier='HINTREQUEST']") is not None:
            attrs["scoring"] = "per-field"
            conditions = processing.findall(qti("responseCondition"))
            if len(conditions) < 2:
                raise ValueError("Missing numeric scoring condition")
            test = required(conditions[1], "responseIf")
        bounds = required(test, "and")
        lower = number(required(required(bounds, "gte"), "baseValue").text or "")
        upper = number(required(required(bounds, "lte"), "baseValue").text or "")
        if lower == upper:
            attrs["answer"] = lower
        else:
            attrs.update({"answer-min": lower, "answer-max": upper})
        return

    # correctResponse lists only the first accepted text answer.
    matches = list(test.iter(qti("stringMatch")))
    if not matches or len({match.get("caseSensitive") for match in matches}) != 1:
        raise ValueError("Expected text answers with a common case setting")
    ignored = {match.get(native("ignoredCharacters")) for match in matches}
    if ignored == {" "}:
        attrs["ignore-spaces"] = "true"
    elif ignored != {None}:
        raise ValueError("Unsupported ignored characters in text answers")
    answers = [required(match, "baseValue").text or "" for match in matches]
    if len(answers) == 1:
        attrs["answer"] = answers[0]
    elif any("|" in answer for answer in answers):
        raise ValueError("Cannot represent a literal | in a list of text answers")
    else:
        attrs["answers"] = "|".join(answers)
    if matches[0].get("caseSensitive") == "true":
        attrs["case-sensitive"] = "true"


def choice_settings(control, decl, attrs):
    keys = {value.text for value in required(decl, "correctResponse").findall(qti("value"))}
    choices = {option.attrib["identifier"]: option for option in control.findall(qti("simpleChoice"))}
    if not keys or not keys <= choices.keys():
        raise ValueError("Missing or unknown correct choice")
    if control.get(native("variant")) == "true_false":
        if len(keys) != 1:
            raise ValueError("Expected one correct True/False choice")
        key, = keys
        attrs["answer"] = (key if key in ("True", "False") else choices[key].text or "").strip().lower()
        return "true-false", keys
    if decl.get("cardinality") == "single":
        if control.get("shuffle") == "true":
            attrs["shuffle"] = "true"
        return "multiple-choice", keys

    limit = control.attrib["maxChoices"]
    mapping = decl.find(qti("mapping"))
    if limit != "0" or mapping is not None:
        attrs["max-selections"] = limit if limit != "0" else "unlimited"
    if mapping is not None:
        # configure_choices scales every weight by the number of correct
        # options. Restore the per-wrong-answer deduction without rounding.
        wrong = {row.attrib["mappedValue"] for row in mapping.findall(qti("mapEntry"))
                 if row.attrib["mapKey"] not in keys}
        if len(wrong) > 1:
            raise ValueError("Different deductions per choice are unsupported")
        attrs["scoring"] = "per-true"
        if wrong:
            weight = Decimal(number(wrong.pop()))
            with localcontext() as ctx:
                ctx.prec = max(ctx.prec, len(weight.as_tuple().digits) + len(str(len(keys))))
                attrs["wrong"] = number(weight / len(keys))
    return "multiple-response", keys


def read_item(root, body=None):
    """Return kind, heading attributes and keyed choice IDs for the prompt writer.

    The importer compares the full scoring tree after re-exporting the Markdown.
    """
    if root.tag != qti("assessmentItem"):
        raise ValueError("Expected a QTI 2.2 assessmentItem")
    if body is None:
        body = required(root, "itemBody")
    controls = [node for node in body.iter() if tag(node).endswith("Interaction")]
    object_type = root.get(native("objectType"))
    if not controls and object_type == OBJECT_TYPES["document"]:
        return "document", {}, set()
    if len(controls) != 1:
        raise ValueError(f"Expected one response interaction, found {len(controls)}")
    control = controls[0]
    decl = required(root, "responseDeclaration")
    if decl.attrib["identifier"] != control.attrib["responseIdentifier"]:
        raise ValueError("Response declaration does not match the interaction")
    if object_type == OBJECT_TYPES["acknowledgement"] and control.tag == qti("choiceInteraction"):
        return "acknowledgement", {}, set()

    maximum = item_points(root)
    # Keep the native spelling of the per-answer weight (often 1 with a 1.0 cap).
    each = root.find(qti("templateDeclaration") + "[@identifier='SCORE_EACH_CORRECT']/" + qti("defaultValue"))
    if each is not None:
        weight = each.findtext(qti("value"), each.text)
        if weight and weight.strip() and Decimal(weight) == maximum:
            maximum = Decimal(weight)
    attrs = {"points": number(maximum)}
    keys = set()
    if control.tag == qti("textEntryInteraction"):
        kind = "numeric" if control.get(native("type")) == "numeric" else "text-entry"
        entry_settings(kind, root, attrs)
        if "expectedLength" in control.attrib:
            attrs["input-width"] = control.attrib["expectedLength"]
    elif control.tag == qti("extendedTextInteraction"):
        if control.get(native("variant")) == "code":
            kind = "code"
        else:
            kind = "short-text" if control.get("usePlainText") == "true" else "essay"
            attrs["input-height"] = control.attrib["initialNumberOfLines"]
    elif control.tag == qti("choiceInteraction"):
        kind, keys = choice_settings(control, decl, attrs)
    else:
        raise ValueError(f"Unsupported interaction: {tag(control)}")
    return kind, attrs, keys
