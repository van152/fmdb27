#!/usr/bin/env python3
"""Consolidate all 7 W12 gpt-6-luna workers into a unified master index and report."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"<fm27-db>/scratch/w12_full_field_semantics")

WORKERS = [
    ("w1_club_stadium", "club_stadium_full_semantics.json", "CLUB / STADIUM / table_extra_3"),
    ("w2_ntc_nation", "ntc_nation_full_semantics.json", "NTC / NATION / table_extra_9"),
    ("w3_comp_team", "comp_team_full_semantics.json", "COMP / TEAM / table_extra_24 / comps.dbc"),
    ("w4_other73_enums", "other73_and_enums_full_semantics.json", "其余 73 张表 / 38 未具名 4CC / 10 运行时硬枚举"),
    ("w5_people_hist_lang", "people_full_semantics.json", "people_db / basic_people_db / 历史表 / 人物属性"),
    ("w6_summary_special", "summary_and_special_semantics.json", "summary.dat / 23 个特殊成员"),
    ("w7_dynamic_l4_oracle", "l4_runtime_metadata_dump.json", "L4 动态调试 / 全局 4CC 注册表"),
]


def main() -> None:
    summary: dict = {
        "wave": "w12_full_field_semantics",
        "model": "gpt-6-luna:high@CH-B",
        "workers": {},
        "totals": {
            "worker_count": len(WORKERS),
            "valid_main_jsons": 0,
            "total_decompiled_c_files": 0,
            "total_json_files": 0,
        },
    }

    for w, jname, scope in WORKERS:
        out = ROOT / w / "out"
        jpath = out / jname
        dpath = out / "DONE.md"
        rpath = out / "REPORT.md"
        c_files = list(out.rglob("*.c"))
        json_files = [p for p in out.glob("*.json")]
        info: dict = {
            "scope": scope,
            "out_dir": str(out),
            "main_json": str(jpath),
            "main_json_bytes": jpath.stat().st_size if jpath.exists() else 0,
            "json_files": {p.name: p.stat().st_size for p in sorted(json_files)},
            "decompiled_c_count": len(c_files),
            "has_report": rpath.exists(),
            "has_done": dpath.exists(),
            "done_text": dpath.read_text(encoding="utf-8", errors="replace").strip() if dpath.exists() else "",
        }
        try:
            obj = json.loads(jpath.read_text(encoding="utf-8"))
            info["main_json_valid"] = True
            info["main_json_top_keys"] = list(obj.keys()) if isinstance(obj, dict) else [f"list[{len(obj)}]"]
            summary["totals"]["valid_main_jsons"] += 1
        except Exception as e:
            info["main_json_valid"] = False
            info["main_json_error"] = str(e)

        summary["totals"]["total_decompiled_c_files"] += len(c_files)
        summary["totals"]["total_json_files"] += len(json_files)
        summary["workers"][w] = info
        print(
            f"{w:22s} | valid={str(info['main_json_valid']):5s} | "
            f"main={info['main_json_bytes']:>10,} B | c_files={len(c_files):>3d} | jsons={len(json_files):>2d}"
        )

    out_idx = ROOT / "W12_MASTER_FIELD_SEMANTICS_INDEX.json"
    out_idx.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTotals: {summary['totals']}")
    print(f"Wrote: {out_idx}")


if __name__ == "__main__":
    main()
