from __future__ import annotations
import hashlib
import json
from pathlib import Path
import idapro
idapro.enable_console_messages(True)
import ida_auto
import ida_funcs
import ida_hexrays
import ida_lines
import ida_name
import ida_segment
import idc

EXE = Path(r"D:\tmp\fm24\reports\strongai_rules\editor_source.exe")
OUT = Path(r"D:\tmp\fm24\reports\strongai_rules\reports\ida_rule_decompilation.json")
DB_OUT = Path(r"D:\tmp\fm24\reports\strongai_rules\editor_partial.i64")
TARGETS = {
    "league_required_backup": 0x1408DDE96,
    "stage_duplicate_index": 0x140981C2F,
    "league_stage_games_range": 0x140C689D8,
    "teams_from_rankings": 0x140934CFC,
    "ranking_level_resolver": 0x14093AE60,
    "ranking_level_count_resolver": 0x14093B0C0,
    "league_size_adjustment": 0x14094B430,
}

def main():
    status = idapro.open_database(str(EXE), False, args=f"-c -o{DB_OUT}")
    print("open_database", status)
    if status != 0:
        raise RuntimeError(f"IDA open failed: {status}")
    try:
        print("Hex-Rays", ida_hexrays.init_hexrays_plugin())
        target_funcs = {}
        for label, ea in TARGETS.items():
            ida_auto.auto_make_proc(ea)
            # Decode only the relevant local code range; do not run full EXE analysis.
            ida_auto.auto_wait_range(max(0x140001000, ea - 0x3000), ea + 0x5000)
            f = ida_funcs.get_func(ea)
            if not f:
                target_funcs[label] = {"requested_ea": hex(ea), "error": "no function"}
                print(label, "NO FUNCTION")
                continue
            start, end = f.start_ea, f.end_ea
            name = ida_funcs.get_func_name(start) or ida_name.get_name(start)
            item = {
                "requested_ea": hex(ea), "function_start": hex(start),
                "function_end": hex(end), "name": name,
                "size": end-start, "pseudocode": None, "error": None,
            }
            try:
                cfunc = ida_hexrays.decompile(start)
                if cfunc is None:
                    item["error"] = "Hex-Rays returned None"
                else:
                    item["pseudocode"] = "\n".join(
                        ida_lines.tag_remove(str(line.line))
                        for line in cfunc.get_pseudocode())
            except Exception as exc:
                item["error"] = f"{type(exc).__name__}: {exc}"
            target_funcs[label] = item
            print(label, hex(start), hex(end), name,
                  "pseudocode", len(item["pseudocode"] or ""),
                  "error", item["error"])
        data = {
            "input_executable": str(EXE),
            "sha256": hashlib.sha256(EXE.read_bytes()).hexdigest(),
            "ida_version": idapro.get_library_version(),
            "analysis_scope": "target-local ranges only; full program auto-analysis not run",
            "database_persisted": False,
            "segments": [],
            "functions": target_funcs,
        }
        for i in range(ida_segment.get_segm_qty()):
            s = ida_segment.getnseg(i)
            data["segments"].append({
                "name": ida_segment.get_segm_name(s),
                "start": hex(s.start_ea), "end": hex(s.end_ea),
                "permissions": s.perm,
            })
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("WROTE", OUT, OUT.stat().st_size)
    finally:
        idapro.close_database(False)

if __name__ == "__main__":
    main()


