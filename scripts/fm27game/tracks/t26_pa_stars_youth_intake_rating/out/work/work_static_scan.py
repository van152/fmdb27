"""Comprehensive static scan of game_plugin.dll for:
 1) negative PA -> [min,max] mapping table (i16 pairs, i32 pairs, desc/asc arrays)
 2) star-rating constants (f32 5.0/2.0/0.5, i16 star thresholds)
 3) code references to player PA offset 0x266 / CA offset 0x264
Read-only mmap. Outputs JSON summary.
"""
import struct, mmap, json, re
from pathlib import Path
from collections import Counter

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path("tracks/t26_pa_stars_youth_intake_rating/out/work_static_scan.json")
f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

e_lfanew = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e_lfanew + 6)[0]
optsz = struct.unpack_from("<H", mm, e_lfanew + 20)[0]
opt = e_lfanew + 24
image_base = struct.unpack_from("<Q", mm, opt + 24)[0]
size_of_image = struct.unpack_from("<I", mm, opt + 56)[0]
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    name = mm[o:o+8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    chars = struct.unpack_from("<I", mm, o + 36)[0]
    secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=chars))

def is_exec(s): return bool(s["chars"] & 0x20000000)
def rva2off(rva):
    for s in secs:
        if s["va"] <= rva < s["va"] + s["rsz"]:
            return s["rp"] + (rva - s["va"])
    return None

def read_rva(rva, size):
    off = rva2off(rva)
    return mm[off:off+size] if off is not None else b""

report = {"image_base": hex(image_base), "size_of_image": hex(size_of_image),
          "sections": [{"name": s["name"], "va": hex(s["va"]), "rsz": hex(s["rsz"]), "exec": is_exec(s)} for s in secs]}

def find_bytes(pat, limit=50):
    """return list of (file_off, rva) for pattern in non-exec sections only"""
    hits = []
    for s in secs:
        if is_exec(s) or s["rsz"] == 0:
            continue
        buf = mm[s["rp"]:s["rp"]+s["rsz"]]
        pos = buf.find(pat)
        while pos != -1 and len(hits) < limit:
            hits.append((s["rp"]+pos, s["va"]+pos))
            pos = buf.find(pat, pos+1)
    return hits

results = {}

# --- 1) i16 pair table [min,max] consecutive ---
def find_pair_table(min_run=4):
    out = []
    for s in secs:
        if is_exec(s) or s["rsz"] < 8:
            continue
        buf = mm[s["rp"]:s["rp"]+s["rsz"]]
        n = len(buf)//2
        if n < min_run*2: continue
        vals = struct.unpack(f"<{n}h", buf[:n*2])
        i = 0
        while i < n - 1:
            a, b = vals[i], vals[i+1]
            if 1 <= a < b <= 220:
                j = i
                while j < n-1 and 1 <= vals[j] < vals[j+1] <= 220:
                    j += 1
                run_len = j - i + 1
                if run_len >= min_run*2 and run_len % 2 == 0:
                    pairs = [(vals[k], vals[k+1]) for k in range(i, j+1, 2)]
                    out.append({"section": s["name"], "rva": hex(s["va"] + i*2),
                                "file_off": hex(s["rp"]+i*2), "n_pairs": run_len//2, "pairs": pairs[:10]})
                i = j + 1
            else:
                i += 1
    return out
results["i16_pair_tables"] = find_pair_table(4)

# --- 2) i16 single-array values in PA range appearing many times (desc/asc table candidates) ---
def find_value_array(vals_wanted, min_run=6):
    # find occurrences of a specific i16 value; check if neighbors form an arithmetic table
    out = []
    for s in secs:
        if is_exec(s) or s["rsz"] < 4:
            continue
        buf = mm[s["rp"]:s["rp"]+s["rsz"]]
        n = len(buf)//2
        if n < min_run: continue
        vv = struct.unpack(f"<{n}h", buf[:n*2])
        for w in vals_wanted:
            pos = 0
            while True:
                try:
                    idx = vv.index(w, pos)
                except ValueError:
                    break
                # look at window around
                lo = max(0, idx-3); hi = min(n, idx+4)
                win = vv[lo:hi]
                if all(1 <= v <= 220 for v in win):
                    out.append({"section": s["name"], "value": w, "rva": hex(s["va"]+idx*2),
                                "window": [int(v) for v in win]})
                pos = idx + 1
                if len(out) > 200: break
            if len(out) > 200: break
    return out
classic_mins = [170,150,130,110,90,70,50,30,20,10]
classic_maxs = [200,180,160,140,120,100,80,60,50,30]
results["classic_min_hits"] = find_value_array(classic_mins, 6)
results["classic_max_hits"] = find_value_array(classic_maxs, 6)

# --- 3) star rating f32 constants in non-exec sections ---
f32_consts = {5.0: b"\x00\x00\xA0\x40", 2.0: b"\x00\x00\x00\x40", 1.0: b"\x00\x00\x80\x3F",
              0.5: b"\x00\x00\x00\x3F", 4.0: b"\x00\x00\x80\x40", 3.0: b"\x00\x00\x40\x40",
              10.0: b"\x00\x00\x20\x41"}
results["f32_constants"] = {}
for val, pat in f32_consts.items():
    results["f32_constants"][val] = [{"rva": hex(r), "file_off": hex(fo)} for fo, r in find_bytes(pat, 30)]

# --- 4) code refs to CA offset 0x264 / PA offset 0x266 (RIP-relative movsx/movzx patterns in .xtext) ---
# Pattern: movsx/movzx edx/ecx, word [reg+0x264] -> opcode 0F BF / 0F B7 with modrm disp32=0x264
# We search for the disp32 immediate 0x264 / 0x266 in .xtext preceded by modrm byte with mod=00 rm=101 (0x05) etc.
# Simpler: search for 4-byte little-endian 0x00000264 / 0x00000266 in .xtext
results["code_offset_refs"] = {"0x264": [], "0x266": []}
for s in secs:
    if not is_exec(s) or s["name"] != ".xtext":
        continue
    buf = mm[s["rp"]:s["rp"]+s["rsz"]]
    base_va = s["va"]
    for pat, key in ((b"\x64\x02\x00\x00", "0x264"), (b"\x66\x02\x00\x00", "0x266")):
        pos = buf.find(pat)
        while pos != -1 and len(results["code_offset_refs"][key]) < 40:
            results["code_offset_refs"][key].append({"rva": hex(base_va+pos), "file_off": hex(s["rp"]+pos)})
            pos = buf.find(pat, pos+1)

mm.close(); f.close()
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report | results, indent=2), encoding="utf-8")
print(json.dumps({"image_base": report["image_base"], "size_of_image": report["size_of_image"],
                  "i16_pair_tables": len(results["i16_pair_tables"]),
                  "classic_min_hits": len(results["classic_min_hits"]),
                  "classic_max_hits": len(results["classic_max_hits"]),
                  "f32_constants": {k: len(v) for k, v in results["f32_constants"].items()},
                  "code_refs_0x264": len(results["code_offset_refs"]["0x264"]),
                  "code_refs_0x266": len(results["code_offset_refs"]["0x266"])}, indent=2))
print("full report ->", OUT)
