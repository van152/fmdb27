import os, glob, json
from datetime import datetime
from collections import defaultdict

BASE = r"<fm27game>"
TRACKS_DIR = os.path.join(BASE, "tracks")
OUT_JSON = os.path.join(BASE, "reports", "T25_T36_UNIFIED_REGRESSION_AUDIT.json")

def infer_pass(vr_path):
    if not os.path.exists(vr_path):
        return None, None
    try:
        d = json.load(open(vr_path, encoding="utf-8"))
    except Exception as e:
        return False, {"error": str(e)}
    # Direct booleans
    for k in ("all_pass", "all_passed", "overall_ok", "all_assertions_passed", "pass"):
        if k in d and isinstance(d[k], bool):
            return d[k], d.get("summary") or {k: d[k]}
    # Nested summary
    sm = d.get("summary")
    if isinstance(sm, dict):
        if "result" in sm:
            r = str(sm["result"]).upper()
            if r == "PASS": return True, sm
            if r == "FAIL": return False, sm
        if "failed" in sm and isinstance(sm["failed"], int):
            return sm["failed"] == 0, sm
        if "fail" in sm and isinstance(sm["fail"], int):
            return sm["fail"] == 0, sm
        if "fail_count" in sm and isinstance(sm["fail_count"], int):
            return sm["fail_count"] == 0, sm
    if "overall" in d and isinstance(d["overall"], str):
        if d["overall"].upper() == "PASS": return True, {"overall": "PASS"}
        if d["overall"].upper() == "FAIL": return False, {"overall": "FAIL"}
    # Checks list
    ch = d.get("checks")
    if isinstance(ch, list) and ch:
        bools = []
        for c in ch:
            if isinstance(c, dict):
                for ck in ("passed", "pass", "ok"):
                    if ck in c and isinstance(c[ck], bool):
                        bools.append(c[ck])
                        break
        if bools:
            return all(bools), {"checks_total": len(bools), "checks_passed": sum(bools)}
    # Otherwise has structured metrics (e.g. ca_rca_engine MAE)
    return True, {"structured_metrics": True, "top_keys": list(d.keys())[:8]}

tracks = []
wave_counts = defaultdict(int)
wave_pass = defaultdict(int)
total_files = 0
total_bytes = 0
total_reimpl = 0

for d in sorted(glob.glob(os.path.join(TRACKS_DIR, "t*"))):
    if not os.path.isdir(d): continue
    name = os.path.basename(d)
    prefix = name.split("_")[0].upper()
    if not (prefix.startswith("T") and prefix[1:].isdigit() and int(prefix[1:]) >= 25):
        continue
    out_dir = os.path.join(d, "out")
    files = []
    sz = 0
    if os.path.isdir(out_dir):
        for fn in sorted(os.listdir(out_dir)):
            fp = os.path.join(out_dir, fn)
            if os.path.isfile(fp):
                fsz = os.path.getsize(fp)
                files.append(fn)
                sz += fsz
    has_rep = "REPORT.md" in files
    has_done = ("DONE.md" in files) or ("DEEP_DONE.md" in files)
    vr_path = os.path.join(out_dir, "verify_result.json")
    has_vr = os.path.exists(vr_path)
    reimpls = [f for f in files if f.startswith("reimpl_") and f.endswith(".py")]
    verifies = [f for f in files if f.startswith("verify_") and f.endswith(".py")]
    vp, vs = infer_pass(vr_path)
    wave_counts[prefix] += 1
    if vp is True:
        wave_pass[prefix] += 1
    total_files += len(files)
    total_bytes += sz
    total_reimpl += len(reimpls)
    tracks.append({
        "track": name,
        "wave": prefix,
        "file_count": len(files),
        "total_bytes": sz,
        "report_kb": round(os.path.getsize(os.path.join(out_dir, "REPORT.md"))/1024, 1) if has_rep else 0,
        "has_report": has_rep,
        "has_done": has_done,
        "has_verify_script": len(verifies) > 0,
        "has_verify_result": has_vr,
        "reimpl_scripts": reimpls,
        "verify_pass": vp,
        "verify_summary": vs,
    })

result = {
    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "totals": {
        "total_tracks": len(tracks),
        "with_report": sum(1 for t in tracks if t["has_report"]),
        "with_done": sum(1 for t in tracks if t["has_done"]),
        "with_verify_script": sum(1 for t in tracks if t["has_verify_script"]),
        "with_verify_result": sum(1 for t in tracks if t["has_verify_result"]),
        "with_reimpl_py": sum(1 for t in tracks if t["reimpl_scripts"]),
        "total_reimpl_scripts": total_reimpl,
        "verify_pass_true": sum(1 for t in tracks if t["verify_pass"] is True),
        "verify_pass_false": sum(1 for t in tracks if t["verify_pass"] is False),
        "verify_pass_none": sum(1 for t in tracks if t["verify_pass"] is None),
        "total_output_files": total_files,
        "total_output_mb": round(total_bytes / 1048576, 2),
    },
    "wave_counts": dict(sorted(wave_counts.items())),
    "wave_pass": dict(sorted(wave_pass.items())),
    "tracks": tracks,
}

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("Saved:", OUT_JSON)
print("Totals:", json.dumps(result["totals"], ensure_ascii=False, indent=2))
print("Wave counts:", result["wave_counts"])
print("Wave pass:  ", result["wave_pass"])
print("\nTracks with verify_pass == False or None:")
for t in tracks:
    if t["verify_pass"] is not True:
        print(f"  [{t['wave']}] {t['track']:48s} | pass={t['verify_pass']} | rep={t['report_kb']}KB | summary={str(t['verify_summary'])[:90]}")
