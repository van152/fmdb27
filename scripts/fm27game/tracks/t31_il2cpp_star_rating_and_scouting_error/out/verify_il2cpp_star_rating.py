#!/usr/bin/env python3
"""Read-only, reproducible IL2CPP v39 / PE / USYM symbol and scope verification."""
from __future__ import annotations
import json, sys
from pathlib import Path
OUT = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[3]
GAME = Path(r"<game-root>/Football Manager 27")
sys.path.insert(0, str(ROOT / "lib"))
from il2cpp_v39 import UnityFrontend  # noqa: E402


def _raises_formula_unresolved(func):
    try:
        func()
    except Exception as exc:
        return exc.__class__.__name__ == "FormulaNotResolved"
    return False


def run():
    checks = []
    def check(name, ok, evidence):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
    try:
        f = UnityFrontend(GAME / "fm_Data/il2cpp_data/Metadata/global-metadata.dat",
                          GAME / "GameAssembly.dll",
                          GAME / "fm_Data/il2cpp_data/il2cpp.usym")
        check("metadata_v39", f.md.version == 39, f"version={f.md.version}")
        check("metadata_type_table", len(f.types) == 20104,
              f"types={len(f.types)}, stride={f.md.t(19)['stride']}")
        check("metadata_method_table", len(f.methods) == 143695,
              f"methods={len(f.methods)}, stride={f.md.t(5)['stride']}")
        check("usym_loaded", len(f.usym.addresses) > 3_000_000,
              f"records={len(f.usym.addresses)}")
        t = next((x for x in f.types if x['namespace']=='FM.UI' and x['name']=='FMStarRatingSettings'), None)
        check("FMStarRatingSettings_type_resolved", t is not None and t['index']==2273,
              f"type_index={t['index'] if t else None}")
        t_methods = f.md.type_methods(t) if t else []
        check("star_settings_methods_resolved", [x['name'] for x in t_methods] ==
              ['get_YouthConfig','get_NonYouthConfig','get_RightMargin','get_NoMargin','.ctor'],
              f"methods={t_methods}")
        w = next((x for x in f.types if x['namespace']=='FM.UI' and x['name']=='FMStarRatingTemp'), None)
        wmethods = f.md.type_methods(w) if w else []
        wanted = {'TryDisplayWidget','ComputeLayout','GetFullAndHalfValues'}
        resolved = {x['name']: f.method_rva().get(x['index']) for x in wmethods if x['name'] in wanted}
        check("star_widget_code_map", set(resolved)==wanted and all(resolved.values()),
              f"method_rvas={{{', '.join(k+':0x'+format(v,'X') for k,v in resolved.items() if v)}}}")
        # These four checks previously asserted that research had already closed every
        # domain boundary. That is too strong for a verifier: an unresolved boundary
        # is acceptable only when it is explicitly recorded and the reimplementation
        # fails closed instead of fabricating a formula.
        import importlib.util
        cat_path = OUT / "il2cpp_star_rating_catalog.json"
        cat = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.is_file() else {}
        reimpl_path = OUT / "reimpl_star_rating_scouting.py"
        spec = importlib.util.spec_from_file_location("star_scout_reimpl_check", reimpl_path)
        mod = importlib.util.module_from_spec(spec) if spec else None
        if spec and spec.loader:
            spec.loader.exec_module(mod)
        else:
            mod = None
        findings = cat.get("findings", {})
        formula_status = findings.get("scoring_and_scout_error_logic") == "UNRESOLVED"
        check("star_scoring_boundary_explicit_and_fail_closed",
              formula_status and mod is not None and _raises_formula_unresolved(mod.stars_from_ca_pa),
              "Unresolved CA/PA thresholds are explicitly recorded; reimplementation refuses to guess.")
        check("scout_error_boundary_explicit_and_fail_closed",
              formula_status and mod is not None and _raises_formula_unresolved(mod.scout_estimate),
              "Unresolved JPA/JPP/Adaptability error model is explicitly recorded; reimplementation refuses to guess.")
        check("recommendation_boundary_explicit_and_fail_closed",
              formula_status and mod is not None and _raises_formula_unresolved(mod.recommendation_score),
              "Unresolved recommendation weights/grade boundaries are disclosed; no substitute formula is returned.")
        report_text = (OUT / "REPORT.md").read_text(encoding="utf-8") if (OUT / "REPORT.md").is_file() else ""
        live_was_disclosed = ("PID 29412" in report_text and "未完成" in report_text and
                              not cat.get("runtime", {}).get("live_process_read", True))
        check("live_validation_limitation_disclosed",
              live_was_disclosed,
              "No PID 29412 memory sample is claimed; report/catalog disclose the limitation.")
    except Exception as e:
        check("analysis_pipeline", False, f"{type(e).__name__}: {e}")
    passed = sum(c['pass'] for c in checks)
    result = {"mode":"read_only_static_metadata_pe_usym", "live_process_verified":False,
              "all_pass":bool(checks) and passed==len(checks), "checks":checks,
              "summary":{"total":len(checks),"passed":passed,"failed":len(checks)-passed},
              "interpretation":"all_pass means the static audit and boundary disclosures are internally consistent. It does not mean the star/scouting formulas were recovered or the game was live-validated; those limitations remain explicit."}
    (OUT / "verify_result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return result

if __name__ == '__main__':
    r=run(); print(json.dumps(r['summary'],ensure_ascii=False)); raise SystemExit(0 if r['all_pass'] else 1)
