"""Check that absolute tolerances use the existing inclusive QTI scoring range."""
import unittest
from xml.etree import ElementTree as ET

from tentadown.qti_items import build_item, numeric_limits, qti


class NumericToleranceTest(unittest.TestCase):
    def test_same_item_as_explicit_bounds(self):
        body = ET.Element(qti("itemBody"))
        ET.SubElement(ET.SubElement(body, qti("p")), "answer-slot")

        def item(**answer_settings):
            return build_item("se", "Standard error", "numeric", {"points": "4", **answer_settings},
                              body, "en-US")

        self.assertEqual(item(answer="0.00056", tolerance="0.00002"),
                         item(min="0.00054", max="0.00058"))
        self.assertEqual(item(min="0.00054", max="0.00058", width="10"),
                         item(**{"answer-min": "0.00054", "answer-max": "0.00058", "input-width": "10"}))
        self.assertEqual(item(answer="380", tolerance="0"), item(answer="380"))

    def test_negative_answer_and_decimal_precision(self):
        self.assertEqual(numeric_limits({"min": "-0.3", "max": "0.1"}), ("-0.3", "0.1"))
        self.assertEqual(numeric_limits({"answer": "-0.1", "tolerance": "0.2"}), ("-0.3", "0.1"))
        self.assertEqual(numeric_limits({"answer": "1", "tolerance": "1e-30"}),
                         ("0." + "9" * 30, "1." + "0" * 29 + "1"))

    def test_invalid_tolerances_and_bounds(self):
        for attrs in ({"answer": "1", "tolerance": "-1"}, {"answer": "1", "tolerance": "NaN"},
                      {"answer": "1", "tolerance": "Inf"}, {"tolerance": "0.5"},
                      {"answer": "1", "tolerance": "0.5", "min": "0"},
                      {"answer": "1", "tolerance": "0.5", "answer-min": "0"},
                      {"answer-min": "2", "answer-max": "1"}):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                numeric_limits(attrs)

    def test_conflicting_attribute_names(self):
        for kind, old, new in (("numeric", "min", "answer-min"), ("numeric", "max", "answer-max"),
                               ("text-entry", "width", "input-width"), ("essay", "lines", "input-height")):
            with self.subTest(kind=kind, old=old), self.assertRaisesRegex(ValueError, f"{new} and {old}"):
                build_item("q1", "Question", kind, {"points": "1", old: "2", new: "3"},
                           ET.Element(qti("itemBody")), "en-US")
