from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import w6_01_db_evolution as evolution
import w6_02_ltc_codec as ltc
import w6_03_localization_tokens as tokens
import w7_01_db2700_reader as db2700


class FormatResearchTests(unittest.TestCase):
    def test_database_evolution_synthetic_matrix_and_scan(self):
        result = evolution.run_offline_checks()
        self.assertEqual(result["families"], ["FMF", "SUMMARY", "TAD", "TADC", "ZSTD1"])
        self.assertEqual(result["validation_scope"], "synthetic offline fixture")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            output = root / "output"
            evolution._fixture_tree(source)
            scan = evolution.scan_tree(source, ("2600", "2700"), output)
            self.assertEqual(scan["dat_files"], 7)
            matrix_text = (output / "matrix.json").read_text(encoding="utf-8")
            transitions_text = (output / "transitions.json").read_text(encoding="utf-8")
            self.assertNotIn(str(source), matrix_text)
            self.assertNotIn('"db_root"', matrix_text)
            transitions = json.loads(transitions_text)["transitions"][0]
            self.assertEqual(transitions["family_changes"]["pl_hist_id.dat"], ["TAD", "TADC"])

    def test_database_scan_refuses_output_inside_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evolution._fixture_tree(root)
            with self.assertRaises(evolution.ScannerError):
                evolution.scan_tree(root, ("2600", "2700"), root / "out")

    def test_localization_codec_synthetic_roundtrips(self):
        result = ltc.run_offline_checks()
        self.assertEqual(result["entries"], 4)
        self.assertEqual(result["strings"], 6)
        self.assertEqual(result["zstd_frames"], 2)
        self.assertEqual(result["validation_scope"], "synthetic offline fixture")

    def test_localization_token_classifier_fail_closed(self):
        result = tokens.run_offline_checks()
        self.assertEqual(result["entity_tokens"], 2)
        self.assertEqual(result["brace_tokens"], 2)
        self.assertEqual(result["angle_tokens"], 2)
        with self.assertRaises(tokens.TokenError):
            tokens.parse_entity_token("not-an-entity-token")

    def test_db2700_reader_synthetic_structure_and_fail_closed(self):
        result = db2700.run_offline_checks()
        self.assertEqual(result["ordinal_rows"], 2)
        self.assertEqual(result["language_rows"], 2)
        self.assertEqual(result["validation_scope"], "synthetic offline fixture")
        with self.assertRaises(db2700.DB2700Error):
            db2700.inspect_history_offsets([0, 44, 44, 90], 44)
        with self.assertRaises(db2700.DB2700Error):
            db2700.inspect_history_index(b"short", "synthetic")

    def test_db2700_known_inspection_requires_complete_file_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            reader = db2700.DB2700Reader(Path(tmp))
            with self.assertRaises(db2700.DB2700Error):
                reader.inspect_known()


if __name__ == "__main__":
    unittest.main()
