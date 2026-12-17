"""Check QTI comparison of literal text-entry answers and their scores."""
from decimal import Decimal
import unittest
from unittest.mock import Mock
from xml.etree import ElementTree as ET

from tentadown.compare import QTI, item_signature, scoring_tree


class TextEntryComparisonTest(unittest.TestCase):
    def test_native_single_field_score_with_optional_override(self):
        # Native Text Entry can leave SCORE_ALL_CORRECT blank and specify the cap instead.
        root = ET.fromstring("""
            <assessmentItem xmlns="http://www.imsglobal.org/xsd/imsqti_v2p2"
                xmlns:inspera="http://www.inspera.no/qti"
                inspera:objectType="content_question_qti2_text_entry">
              <templateDeclaration identifier="SCORE_ALL_CORRECT">
                <defaultValue><value/></defaultValue>
              </templateDeclaration>
              <itemBody><textEntryInteraction responseIdentifier="R"/></itemBody>
              <responseProcessing>
                <responseCondition inspera:type="max_score_upper_bound">
                  <responseIf>
                    <setOutcomeValue identifier="SCORE"><baseValue baseType="float">1</baseValue></setOutcomeValue>
                  </responseIf>
                </responseCondition>
              </responseProcessing>
            </assessmentItem>""")
        package = Mock()
        package.xml.return_value = root
        self.assertEqual(item_signature(package, "item.xml")[1], Decimal(1))
        override = root.find(f"{QTI}templateDeclaration[@identifier='SCORE_ALL_CORRECT']")
        override.find(f"{QTI}defaultValue/{QTI}value").text = "0.5"
        self.assertEqual(item_signature(package, "item.xml")[1], Decimal("0.5"))
        root.remove(override)
        self.assertEqual(item_signature(package, "item.xml")[1], Decimal(1))
        ET.SubElement(root.find(QTI + "itemBody"), QTI + "textEntryInteraction", responseIdentifier="R2")
        self.assertEqual(item_signature(package, "item.xml")[1], Decimal(0))

    def test_declared_and_scored_strings_are_literal(self):
        for xml in (
            '<responseDeclaration baseType="string"><correctResponse><value>{}</value>'
            '</correctResponse></responseDeclaration>',
            '<stringMatch caseSensitive="true"><variable identifier="RESPONSE"/>'
            '<baseValue baseType="string">{}</baseValue></stringMatch>',
        ):
            for first, second in (("001", "1"), ("first  stage", "first stage"),
                                  ("OLS", "ols"), (" a ", "a")):
                with self.subTest(xml=xml, first=first, second=second):
                    self.assertNotEqual(scoring_tree(ET.fromstring(xml.format(first)), {}),
                                        scoring_tree(ET.fromstring(xml.format(second)), {}))

    def test_string_map_keys_are_independent_of_choice_ids(self):
        xml = ('<responseDeclaration baseType="string"><mapping>'
               '<mapEntry mapKey="OLS" mappedValue="2"/></mapping></responseDeclaration>')
        root = ET.fromstring(xml)
        self.assertEqual(scoring_tree(root, {"OLS": "CHOICE-1"}), scoring_tree(root, {}))
        root.find("mapping/mapEntry").set("mapKey", "CHOICE-1")
        self.assertNotEqual(scoring_tree(ET.fromstring(xml), {"OLS": "CHOICE-1"}),
                            scoring_tree(root, {}))

    def test_numeric_values_still_compare_as_numbers(self):
        xml = '<baseValue baseType="float">{}</baseValue>'
        self.assertEqual(scoring_tree(ET.fromstring(xml.format("1.00")), {}),
                         scoring_tree(ET.fromstring(xml.format("1")), {}))


if __name__ == "__main__":
    unittest.main()
