from __future__ import annotations

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import ext5_server_extra_l3 as ext5
import w5_02_rule_group_dict as rules
import w5_03_league_changes_dict as changes
import w5_04_rebuild_league_hub as hub


class OfflineBehaviorTests(unittest.TestCase):
    def test_ext5_synthetic_golden_roundtrips_and_mutations(self):
        result = ext5.run_offline_checks()
        self.assertIn("not real-game validation", result["validation_scope"])
        self.assertEqual(len(result["members"]), 5)
        for key, member in result["members"].items():
            self.assertEqual((member["size"], member["payload_sha256"]),
                             ext5.SYNTHETIC_BASELINE[key])
            self.assertEqual(member["diff"], 0)
            self.assertEqual(member["payload_sha256"], member["rebuilt_sha256"])
        self.assertEqual(len(result["stage2"]), 3)
        self.assertTrue(all(row["status"] == "passed" for row in result["stage2"].values()))
        self.assertEqual(len(result["samples"]), 16)
        self.assertTrue(all(row["reference_match"] for row in result["samples"]))
        self.assertEqual(set(result["samples"][0]["poly_tags"]),
                         set(ext5._POLY_KIND_TO_TAG.values()))

    def test_rule_metadata_selftest_and_search(self):
        rules.selftest(verbose=False)
        data = rules.load_dictionary()
        matches = rules.search_dictionary(data, "promotion_places", limit=5)
        self.assertTrue(matches)
        self.assertEqual(matches[0]["code"], "promotion_places")
        self.assertEqual(matches[0]["root_group_id"], "bslf")

    def test_league_metadata_selftest_and_xml_generation(self):
        changes.selftest()
        self.assertEqual(changes.code_to_u32("ccti"), 1667462249)
        self.assertEqual(changes.u32_to_code(1667462249), "ccti")
        self.assertEqual(changes.s32(0xFFFFFFFF), -1)
        xml = changes.row_xml([
            (b"prty".hex(), (2, b"ccti"[::-1].hex())),
            (b"nwvl".hex(), (1, (7).to_bytes(4, "little").hex())),
        ])
        self.assertEqual(xml, '<record><flags id="property" value="ccti"/>'
                              '<integer id="new_value" value="7"/></record>')
        hard = changes.hard_enum_audit(offline=True)
        self.assertEqual(hard["enums_total"], 15)
        self.assertTrue(all(row["runtime_frida_hook"]["site_va"] for row in hard["rows"]))

    def test_hub_builds_and_queries_temporary_synthetic_warehouse(self):
        original = (hub.d.OUT, hub.d.DB_PATH, hub.d.SRC_WH, hub.d.W5_01)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(hub.selftest(), 0)
        self.assertIn("synthetic offline fixture", output.getvalue())
        self.assertEqual(original, (hub.d.OUT, hub.d.DB_PATH, hub.d.SRC_WH, hub.d.W5_01))


class OfflineCliTests(unittest.TestCase):
    SCRIPTS = (
        "ext5_server_extra_l3.py",
        "w4_06_xml_validator.py",
        "w5_02_rule_group_dict.py",
        "w5_03_league_changes_dict.py",
        "w5_04_rebuild_league_hub.py",
        "w6_01_db_evolution.py",
        "w6_02_ltc_codec.py",
        "w6_03_localization_tokens.py",
        "w7_01_db2700_reader.py",
    )

    def clean_env(self, work: Path) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if not key.startswith("FM27_")}
        env["FM27_WORK_DIR"] = str(work)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    def test_help_is_dependency_free(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in self.SCRIPTS:
                with self.subTest(script=name):
                    result = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / name), "--help"],
                        cwd=work, env=self.clean_env(work), capture_output=True, text=True,
                        timeout=60,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("usage:", result.stdout.lower())

    def test_all_selftests_run_without_byog_or_scratch_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in self.SCRIPTS:
                with self.subTest(script=name):
                    result = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / name), "--selftest"],
                        cwd=work, env=self.clean_env(work), capture_output=True, text=True,
                        timeout=60,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
