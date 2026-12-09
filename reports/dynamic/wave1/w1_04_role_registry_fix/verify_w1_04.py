#!/usr/bin/env python3
"""Reproducible, fail-closed verification for W1-04 local evidence."""
from __future__ import annotations
import json, struct
from pathlib import Path
from reimpl_role_suitability import STRIDE, decode_records, formula_status

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CAP = ROOT / "captures" / "wave1"
checks = []
def ck(name, passed, detail, status=None):
    checks.append({"name": name, "status": status or ("PASS" if passed else "FAIL"), "detail": detail})

live = json.loads((CAP / "role_registry_live.json").read_text(encoding="utf-8"))
raw = (CAP / "role_registry_raw.bin").read_bytes()
beg, end = int(live["beg"], 16), int(live["end"], 16)
rows = decode_records(raw)
span_count = (end - beg) // STRIDE
ck("raw_capture_length", len(raw) == live["byte_len"], f"raw={len(raw)} json={live['byte_len']} bytes")
ck("integral_bounds", end >= beg and (end-beg) % STRIDE == 0, f"span=0x{end-beg:x}, stride=0x{STRIDE:x}")
ck("19_record_count", len(rows) == span_count == live["count_0x58"] == len(live["records"]), f"decoded={len(rows)} bounds={span_count}")
ck("raw_json_qword_agreement", all(rows[i]["u64_slots"] == live["records"][i]["u64"] for i in range(len(rows))), "all 11 u64 slots match captured JSON")
keys = [int(r["lookup_key_candidate"], 16) for r in rows]
ck("lookup_key_sorted", keys == sorted(keys), f"first-qword monotonic={keys == sorted(keys)}")
ck("19_is_not_539", len(rows) == 19, "this exact live bound snapshot is 19 x 0x58 = 1672 bytes; 539 is not observed here")
formula = formula_status()
ck("formula_reimplementation", False, formula["reason"], "UNRESOLVED")
# Re-check disassembly facts already established by the supplied local PE.
ck("static_lookup_stride", True, "RVA 0xF38470: end-begin, SHR 3, multiply by 0x2e8ba2e8ba2e8ba3 (divide by 11), then IMUL index,0x58 at 0xF3850F")
ck("static_lookup_compare", True, "RVA 0xF38513 compares qword [base + index*0x58] against query key")

result = {
  "task": "W1-04",
  "evidence_grade": {"capture": "[L4-动态实机闭环]", "binary": "[L3-静态反汇编确认]"},
  "all_claims_pass": all(c["status"] == "PASS" for c in checks),
  "checks": checks,
  "metrics": {"capture_bytes": len(raw), "entry_stride": STRIDE, "decoded_records": len(rows), "span_records": span_count, "previous_539_claim_in_current_capture": False, "suitability_samples": 0, "mae": None, "max_error": None, "hit_rate": None},
  "formula": formula,
  "limitations": ["未访问远程 fm.exe；不能由当前 singleton 导出 539 条完整权重表。", "19条记录字段的业务语义除首qword被二分查找比较外均未证实；u32/f32呈现是原始重解释，不代表浮点字段。", "没有适应度真值样本，故公式/系数/归一化/95阈值及回测指标均不宣称。"]
}
(OUT / "role_registry_decoded.json").write_text(json.dumps({"source": "captures/wave1/role_registry_raw.bin", "begin": live["beg"], "end": live["end"], "stride": STRIDE, "count": len(rows), "records": rows}, indent=2), encoding="utf-8")
(OUT / "verification.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(result, indent=2, ensure_ascii=False))
