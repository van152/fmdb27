from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "w4_06_xml_validator.py"
SPEC = importlib.util.spec_from_file_location("w4_06_xml_validator", MODULE_PATH)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

VALID_XML = b"""<record><record id="rule_group">
<integer id="nation" value="1"/>
<list id="league_comps"><record>
<integer id="competition" value="2"/>
<integer id="number_rounds" value="3"/>
<record id="match_days"><string id="day_of_week" value="sat"/><integer id="time" value="1500"/></record>
</record></list></record></record>"""


class XmlValidatorTests(unittest.TestCase):
    def test_valid_official_style_xml_passes(self):
        result = validator.validate_document(validator.parse_xml(VALID_XML))
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["stats"]["fields"], 5)

    def test_wrong_type_is_rejected(self):
        xml = VALID_XML.replace(b'<integer id="nation" value="1"/>', b'<string id="nation" value="1"/>')
        result = validator.validate_document(validator.parse_xml(xml))
        self.assertFalse(result["ok"])
        self.assertIn("type", result["errors"][0]["message"])

    def test_unknown_field_is_rejected(self):
        xml = VALID_XML.replace(b'<integer id="nation" value="1"/>', b'<integer id="invented" value="1"/>')
        result = validator.validate_document(validator.parse_xml(xml))
        self.assertFalse(result["ok"])
        self.assertIn("unknown field", result["errors"][0]["message"])

    def test_invalid_integer_is_rejected(self):
        xml = VALID_XML.replace(b'value="3"', b'value="three"')
        result = validator.validate_document(validator.parse_xml(xml))
        self.assertFalse(result["ok"])
        self.assertIn("integer", result["errors"][0]["message"])

    def test_coverage_separates_structure_semantics_and_native_evidence(self):
        manifest = {"workflow": "test", "required": ["nation", "league_comps/[]/number_rounds", "missing"],
                    "native_evidence": {"nation": "synthetic-test-only"}}
        result = validator.coverage(validator.parse_xml(VALID_XML), manifest)
        self.assertEqual(result["present"], 2)
        self.assertEqual(result["semantic_candidates"], 2)
        self.assertEqual(result["native_evidence"], 1)
        self.assertEqual(result["rows"][0]["status"], "native_recorded")

    def test_external_entity_is_rejected(self):
        xml = b'<!DOCTYPE record [<!ENTITY leak SYSTEM "file:///does-not-exist">]><record><string id="description" value="&leak;"/></record>'
        with self.assertRaises(validator.ET.XMLSyntaxError):
            validator.parse_xml(xml)

    def test_cli_selftest_passes(self):
        validator.selftest()


if __name__ == "__main__":
    unittest.main()
