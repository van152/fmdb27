import idapro
import ida_funcs
import idautils
import pefile
import struct
from pathlib import Path

root = Path(__file__).resolve().parents[1]
db = root / "tmp_b52" / "editor_merge_v2.i64"
print("open", idapro.open_database(str(db), False), flush=True)
pe_path = root / "input" / "editor.exe"
raw = pe_path.read_bytes()
pe = pefile.PE(str(pe_path), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
helper_owners = set()
helper_refs = list(idautils.XrefsTo(0x140809040, 0))
for x in helper_refs:
    fn = ida_funcs.get_func(x.frm)
    if fn:
        helper_owners.add(fn.start_ea)
print("helper refs", len(helper_refs), "owners", len(helper_owners), flush=True)
for start, count in ((0x1421A8900, 1605), (0x1429550F0, 1650)):
    off = pe.get_offset_from_rva(start - base)
    vals = [struct.unpack_from("<Q", raw, off + i * 8)[0] for i in range(count)]
    exact = []
    owner = []
    missing = []
    helper_rows = []
    for i, va in enumerate(vals):
        fn = ida_funcs.get_func(va)
        if fn is None:
            missing.append((i, va))
        else:
            owner.append((i, va, fn.start_ea, fn.end_ea))
            if fn.start_ea == va:
                exact.append((i, va))
            if fn.start_ea in helper_owners:
                helper_rows.append((i, va, fn.start_ea))
    print("\nARRAY", hex(start), "entries", count,
          "ida_owner", len(owner), "exact_function_start", len(exact),
          "no_func", len(missing), "error_helper_owner", len(helper_rows), flush=True)
    print("owners sample", [(i, hex(v), hex(s), hex(e)) for i,v,s,e in owner[:20]], flush=True)
    print("helper sample", [(i,hex(v),hex(o)) for i,v,o in helper_rows[:30]], flush=True)
    for addr in (start - 8, start, start + 8, start + 80 * 8, start + (count - 1) * 8, start + count * 8):
        print("refs", hex(addr), [(hex(x.frm), x.type) for x in idautils.XrefsTo(addr)][:20], flush=True)
idapro.close_database(False)
