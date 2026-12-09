import json
import idapro
import ida_funcs
import idautils
import pefile
import struct
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
db = root / "tmp_b52" / "editor_merge_v2.i64"
assert idapro.open_database(str(db), False) == 0
pe_path = root / "input" / "editor.exe"
raw = pe_path.read_bytes()
pe = pefile.PE(str(pe_path), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
helper_owners = set()
for x in idautils.XrefsTo(0x140809040, 0):
    fn = ida_funcs.get_func(x.frm)
    if fn:
        helper_owners.add(fn.start_ea)
arrays = [("reloc_run_a", 0x1421A8900, 1605), ("reloc_run_b", 0x1429550F0, 1650)]
all_rows = []
for name, start, count in arrays:
    off = pe.get_offset_from_rva(start - base)
    for index in range(count):
        target = struct.unpack_from("<Q", raw, off + 8 * index)[0]
        fn = ida_funcs.get_func(target)
        if not fn:
            continue
        all_rows.append({
            "array": name,
            "array_start_va": hex(start),
            "index": index,
            "entry_va": hex(start + 8 * index),
            "target_va": hex(target),
            "ida_function_start_va": hex(fn.start_ea),
            "ida_function_end_va": hex(fn.end_ea),
            "exact_function_start": fn.start_ea == target,
            "error_helper_owner": fn.start_ea in helper_owners,
        })
unique_starts = sorted({int(row["ida_function_start_va"], 16) for row in all_rows})
exact_rows = [row for row in all_rows if row["exact_function_start"]]
result = {
    "evidence_level": "L3",
    "arrays": [{"name": name, "start_va": hex(start), "raw_pointer_count": count,
                "IDA_owned_pointer_count": sum(r["array"] == name for r in all_rows),
                "exact_function_start_count": sum(r["array"] == name and r["exact_function_start"] for r in all_rows),
                "error_helper_function_count": sum(r["array"] == name and r["error_helper_owner"] for r in all_rows)}
               for name, start, count in arrays],
    "unique_ida_function_starts": len(unique_starts),
    "exact_function_pointer_rows": len(exact_rows),
    "helper_owners_total": len(helper_owners),
    "records": all_rows,
}
out = root / "tmp_b52" / "reloc_array_function_targets.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
first50 = []
seen = set()
for row in exact_rows:
    va = int(row["ida_function_start_va"], 16)
    if va in seen:
        continue
    seen.add(va)
    first50.append(row)
    if len(first50) == 50:
        break
print("arrays", result["arrays"], "unique starts", len(unique_starts), "exact rows", len(exact_rows), "helper owner total", len(helper_owners))
print("first50", " ".join(row["target_va"] for row in first50))
idapro.close_database(False)
