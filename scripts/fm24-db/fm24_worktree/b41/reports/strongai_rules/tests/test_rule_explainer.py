from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK))
import rule_explainer as ex

BASE = Path(r"D:\tmp\fm24")
ENG = BASE / "resources_modding" / "comp editor" / "comp editor" / "basic comps" / "eng.xml"
PREM = BASE / "reports" / "editor_gen" / "preset_specs" / "output" / "comp_eng_prem_1435.xml"
FA = BASE / "reports" / "editor_gen" / "preset_specs" / "output" / "comp_eng_fa_cup_1436.xml"
EURO = BASE / "reports" / "editor_gen" / "preset_specs" / "output" / "comp_eur_champions_cup_2024_1442.xml"
SPEC = BASE / "reports" / "editor_gen" / "preset_specs" / "comp_eng_prem_1435.spec.json"


def synthetic_xml(rule_group: str, fields: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<record><record id="rule_group"><integer id="nation" value="1"/>
{rule_group}
{fields}
</record></record>"""


class CoreTests(unittest.TestCase):
    def test_boolean_false_and_zero_kept(self) -> None:
        self.assertIs(ex.read_value("boolean", "false"), False)
        self.assertIs(ex.read_value("boolean", "true"), True)
        self.assertEqual(ex.read_value("integer", "0"), 0)
        self.assertEqual(ex.read_value("integer", "-1"), -1)
        self.assertEqual(ex.read_value("string", "0"), "0")
        self.assertEqual(ex.shown(False), "false")
        self.assertIsNone(ex.as_int(True))
        self.assertEqual(ex.as_int("-1"), -1)

    def test_date_attribute_object(self) -> None:
        node = ex.from_xml(ex.ET.fromstring(
            '<date id="start_date" day="12" month="8" year="2023" time="1500"/>'))
        self.assertEqual(node.value["day"], 12)
        self.assertEqual(ex.describe_date(node), "2023-8-12")

    def test_paths_include_list_index(self) -> None:
        root = ex.from_xml(ex.ET.fromstring(
            '<record><list id="stages"><record><integer id="index" value="0"/>'
            '</record><record><integer id="index" value="1"/></record></list></record>'))
        ex.assign_paths(root)
        self.assertEqual(root.items("stages")[1].get("index").path, "/stages[1]/index")

    def test_provider_is_not_fabricated(self) -> None:
        node = ex.from_spec_node({"tag": "integer", "id": "DBID", "generate_id": "competition_dbid"})
        self.assertEqual(node.value, {"unresolved_provider": "competition_dbid"})
        self.assertIn("待 ID-provider", ex.shown(node.value))

    def test_dependencies_are_three_valued(self) -> None:
        node = ex.Node("record", children=[ex.Node("string", "type", "league")])
        d = ex.SchemaIndex.dependency_result
        self.assertTrue(d({"field": "type", "equals": "league"}, node))
        self.assertFalse(d({"field": "type", "equals": "cup"}, node))
        self.assertTrue(d({"field": "absent", "exists": "false"}, node))
        self.assertIsNone(d({"field": "absent", "equals": "yes"}, node))

    def test_rule_group_schema_present(self) -> None:
        catalog = ex.SchemaIndex(ex.DEFAULT_SCHEMA)
        self.assertTrue(catalog.ref("number_rounds", [ex.SCHEMA_BASIC_LEAGUE]))
        self.assertTrue(catalog.ref("number_rounds", [ex.SCHEMA_ADV_LEAGUE]))

    def test_sentinel_prevents_spurious_error(self) -> None:
        with tempfile.TemporaryDirectory(dir=WORK) as td:
            p = Path(td) / "sentinel.xml"
            p.write_text(synthetic_xml("""
<list id="required_teams"><record><integer id="competition" value="11"/>
<integer id="minimum_number_teams" value="22"/>
<integer id="maximum_number_teams" value="-1"/></record></list>""", """
<list id="league_comps"><record><integer id="competition" value="11"/>
<integer id="minimum_number_teams" value="22"/>
<integer id="maximum_number_teams" value="22"/>
<string id="type" value="league"/></record></list>
<list id="cup_comps"/>"""), encoding="utf-8")
            a = ex.analyze(p, None)
            self.assertEqual(a["stats"]["issue_counts"]["error"], 0)
            self.assertEqual(sum(x["code"] == "REQUIRED-TEAMS-SENTINEL" for x in a["issues"]), 1)

    def test_real_inverted_positive_bounds_error(self) -> None:
        with tempfile.TemporaryDirectory(dir=WORK) as td:
            p = Path(td) / "bad.xml"
            p.write_text(synthetic_xml(
                '<list id="required_teams"><record><integer id="competition" value="11"/>'
                '<integer id="minimum_number_teams" value="10"/>'
                '<integer id="maximum_number_teams" value="5"/></record></list>',
                '<list id="league_comps"/>'), encoding="utf-8")
            a = ex.analyze(p, None)
            self.assertTrue(any(x["code"] == "MIN-GT-MAX" and x["severity"] == "error"
                                for x in a["issues"]))

    def test_duplicate_stage_index(self) -> None:
        src = """<record><list id="files"><record><string id="file_type" value="comp"/>
        <list id="stages"><record><integer id="index" value="0"/></record>
        <record><integer id="index" value="0"/></record></list></record></list></record>"""
        with tempfile.TemporaryDirectory(dir=WORK) as td:
            p = Path(td) / "duplicate.xml"
            p.write_text(src, encoding="utf-8")
            a = ex.analyze(p, None)
            self.assertTrue(any(x["code"] == "DUPLICATE-STAGE-INDEX"
                                and x["severity"] == "review" for x in a["issues"]))
            self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_non_comp_record_skipped(self) -> None:
        src = """<record><list id="files"><record><string id="file_type" value="stad"/></record>
        <record><string id="file_type" value="comp"/><list id="stages"/></record>
        </list></record>"""
        with tempfile.TemporaryDirectory(dir=WORK) as td:
            p = Path(td) / "multi.xml"
            p.write_text(src, encoding="utf-8")
            a = ex.analyze(p, None)
            self.assertEqual(a["stats"]["advanced_records"], 1)

    def test_markdown_and_json_explain_source(self) -> None:
        a = ex.analyze(PREM)
        md = ex.render_markdown(a)
        self.assertIn("计算推导", md)
        self.assertIn("原字段", md)
        self.assertIn("静态", md)
        self.assertIn("schema", md.lower())
        self.assertEqual(a["sha256"], __import__("hashlib").sha256(PREM.read_bytes()).hexdigest())
        self.assertTrue(json.dumps(a, ensure_ascii=False))

    def test_unbounded_schema_variant_is_not_strict_violation(self) -> None:
        index = ex.SchemaIndex(None)
        index.by_source = {
            "test.xml": {"number_rounds": [
                {"field": "number_rounds", "min_value": "1", "max_value": "10",
                 "_record_id": "test", "_source": "test.xml"},
                {"field": "number_rounds", "_record_id": "test", "_source": "test.xml"},
            ]}
        }
        engine = ex.Explainer(index)
        obj = ex.Node("record", children=[ex.Node("integer", "number_rounds", 100)])
        ex.assign_paths(obj)
        engine.bounds(obj, ("number_rounds",), ["test.xml"])
        self.assertEqual(engine.issues, [])

    def test_global_glossary_says_ambiguous(self) -> None:
        catalog = ex.SchemaIndex(ex.DEFAULT_SCHEMA)
        self.assertGreater(len(catalog.global_candidates("number_rounds")), 1)
        self.assertEqual(catalog.global_candidates("nonexistent_field_xyz"), [])

    def test_output_guard(self) -> None:
        self.assertTrue(ex.output_in_workspace(WORK / "reports" / "example.json"))
        self.assertFalse(ex.output_in_workspace(BASE / "README.md"))

class ActualCorpusTests(unittest.TestCase):
    def test_engine_evidence_and_required_team_schema(self) -> None:
        a = ex.analyze(ENG)
        self.assertEqual(len(a["binary_evidence"]), 5)
        comps = a["entries"][0]["competitions"]
        facts = [f for c in comps for f in c["facts"]]
        backup = [f for f in facts if f["title"] == "备用球队数"]
        self.assertTrue(backup)
        self.assertTrue(any("LEAGUE-REQ-BACKUP" in f.get("binary_refs", []) for f in backup))
        self.assertTrue(any(any("advanced\\required teams.xml#rqtm.required_teams[]:backup_teams" in x
                                for x in f.get("schema_refs", [])) for f in backup))
        self.assertFalse(any(x["code"] == "LEAGUE-REQUIRED-TEAM-DIVERGENCE" for x in a["issues"]))

    def test_min_or_max_only_uses_endpoint_semantics(self) -> None:
        path = BASE / "resources_modding" / "comp editor" / "comp editor" / "basic comps" / "blr.xml"
        a = ex.analyze(path)
        comp = next(c for c in a["entries"][0]["competitions"]
                    if c.get("competition_dbid") == 7483354)
        fact = next(f for f in comp["facts"] if f["title"] == "国家级参赛人数约束")
        self.assertIn("只接受最小值 15 或最大值 16", fact["text"])
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_advanced_league_stage_has_binary_range_rule(self) -> None:
        a = ex.analyze(PREM)
        stage = a["entries"][0]["stages"][0]
        fact = next(f for f in stage["facts"] if f["title"] == "引擎场次范围校验")
        self.assertIn("REQ-STAGE-GAMES-RANGE", fact["binary_refs"])

    def test_ranking_level_engine_count_rule(self) -> None:
        a = ex.analyze(EURO)
        fact = next(f for f in a["entries"][0]["facts"] if f["title"] == "级别席位表")
        self.assertIn("REQ-TEAMS-RANKING", fact["binary_refs"])
        self.assertGreater(fact["text"].find("条席位/级别映射"), -1)

    def test_duplicate_stage_issue_has_binary_reference(self) -> None:
        path = SPEC.parent / "output" / "patch_demo_fa_cup_params.xml"
        a = ex.analyze(path)
        issue = next(x for x in a["issues"] if x["code"] == "DUPLICATE-STAGE-INDEX")
        self.assertIn("STAGE-DUP-INDEX", issue["binary_refs"])

    def test_england_basic_rules(self) -> None:
        a = ex.analyze(ENG)
        self.assertEqual(a["classification"], "basic_nation_rules")
        self.assertEqual(a["stats"]["nation"], 765)
        self.assertEqual(a["stats"]["required_teams"], 40)
        self.assertEqual(a["stats"]["league_comps"], 7)
        self.assertEqual(a["stats"]["cup_comps"], 11)
        self.assertEqual(a["stats"]["cup_rounds"], 36)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)
        self.assertEqual(len(a["entries"][0]["competitions"]), 18)
        self.assertTrue(a["entries"][0]["competitions"][0]["facts"][0]["evidence_paths"])

    def test_premier_league_advanced(self) -> None:
        a = ex.analyze(PREM)
        self.assertEqual(a["classification"], "advanced_competitions")
        self.assertEqual(a["stats"]["advanced_records"], 1)
        st = a["entries"][0]["stages"][0]
        self.assertEqual(st["type"], "league")
        self.assertEqual(st["theoretical_round_robin"]["matches_per_team"], 38)
        self.assertEqual(st["theoretical_round_robin"]["total_matches"], 380)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_fa_cup_11_rounds(self) -> None:
        a = ex.analyze(FA)
        st = a["entries"][0]["stages"][0]
        self.assertEqual(len(st["rounds"]), 11)
        self.assertEqual(st["rounds"][0]["summary"]["number_matches"], 80)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_champions_cup_keeps_multi_stage(self) -> None:
        a = ex.analyze(EURO)
        self.assertGreaterEqual(len(a["entries"][0]["stages"]), 2)
        self.assertEqual(a["stats"]["cup_rounds"], 14)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_spec_passthrough_explicit(self) -> None:
        a = ex.analyze(SPEC)
        self.assertEqual(a["input"]["input_kind"], "generator_spec")
        self.assertGreater(a["input"]["preset_passthrough"]["occurrences"], 0)
        self.assertTrue(any(x["code"] == "SPEC-PASSTHROUGH" for x in a["issues"]))
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)

    def test_generator_patch_ops(self) -> None:
        path = SPEC.with_name("patch_demo_fa_cup_params.spec.json")
        a = ex.analyze(path)
        self.assertEqual(a["classification"], "patch_operations")
        self.assertEqual(a["stats"]["patch_operations"], 1)
        self.assertEqual(a["stats"]["patch_field_assignments"], 5)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)
        self.assertIn("/operations[0]/set/year",
                      [p for op in a["entries"][0]["operations"]
                       for fact in op["facts"] for p in fact["evidence_paths"]])

    def test_existing_user_stage_index_reuse_is_review(self) -> None:
        path = SPEC.parent / "output" / "patch_demo_fa_cup_params.xml"
        a = ex.analyze(path)
        self.assertEqual(a["stats"]["issue_counts"]["error"], 0)
        self.assertEqual(sum(x["code"] == "DUPLICATE-STAGE-INDEX"
                             for x in a["issues"]), 3)

    def test_spec_xml_semantic_parity(self) -> None:
        a = ex.analyze(PREM)
        b = ex.analyze(SPEC)
        st_a = a["entries"][0]["stages"][0]
        st_b = b["entries"][0]["stages"][0]
        self.assertEqual(st_a["type"], st_b["type"])
        self.assertEqual(st_a["index"], st_b["index"])
        self.assertEqual(st_a["theoretical_round_robin"], st_b["theoretical_round_robin"])

if __name__ == "__main__":
    unittest.main()

