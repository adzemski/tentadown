"""Check candidate controls and execute the scoring rules written to the QTI ZIP."""
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile


SCRIPTS = Path(__file__).resolve().parent
QTI = "{http://www.imsglobal.org/xsd/imsqti_v2p2}"
INSPERA = "{http://www.inspera.no/qti}"


def run_script(name, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)],
                          capture_output=True, text=True)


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
    variables = {response_id: selection}
    for decl in list(item.findall(QTI + "outcomeDeclaration")) + list(item.findall(QTI + "templateDeclaration")):
        value = decl.findtext(QTI + "defaultValue/" + QTI + "value") or None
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
        if name == "gte":
            return evaluate(node[0]) >= evaluate(node[1])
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
            mapped = sum(entries.get(identifier, default) for identifier in selection)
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


class TrueFalseTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "exam.md"
        self.output = self.source.with_suffix(".zip")

    def write_exam(self, items, total):
        self.source.write_text(f"---\ntitle: Pilot\ntotal-points: {total}\n---\n\n# Part\n\n{items}\n",
                               encoding="utf-8")

    def test_scored_controls_and_points_in_generated_package(self):
        self.write_exam(
            '## First {#first .true-false points="2.5" answer="TRUE"}\n\nOne plus one equals two.\n\n'
            '## Second {#second .true-false points="3" answer="false"}\n\nZero equals one.\n\n'
            '{{answer}}\n\nThis hint follows the response.\n\n'
            '## Rules {#rules .acknowledgement}\n\n[I have read the rules.]{.confirm}', 5.5)
        report = run_script("exam_points.py", "questions", self.source)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual([(r["id"], r["points"]) for r in json.loads(report.stdout)],
                         [("first", "2.5"), ("second", "3"), ("rules", "0")])
        built = run_script("build_exam.py", self.source, "-o", self.output)
        self.assertEqual(built.returncode, 0, built.stderr)
        with ZipFile(self.output) as z:
            assessment = ET.fromstring(z.read("assessment.xml"))
            items = [ET.fromstring(z.read(ref.attrib["href"]))
                     for ref in assessment.iter(QTI + "assessmentItemRef")]
        self.assertEqual([i.attrib["title"] for i in items], ["First", "Second", "Rules"])
        for item, key, points in zip(items[:2], ("True", "False"), (Decimal("2.5"), Decimal("3"))):
            with self.subTest(key=key):
                body = item.find(QTI + "itemBody")
                [control] = body.findall(QTI + "choiceInteraction")
                self.assertEqual(control.get(INSPERA + "variant"), "true_false")
                self.assertEqual(control.get("maxChoices"), "1")
                self.assertEqual(control.get("shuffle"), "false")
                decl = item.find(QTI + "responseDeclaration")
                self.assertEqual(decl.get("identifier"), control.get("responseIdentifier"))
                self.assertEqual((decl.get("baseType"), decl.get("cardinality")), ("identifier", "single"))
                choices = {choice.text.strip(): choice.attrib["identifier"]
                           for choice in control.findall(QTI + "simpleChoice")}
                self.assertEqual(list(choices), ["True", "False"])
                self.assertEqual(len(set(choices.values())), 2)
                self.assertEqual(decl.findtext(QTI + "correctResponse/" + QTI + "value"), choices[key])
                for label, identifier in choices.items():
                    expected = (points, "feedback_correct") if label == key else (0, "feedback_wrong")
                    self.assertEqual(score_response(item, identifier), expected)
                self.assertEqual(score_response(item, None), (0, "feedback_unanswered"))
                index = list(body).index(control)
                following = "".join("".join(e.itertext()) for e in list(body)[index + 1:]).strip()
                self.assertEqual(following, "" if key == "True" else "This hint follows the response.")
        ack = items[-1]
        self.assertIsNone(ack.find(f".//{QTI}correctResponse"))
        self.assertEqual([c.text.strip() for c in ack.iter(QTI + "simpleChoice")], ["Yes", "No"])

    def test_invalid_keys_and_field_placement(self):
        for attrs, prompt in [("", "Decide."), ('answer="maybe"', "Decide."),
                              ('answer="yes"', "Decide."), ('answer="true"', "Here {{answer}} now."),
                              ('answer="false"', "{{answer}}\n\n{{answer}}")]:
            with self.subTest(attrs=attrs, prompt=prompt):
                self.write_exam(f'## Decide {{#statement .true-false points="1" {attrs}}}\n\n{prompt}', 1)
                result = run_script("build_exam.py", self.source, "-o", self.output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("statement", result.stderr)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
