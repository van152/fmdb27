from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import rebuild_schemas
import schema_loader


class SchemaLoaderTests(unittest.TestCase):
    def test_split_rule_module_reconstructs_all_chunks(self):
        data = schema_loader.load_module("w5_02_rule_group_dictionary")
        self.assertEqual(data["coverage"]["field_declarations"], 4723)
        self.assertEqual(len(data["fields"]), 4723)
        self.assertEqual(len(data["fm27_new_fields"]), 169)
        self.assertEqual(data["coverage"]["xml_file_count"], len(data["xml_files"]))
        for code, positions in data["field_index"].items():
            self.assertTrue(positions)
            for position in positions:
                self.assertEqual(data["fields"][position]["property_id"], code)
        self.assertEqual(data, schema_loader.load_module("w5_02_rule_group_dictionary"))

    def test_sanitized_identifiers_are_derived_without_guessing(self):
        data = schema_loader.load_module("w5_02_rule_group_dictionary")
        codes = schema_loader.new_field_codes(data)
        self.assertGreaterEqual(len(codes), 100)
        self.assertTrue(codes <= set(data["field_index"]))
        self.assertEqual(schema_loader.field_code(data["fields"][0]),
                         data["fields"][0]["property_id"])
        league = schema_loader.load_module("w5_03_league_db_changes_dictionary.json")
        self.assertEqual(league["field_count_total"], 1918)
        self.assertEqual(league["property_index"]["ccti"]["u32"], 1667462249)

    def test_rebuild_writes_reports_identical_to_loaded_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "rebuilt"
            written = rebuild_schemas.rebuild(output)
            self.assertEqual(len(written), 3)
            for path in written:
                manifest = schema_loader.schema_path(path.stem) / "manifest.json"
                if manifest.exists():
                    expected = rebuild_schemas.load_report(path.stem)
                else:
                    expected = schema_loader.load_module(path.name)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), expected)

    def test_report_loader_preserves_array_chunk_and_table_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root / "sample"
            module.mkdir()
            (module / "manifest.json").write_text(json.dumps({
                "metadata": {"schema_id": "sample"},
                "metadata_parts": [
                    {"key": "items", "file": "a.json", "array_chunk": 0},
                    {"key": "items", "file": "b.json", "array_chunk": 1},
                ],
                "table_kind": "array",
                "parts": [{"file": "t1.json"}, {"file": "t2.json"}],
            }), encoding="utf-8")
            for name, value in (("a.json", [1]), ("b.json", [2]),
                                ("t1.json", {"id": 1}), ("t2.json", {"id": 2})):
                (module / name).write_text(json.dumps(value), encoding="utf-8")
            self.assertEqual(rebuild_schemas.load_report("sample", root), {
                "schema_id": "sample", "items": [1, 2],
                "tables": [{"id": 1}, {"id": 2}],
            })

    def test_missing_manifest_part_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root / "broken"
            module.mkdir()
            (module / "manifest.json").write_text(json.dumps({
                "metadata": {}, "metadata_parts": [
                    {"key": "items", "file": "missing.json", "array_chunk": 0},
                ], "table_kind": "none", "parts": [],
            }), encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                rebuild_schemas.load_report("broken", root)


if __name__ == "__main__":
    unittest.main()
