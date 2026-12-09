#!/usr/bin/env python3
"""只读验证 T34 锚点；不会写进程内存。历史证据不作为当前 live PASS。"""
from __future__ import annotations
import argparse, json, os, re, struct, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
DLL = Path(r"<game-root>/Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll")
TOOL = ROOT / "scripts" / "t25_re_toolkit.py"
BROKER = ROOT / "scripts" / "t25_live_broker.py"
EXPECTED_FILE_SIZE = 406938072
EXPECTED_GLOBAL = 0x586B868
EXPECTED_VTABLE = 0x4E254D8
TAKEOVER_GLOBAL = 0x587C6F8
TAKEOVER_VTABLE = 0x5091D68

def run(args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, timeout=45)

def check(name, passed, detail, phase):
    return {"name": name, "pass": bool(passed), "status": "PASS" if passed else "FAIL", "detail": detail, "phase": phase}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=29412)
    ap.add_argument("--out", default=str(OUT / "verify_result.json"))
    args = ap.parse_args()
    checks = []
    dll_ok = DLL.is_file()
    dll_size = DLL.stat().st_size if dll_ok else None
    checks.append(check("target_dll_present_and_expected_size", dll_ok and dll_size == EXPECTED_FILE_SIZE,
                        {"path": str(DLL), "size": dll_size, "expected": EXPECTED_FILE_SIZE}, "binary"))
    dis = run([TOOL, "disasm", "0x1014440", "--max", "800"])
    dis_ok = dis.returncode == 0 and "0x01014440" in dis.stdout and "mov        rbx, qword ptr [rcx + 0x18]" in dis.stdout
    checks.append(check("job_centre_vfunc_disassembly_anchor", dis_ok,
                        "0x1014440 disassembles as list cleanup/destructor; not a recruitment score proof" if dis_ok else dis.stderr[-1000:], "static"))
    read = run([BROKER, "--pid", args.pid, "read-rva", hex(EXPECTED_GLOBAL), "8"])
    live_detail = {"pid": args.pid, "read_rva_returncode": read.returncode}
    live_pass = False
    if read.returncode == 0:
        try:
            data = json.loads(read.stdout)
            ptr = struct.unpack("<Q", bytes.fromhex(data["hex"]))[0]
            live_detail.update({"module_base": data.get("module_base"), "global_rva": hex(EXPECTED_GLOBAL), "object_pointer": hex(ptr)})
            obj = run([BROKER, "--pid", args.pid, "read-va", hex(ptr), "8"])
            if obj.returncode == 0:
                od = json.loads(obj.stdout)
                vt = struct.unpack("<Q", bytes.fromhex(od["hex"]))[0]
                base = int(data["module_base"], 16)
                vt_rva = vt - base if vt >= base else None
                live_detail.update({"object_vtable": hex(vt), "vtable_rva": hex(vt_rva) if vt_rva is not None else None, "expected_vtable_rva": hex(EXPECTED_VTABLE)})
                live_pass = vt_rva == EXPECTED_VTABLE
            else:
                live_detail["object_read_error"] = obj.stderr.strip()[-1000:]
        except Exception as exc:
            live_detail["parse_error"] = str(exc)
    else:
        live_detail["broker_error"] = read.stderr.strip()[-1000:]
    checks.append(check("live_job_centre_manager_vtable_matches_build", live_pass,
                        live_detail if live_pass else {**live_detail, "reason": "当前 PID 对象 vtable 未能与 build 26797085 的 RVA 0x4E254D8 对齐；实机身份不匹配或读取不可用。"}, "live"))
    take_read = run([BROKER, "--pid", args.pid, "read-rva", hex(TAKEOVER_GLOBAL), "8"])
    take_detail = {"pid": args.pid, "global_rva": hex(TAKEOVER_GLOBAL)}
    take_pass = False
    if take_read.returncode == 0:
        try:
            td = json.loads(take_read.stdout)
            tptr = struct.unpack("<Q", bytes.fromhex(td["hex"]))[0]
            tobj = run([BROKER, "--pid", args.pid, "read-va", hex(tptr), "8"])
            take_detail.update({"module_base": td.get("module_base"), "object_pointer": hex(tptr)})
            if tobj.returncode == 0:
                vd = json.loads(tobj.stdout)
                tvt = struct.unpack("<Q", bytes.fromhex(vd["hex"]))[0]
                tbase = int(td["module_base"], 16)
                trva = tvt - tbase if tvt >= tbase else None
                take_detail.update({"object_vtable": hex(tvt), "vtable_rva": hex(trva) if trva is not None else None, "expected_vtable_rva": hex(TAKEOVER_VTABLE)})
                take_pass = trva == TAKEOVER_VTABLE
            else:
                take_detail["object_read_error"] = tobj.stderr.strip()[-1000:]
        except Exception as exc:
            take_detail["parse_error"] = str(exc)
    else:
        take_detail["broker_error"] = take_read.stderr.strip()[-1000:]
    checks.append(check("live_board_takeover_manager_vtable_matches_build", take_pass,
                        take_detail if take_pass else {**take_detail, "reason": "当前 PID 对象 vtable 未能与 build 26797085 的 RVA 0x5091D68 对齐或读取失败。"}, "live"))
    reimpl = OUT / "reimpl_manager_board_owner.py"
    scan = run([reimpl, "--pid", args.pid, "--scan-live"])
    scan_detail = {"returncode": scan.returncode}
    scan_pass = False
    if scan.returncode == 0:
        try:
            scan_data = json.loads(scan.stdout).get("live_scan") or {}
            scan_detail.update({k: scan_data.get(k) for k in ("staff_count", "staff_valid_records", "clubs_count", "club_valid_records", "staff_unreadable_or_invalid", "club_invalid_records")})
            scan_pass = (scan_data.get("staff_count") == 20719 and scan_data.get("staff_valid_records") == 20719 and scan_data.get("clubs_count") == 19064 and scan_data.get("club_valid_records") == 19064 and scan_data.get("staff_unreadable_or_invalid") == 0 and scan_data.get("club_invalid_records") == 0)
        except Exception as exc:
            scan_detail["parse_error"] = str(exc)
    else:
        scan_detail["error"] = scan.stderr.strip()[-1000:]
    checks.append(check("live_full_staff_and_club_pointer_array_scan", scan_pass,
                        scan_detail if scan_pass else {**scan_detail, "expected_staff": 20719, "expected_clubs": 19064}, "live_full_population"))
    impl_test = run([reimpl])
    impl_pass = False
    impl_detail = {"returncode": impl_test.returncode}
    if impl_test.returncode == 0:
        try:
            demo = json.loads(impl_test.stdout)["confidence_primitive_examples"]
            impl_detail["rating_weight_examples"] = demo["rating_weight_examples"]
            impl_detail["score_examples"] = demo["score_examples"]
            impl_pass = demo["score_examples"] == [500, 499, 499] and abs(demo["rating_weight_examples"]["1"] - 0.05) < 1e-6 and abs(demo["rating_weight_examples"]["20"] - 0.6) < 1e-6
        except Exception as exc:
            impl_detail["parse_error"] = str(exc)
    checks.append(check("reimplementation_confidence_numeric_selftest", impl_pass,
                        impl_detail if impl_pass else {**impl_detail, "scope": "Native differential unavailable: captured evidence does not supply the underlying category inputs."}, "reimplementation_scope"))
    passed = sum(x["pass"] for x in checks)
    result = {
        "tool": "verify_manager_owner_live.py", "track": "T34-05",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(), "target_pid": args.pid,
        "safety": "只读文件检查、静态反汇编及 ReadProcessMemory broker；无调试器、无断点、无写内存、无全进程 dump。",
        "all_pass": passed == len(checks), "checks": checks,
        "summary": {"total": len(checks), "passed": passed, "failed": len(checks)-passed}
    }
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
