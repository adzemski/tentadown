"""Shared command runner, tiny test image and QTI scoring evaluator."""
import base64
from decimal import Decimal
import subprocess
import sys


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGP4DwABAQEAsTj2FAAAAABJRU5ErkJggg=="
)
QTI = "{http://www.imsglobal.org/xsd/imsqti_v2p2}"
INSPERA = "{http://www.inspera.no/qti}"


def run_cli(*args, answers=""):
    """Run the same module entry point on the interpreter running the tests."""
    return subprocess.run(
        [sys.executable, "-m", "tentadown", *map(str, args)],
        input=answers, capture_output=True, encoding="utf-8",
    )


def score_response(item, selection):
    """Evaluate the generated QTI scoring rules for choices and text entry."""
    response = item.find(QTI + "responseDeclaration")
    response_id = response.attrib["identifier"]
    keys = [node.text for node in response.findall(QTI + "correctResponse/" + QTI + "value")]
    if response.attrib["cardinality"] == "multiple":
        key = frozenset(keys)
        selection = frozenset(selection) if selection else None
    else:
        key, = keys
    variables = {response_id: selection, "HINTREQUEST": None}
    for decl in list(item.findall(QTI + "outcomeDeclaration")) + list(item.findall(QTI + "templateDeclaration")):
        value = (decl.findtext(QTI + "defaultValue/" + QTI + "value")
                 or decl.findtext(QTI + "defaultValue") or None)
        if decl.get("baseType") == "float" and value is not None:
            value = Decimal(value)
        variables[decl.attrib["identifier"]] = value

    def evaluate(node):
        name = node.tag.removeprefix(QTI)
        if name == "baseValue":
            return Decimal(node.text) if node.get("baseType") == "float" else node.text
        if name == "variable":
            return variables[node.attrib["identifier"]]
        if name == "correct":
            assert node.attrib["identifier"] == response_id
            return key
        if name == "match":
            return evaluate(node[0]) == evaluate(node[1])
        if name == "not":
            return not evaluate(node[0])
        if name == "member":
            value, answers = map(evaluate, node)
            return value == answers if isinstance(answers, str) else value in answers
        if name == "stringMatch":
            left, right = (evaluate(arg) for arg in node)
            if left is None or right is None:
                return None
            for char in node.get(INSPERA + "ignoredCharacters", ""):
                left, right = left.replace(char, ""), right.replace(char, "")
            if node.attrib["caseSensitive"] == "false":
                left, right = left.casefold(), right.casefold()
            assert node.get("substring", "false") == "false"
            return left == right
        if name == "or":
            return any(evaluate(child) for child in node)
        if name == "and":
            return all(evaluate(child) for child in node)
        if name == "isNull":
            return evaluate(node[0]) is None
        if name == "gt":
            return evaluate(node[0]) > evaluate(node[1])
        if name in ("gte", "lte"):
            left, right = map(evaluate, node)
            if left is None or right is None:
                return None
            return left >= right if name == "gte" else left <= right
        if name == "sum":
            return sum(evaluate(child) for child in node)
        if name == "divide":
            return evaluate(node[0]) / evaluate(node[1])
        if name == "mapResponse":
            assert node.attrib["identifier"] == response_id
            if selection is None:
                return None
            mapping = response.find(QTI + "mapping")
            default = Decimal(mapping.attrib["defaultValue"])
            assert response.get("baseType") == "identifier"
            entries = {e.attrib["mapKey"]: Decimal(e.attrib["mappedValue"]) for e in mapping}
            chosen = [selection] if isinstance(selection, str) else selection
            mapped = sum(entries.get(identifier, default) for identifier in chosen)
            if "lowerBound" in mapping.attrib:
                mapped = max(mapped, Decimal(mapping.attrib["lowerBound"]))
            if "upperBound" in mapping.attrib:
                mapped = min(mapped, Decimal(mapping.attrib["upperBound"]))
            return mapped
        raise AssertionError(f"Unexpected QTI expression {name}")

    for condition in item.find(QTI + "responseProcessing"):
        assert condition.tag == QTI + "responseCondition"
        for branch in condition:
            if branch.tag == QTI + "responseElse":
                assignments = list(branch)
            else:
                assert branch.tag in (QTI + "responseIf", QTI + "responseElseIf")
                if not evaluate(branch[0]):
                    continue
                assignments = list(branch)[1:]
            for setter in assignments:
                assert setter.tag == QTI + "setOutcomeValue"
                variables[setter.attrib["identifier"]] = evaluate(setter[0])
            break
    return Decimal(variables["SCORE"]), variables["FEEDBACK"]
