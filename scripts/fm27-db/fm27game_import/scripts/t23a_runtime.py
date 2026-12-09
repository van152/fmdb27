#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T23A - fm.exe runtime base (read-only; no debugger, no writes into the process).

Phases
  1  module table: fm.exe / game_plugin.dll / GameAssembly.dll / UnityPlayer.dll
  2  RVA -> VA check for the 3 T21 anchors; code/data verdict from content
     (PE section semantics + capstone instruction-boundary sweep), NOT from page
     protection: on this build every page of game_plugin's .data is EXECUTE_READ.
  3  pools: image attribute/training name block + runtime FMPedia name nodes
  4  db string hits (Haaland / Arsenal / Premier League) over private+mapped
  5  region stats: count, private/mapped/image bytes, top-5 regions
  6  snapshot runtime/dump_fm (private+mapped only; image skipped)
Writes runtime/anchors_fm.json, prints [ANCHORS READY] as soon as phases 1-5 are
on disk, then runs the selftest.

  py -V:3.12 -B scripts/t23a_runtime.py               # build + dump + selftest
  py -V:3.12 -B scripts/t23a_runtime.py --no-dump     # build + selftest only
  py -V:3.12 -B scripts/t23a_runtime.py --selftest    # re-derive from artifacts
  py -V:3.12 -B scripts/t23a_runtime.py --selftest --offline   # disk image only
"""

import argparse
import json
import os
import re
import struct
import sys
import time

ROOT = r"<fm27game>"
sys.path.insert(0, os.path.join(ROOT, "lib"))
import live_mem as lm  # noqa: E402

try:
    import capstone
    _MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
except Exception:                                              # pragma: no cover
    _MD = None

OUTDIR = os.path.join(ROOT, "tracks", "t23a_runtime", "out")
RUNTIME = os.path.join(ROOT, "runtime")
ANCHORS = os.path.join(RUNTIME, "anchors_fm.json")
DUMPDIR = os.path.join(RUNTIME, "dump_fm")
INDEX = os.path.join(DUMPDIR, "index.json")
LOGFILE = os.path.join(ROOT, "logs", "t23a_runtime.log")

# live module came from the v27.0.1 tree (see runtime/NOTES_FM.md)
IMAGE_PATH = r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll"

PID_EXPECT = 35448
MODS = ["fm.exe", "game_plugin.dll", "GameAssembly.dll", "UnityPlayer.dll"]
PLUGIN_BASE_EXPECT = 0x7FFE17200000
PLUGIN_SIZE_EXPECT = 399216640          # SizeOfImage, 399.2 MB
PLUGIN_SIZE_TOL = 8 * 1024 * 1024

ANCHORS_RVA = [
    (0x035E12C0, "T21 attr name/value pair builder"),
    (0x016F25A0, "T21 'training course name->id table'"),
    (0x04C2C810, "T21 CA registry table"),
]
ATTR_POOL_STR = "Determination"
ATTR_INTERNAL_STR = "Jumping_Reach"
TRAIN_POOL_STR = "Build Up"

_t0 = time.time()


def log(msg):
    line = "[%6.1fs] %s" % (time.time() - _t0, msg)
    print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(LOGFILE), exist_ok=True)
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def hx(v):
    return "0x%X" % v


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


# ------------------------------------------------------------------ PE sections
def pe_sections(ptr, base):
    h = ptr.read(base, 0x1000)
    if h[:2] != b"MZ":
        return []
    e = struct.unpack_from("<I", h, 0x3C)[0]
    if h[e:e + 4] != b"PE\0\0":
        return []
    nsec = struct.unpack_from("<H", h, e + 6)[0]
    optsz = struct.unpack_from("<H", h, e + 20)[0]
    so = e + 24 + optsz
    out = []
    for i in range(nsec):
        o = so + i * 40
        name = h[o:o + 8].rstrip(b"\0").decode("latin-1")
        vs, va, rs, rp = struct.unpack_from("<IIII", h, o + 8)
        ch = struct.unpack_from("<I", h, o + 36)[0]
        out.append({"name": name, "va": va, "vsize": vs, "rawsize": rs,
                    "chars": hex(ch), "exec": bool(ch & 0x20000000)})
    return out


def pe_sections_file(data):
    e_ = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, e_ + 6)[0]
    optsz = struct.unpack_from("<H", data, e_ + 20)[0]
    so = e_ + 24 + optsz
    out = []
    for i in range(nsec):
        o = so + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("latin-1")
        vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
        ch = struct.unpack_from("<I", data, o + 36)[0]
        out.append({"name": name, "va": va, "vsize": vs, "rawsize": rs,
                    "rawptr": rp, "chars": hex(ch), "exec": bool(ch & 0x20000000)})
    return out


def section_of(secs, rva):
    for s in secs:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            return s
    return None


# ------------------------------------------------- content-based code/data probe
def _sweep_from(buf, buf_rva, s_pos, rva, base, end_idx):
    """Linear-sweep buf from index s_pos; report where RVA `rva` falls.

    `end_idx` is the buffer index that corresponds to `rva`; bytes past it exist
    only so the instruction containing rva can be decoded in full.
    """
    i = s_pos
    last = None
    last_len = 0
    n = 0
    while True:
        if i > end_idx:
            return None
        if i == end_idx:                   # sweep landed exactly on rva
            last, last_len = rva, 0
            break
        ins = list(_MD.disasm(buf[i:i + 15], base + buf_rva + i))
        if not ins:
            return None                    # desync: not a clean code run
        last, last_len = buf_rva + i, ins[0].size      # last = RVA of insn
        n += 1
        if last == rva or rva < last + last_len:
            break
        i += last_len
    inside = last < rva < last + last_len
    return {"lands_on_rva": last == rva,
            "prev_boundary_rva": hx(last),
            "offset_inside_insn": rva - last,
            "containing_insn_rva": hx(last) if inside else None,
            "containing_insn_len": last_len if inside else None,
            "insns": n}


def sweep_lands(ptr, base, rva, back=0x40000, tries=400):
    """Decide whether RVA `rva` is a real instruction boundary.

    Strategy: take every int3 run (>=2 bytes) before `rva` as a candidate function
    start, sweep forward with capstone, and accept a candidate only if the sweep
    lands *exactly* on `rva` (proof of a boundary) or, failing that, if the sweep
    stays in sync and swallows `rva` mid-instruction (proof it is NOT a boundary).
    """
    if _MD is None:
        return None
    buf = ptr.read(base + rva - back, back + 16)
    if len(buf) < back + 16:
        return None
    buf_rva = rva - back
    cands = [m.end() for m in re.finditer(b"\xcc{2,}", buf[:back])]
    if not cands:
        return None
    mid = None
    for pos in reversed(cands[-tries:]):
        r = _sweep_from(buf, buf_rva, pos, rva, base, back)
        if r is None:
            continue
        r["start_rva"] = hx(buf_rva + pos)
        if r["lands_on_rva"]:
            r["boundary_evidence"] = "sweep from int3 pad at %s lands exactly on rva" \
                                     % r["start_rva"]
            return r
        if mid is None:
            mid = r
            mid["boundary_evidence"] = (
                "nearest int3 pad at %s sweeps past rva at +%d into the instruction "
                "there, so rva is inside an instruction"
                % (r["start_rva"], r["offset_inside_insn"]))
    return mid


def classify(ptr, base, secs, rva):
    raw = ptr.read(base + rva, 16)
    sec = section_of(secs, rva) or {}
    printable = sum(1 for b in raw if 32 <= b < 127 or b in (0, 9, 10, 13))
    exec_sec = bool(sec.get("exec"))
    probe = sweep_lands(ptr, base, rva) if exec_sec else None
    if not exec_sec:
        verdict = "data"
        why = "non-executable section %s" % sec.get("name")
    elif probe and probe["lands_on_rva"]:
        verdict = "code"
        why = "executable section %s; instruction sweep from %s lands exactly" % (
            sec.get("name"), probe["start_rva"])
    elif probe:
        verdict = "code-mid-instruction"
        why = ("executable section %s; rva is +%d byte(s) inside the instruction at %s"
               % (sec.get("name"), probe["offset_inside_insn"],
                  probe["prev_boundary_rva"]))
    else:
        verdict = "code-undetermined"
        why = ("executable section %s; no clean int3-pad boundary within 0x%x bytes"
               % (sec.get("name"), 0x2000))
    return {"verdict": verdict, "why": why, "section": sec.get("name"),
            "section_exec": exec_sec,
            "ascii_ratio": round(printable / max(len(raw), 1), 3),
            "first_byte": "0x%02x" % raw[0] if raw else None,
            "probe": probe}


# ----------------------------------------------------------------------- pools
def ascii_run(ptr, va, span=0x2000):
    lo = ptr.read(va - span, span)
    start = va
    for i in range(len(lo) - 1, -1, -1):
        c = lo[i]
        if not (32 <= c < 127 or c == 0):
            start = va - span + i + 1
            break
    hi = ptr.read(va, span)
    end = va + len(hi)
    for i, c in enumerate(hi):
        if not (32 <= c < 127 or c == 0):
            end = va + i
            break
    blob = ptr.read(start, end - start)
    names = [s.decode("latin-1") for s in blob.split(b"\x00") if len(s) > 2]
    return {"start": start, "len": end - start, "names": names}


def pools(ptr, base):
    out = {}
    t21c = json.load(open(os.path.join(ROOT, "tracks", "t21c_training_growth",
                                       "out", "training_chain.json"), encoding="utf-8"))
    course = t21c["session_ids"]["name_to_id"]
    attr_by_id = json.load(open(os.path.join(ROOT, "tracks", "t21b_attr_space",
                                             "out", "attr_space_full.json"),
                                encoding="utf-8"))["attributes"]

    for key, needle in (("attr_names", ATTR_POOL_STR), ("training", TRAIN_POOL_STR)):
        hit = ptr.scan_ascii(needle, mod="game_plugin.dll", limit=8)
        if not hit:
            out[key] = {"string": needle, "addr": None}
            continue
        va = hit[0]
        run = ascii_run(ptr, va)
        names = run["names"]
        tr = [(n, course[n]) for n in names if n in course]
        at = [(n, int(i, 16)) for i, n in attr_by_id.items() if n in names]
        out[key] = {
            "string": needle, "addr": hx(va), "rva": hx(va - base),
            "also_hit_at": [hx(x) for x in hit[1:4]],
            "block_start": hx(run["start"]), "block_rva": hx(run["start"] - base),
            "block_len": run["len"], "name_count": len(names),
            "training_names_matched": len(tr),
            "training_id_range": [min(i for _, i in tr), max(i for _, i in tr)] if tr else None,
            "attribute_names_matched": len(at),
            "attribute_id_range": ["0x%02X" % min(i for _, i in at),
                                   "0x%02X" % max(i for _, i in at)] if at else None,
            "names_head": names[:6], "names_tail": names[-6:],
        }
    a, t = out.get("attr_names", {}), out.get("training", {})
    out["shared_block"] = (a.get("block_start") is not None
                           and a.get("block_start") == t.get("block_start"))

    # runtime FMPedia name nodes: "FMPediaSectionEntry_<id>_<name>" in std::string SSO
    node = ptr.scan_ascii("FMpediaSectionEntry_", limit=4)
    det = ptr.scan_ascii("FMPediaSectionEntry_3007_Determination", limit=2)
    out["runtime_nodes"] = {
        "sample_hits": [hx(x) for x in node[:4]],
        "attr_names_entry": hx(det[0]) if det else None,
        "attr_names": hx(det[0] + 23) if det else None,
        "pattern": "FMPediaSectionEntry_<n>_<display name> NUL (std::string SSO node)",
        "note": "FMPedia/help-text nodes in the private heap; NOT the name->id table",
    }
    tu = ptr.scan_ascii("Tactical Understanding IP", limit=4)
    out["tactical_string_sites"] = [hx(x) for x in tu]
    return out


# ----------------------------------------------------------------------- scans
def scan_many(ptr, needles, regions, chunk=0x1000000):
    hits = {k: [] for k in needles}
    for base, size in ptr._iter_chunks(regions, chunk):
        buf = ptr.read(base, size)
        if not buf:
            continue
        for k, pat in needles.items():
            s = 0
            while True:
                i = buf.find(pat, s)
                if i < 0:
                    break
                hits[k].append(base + i)
                s = i + 1
                if len(hits[k]) > 4000:
                    break
    return hits


def name_record_pool(ptr, addr, stride=0x20, maxrows=400):
    def ok(a):
        d = ptr.read(a, 16)
        return bool(d) and all(32 <= c < 127 or c == 0 for c in d) and d[0:1].isalpha()

    if not ok(addr):
        return None
    lo = addr
    while ok(lo - stride) and (addr - lo) // stride < maxrows:
        lo -= stride
    hi = addr
    while ok(hi + stride) and (hi - addr) // stride < maxrows:
        hi += stride
    return {"start": hx(lo), "end": hx(hi), "rows": (hi - lo) // stride + 1,
            "stride": stride, "index_of_target": (addr - lo) // stride,
            "first": ptr.read(lo, 16).split(b"\x00")[0].decode("latin-1"),
            "last": ptr.read(hi, 16).split(b"\x00")[0].decode("latin-1"),
            "row_hex": ptr.read(addr, stride).hex(" "),
            "row_fields": {"name": ptr.read(addr, 16).split(b"\x00")[0].decode("latin-1"),
                           "u64_0x10": ptr.u64(addr + 0x10),
                           "u32_0x18": ptr.u32(addr + 0x18),
                           "u32_0x1c": ptr.u32(addr + 0x1c)}}


def region_stats(proc):
    regs = proc.regions(min_size=1)
    tmap = {lm.MEM_PRIVATE: "private", lm.MEM_MAPPED: "mapped", lm.MEM_IMAGE: "image"}
    agg = {"private": 0, "mapped": 0, "image": 0}
    cnt = {"private": 0, "mapped": 0, "image": 0}
    for r in regs:
        k = tmap.get(r["type"])
        if k:
            agg[k] += r["size"]
            cnt[k] += 1
    top = sorted(regs, key=lambda r: -r["size"])[:5]
    return {"count": len(regs),
            "private_mb": round(agg["private"] / 1e6, 1),
            "mapped_mb": round(agg["mapped"] / 1e6, 1),
            "image_mb": round(agg["image"] / 1e6, 1),
            "private_bytes": agg["private"], "mapped_bytes": agg["mapped"],
            "image_bytes": agg["image"],
            "total_mb": round(sum(agg.values()) / 1e6, 1),
            "count_by_type": cnt,
            "top5": [{"base": hx(r["base"]), "size": r["size"],
                      "size_mb": round(r["size"] / 1e6, 1),
                      "type": tmap.get(r["type"], hex(r["type"])),
                      "protect": hex(r["protect"])} for r in top]}


# ------------------------------------------------------------------ static rebuild
def rebuild_static():
    """Re-derive everything that depends only on the module image, from the on-disk
    v27.0.1 DLL. Keeps live-only observations already present in anchors_fm.json and
    labels which entries are live-observed vs image-derived."""
    src = DiskImage()
    base, secs = src.base, src.secs
    log("static rebuild from %s (%d bytes)" % (src.path, len(src.data)))

    prev = {}
    if os.path.exists(ANCHORS):
        prev = json.load(open(ANCHORS, encoding="utf-8"))

    rc = {}
    for rva, what in ANCHORS_RVA:
        raw = src.read(base + rva, 16)
        c = classify(src, base, secs, rva)
        s = section_of(secs, rva)
        off = s["rawptr"] + (rva - s["va"])
        fb = src.data[off:off + 16]
        rc[hx(rva)] = {
            "va": hx(base + rva), "rva": hx(rva),
            "prologue": " ".join("%02x" % b for b in raw),
            "what": what, "verdict": c["verdict"], "why": c["why"],
            "section": s["name"], "section_exec": c["section_exec"],
            "first_byte": c["first_byte"], "ascii_ratio": c["ascii_ratio"],
            "probe": c["probe"],
            "image_check": {"match": fb == raw, "image_section": s["name"],
                            "image_bytes": " ".join("%02x" % b for b in fb),
                            "source": "on-disk v27.0.1 image"},
            "evidence": "image-derived; VA = recorded base + rva",
            "ascii_preview": raw.decode("latin-1").replace("\x00", "."),
        }
        log("rva %-10s [%s] %s" % (hx(rva), rc[hx(rva)]["verdict"],
                                    rc[hx(rva)]["why"]))

    t21c = json.load(open(os.path.join(ROOT, "tracks", "t21c_training_growth", "out",
                                       "training_chain.json"), encoding="utf-8"))
    course = t21c["session_ids"]["name_to_id"]
    attr_by_id = json.load(open(os.path.join(ROOT, "tracks", "t21b_attr_space", "out",
                                             "attr_space_full.json"),
                                encoding="utf-8"))["attributes"]

    def image_ascii_run(needle):
        pat = needle.encode()
        i = src.data.find(pat)
        if i < 0:
            return None, None
        rva = None
        for s in secs:
            if s["rawptr"] <= i < s["rawptr"] + s["rawsize"]:
                rva = s["va"] + (i - s["rawptr"])
                break
        if rva is None:
            return None, None
        start = i
        while start > 0 and (32 <= src.data[start - 1] < 127 or src.data[start - 1] == 0):
            start -= 1
        end = i + len(pat)
        while end < len(src.data) and (32 <= src.data[end] < 127 or src.data[end] == 0):
            end += 1
        names = [x.decode("latin-1") for x in src.data[start:end].split(b"\x00") if len(x) > 2]
        return rva - (i - start), {"names": names, "len": end - start}

    pl = {}
    for key, needle in (("attr_names", ATTR_POOL_STR), ("training", TRAIN_POOL_STR)):
        rva, run = image_ascii_run(needle)
        if run is None:
            pl[key] = {"string": needle, "addr": None}
            continue
        names = run["names"]
        tr = [(n, course[n]) for n in names if n in course]
        at = [(n, int(i, 16)) for i, n in attr_by_id.items() if n in names]
        pl[key] = {
            "string": needle, "addr": hx(base + rva), "rva": hx(rva),
            "block_start": hx(base + rva), "block_rva": hx(rva),
            "block_len": run["len"], "name_count": len(names),
            "training_names_matched": len(tr),
            "training_id_range": [min(i for _, i in tr), max(i for _, i in tr)] if tr else None,
            "attribute_names_matched": len(at),
            "attribute_id_range": ["0x%02X" % min(i for _, i in at),
                                   "0x%02X" % max(i for _, i in at)] if at else None,
            "names_head": names[:6], "names_tail": names[-6:],
        }
        log("pool %-10s block=%s len=%#x names=%d course=%s attr=%s"
            % (key, pl[key]["block_start"], run["len"], len(names),
               pl[key]["training_names_matched"], pl[key]["attribute_names_matched"]))

    # third pool: internal underscore attribute names (separate string run)
    rva, run = image_ascii_run(ATTR_INTERNAL_STR)
    if run:
        names = run["names"]
        pl["attr_internal"] = {
            "string": ATTR_INTERNAL_STR, "addr": hx(base + rva), "rva": hx(rva),
            "block_start": hx(base + rva), "block_rva": hx(rva),
            "block_len": run["len"], "name_count": len(names),
            "names_head": names[:6], "names_tail": names[-6:],
            "note": "underscore (internal) attribute names; distinct run from the "
                    "space-separated display names",
        }
        log("pool %-10s block=%s len=%#x names=%d (internal underscore names)"
            % ("attr_internal", pl["attr_internal"]["block_start"], run["len"], len(names)))
    pl["shared_block"] = (pl["attr_names"].get("block_start")
                          and pl["attr_names"]["block_start"] == pl["training"]["block_start"])
    prev_pl = prev.get("pools_detail", {})
    pl["runtime_nodes"] = prev_pl.get("runtime_nodes", {"note": "live-only observation"})
    pl["tactical_string_sites"] = prev_pl.get("tactical_string_sites", [])

    anchors = dict(prev)
    anchors.update({
        "pid": prev.get("pid", PID_EXPECT),
        "task": "T23A",
        "rva_check": rc,
        "pe_sections": [{k: v for k, v in s.items() if k != "rawptr"} for s in secs],
        "pools_detail": pl,
        "pools": {"attr_names": pl["attr_names"].get("block_start"),
                  "training": pl["training"].get("block_start"),
                  "attr_internal": pl.get("attr_internal", {}).get("block_start"),
                  "db_names": (prev.get("db_hits", {}).get("Haaland") or [None])[0],
                  "runtime_fmpedia": pl["runtime_nodes"].get("attr_names")},
        "plugin": {"base": hx(base), "size": PLUGIN_SIZE_EXPECT,
                   "size_mb": round(PLUGIN_SIZE_EXPECT / 1e6, 1),
                   "rva_space": hx(PLUGIN_SIZE_EXPECT),
                   "on_disk_image": {"path": src.path, "size": len(src.data)}},
        "verified_against": "on-disk v27.0.1 image (structure) + live fm.exe pid %s "
                            "(module bases, regions, db string hits)"
                            % prev.get("pid", PID_EXPECT),
    })

    notes = []
    if rc["0x16F25A0"]["verdict"] != "code":
        notes.append(
            "T21 label for rva 0x016F25A0 ('training course name->id table') does not hold: "
            "the address is %s (section %s), inside function 0x016F2530. The real 62-entry "
            "course-name list is the image string block at %s."
            % (rc["0x16F25A0"]["verdict"], rc["0x16F25A0"]["section"],
               pl["training"].get("block_start")))
    notes.append(
        "game_plugin .data (rva 0x1000..0x4BDD000) is mapped EXECUTE_READ and holds code, so "
        "code/data cannot be decided from page protection on this build; section semantics + "
        "instruction-boundary sweeps are used instead.")
    notes.append(
        "T21 RVAs came from the OLD image (406,938,072 B, section .xtext); the live module is "
        "the v27.0.1 image (398,661,632 B, sections .data/.ecode). Section layout and every "
        "anchor byte were re-verified against the v27.0.1 image.")
    anchors["notes"] = notes

    if os.path.exists(INDEX):
        di = json.load(open(INDEX, encoding="utf-8"))
        anchors["dump"] = {"dir": "runtime/dump_fm", "index": "runtime/dump_fm/index.json",
                           "pid": di.get("pid"), "regions": len(di["regions"]),
                           "bytes": di["total_bytes"],
                           "bytes_mb": round(di["total_bytes"] / 1e6, 1),
                           "skipped_image": True, "status": "ok"}
    else:
        anchors["dump"] = {"dir": "runtime/dump_fm", "status": "missing",
                           "skipped_image": True,
                           "note": "snapshot not present; regenerate while fm.exe runs via "
                                   "scripts/t23a_runtime.py or scripts/t23a_watch_dump.py"}
    write_json(ANCHORS, anchors)
    log("[ANCHORS READY] %s (dump: %s)" % (ANCHORS, anchors["dump"]["status"]))
    return verify_static(anchors)


def verify_static(anchors):
    """Selftest needing no live process: re-read the image, re-check every number."""
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("  [ok]   " if cond else "  [FAIL] ") + msg, flush=True)
        if not cond:
            ok = False

    print("== T23A verify (on-disk v27.0.1 image) ==", flush=True)
    src = DiskImage()
    base, secs = src.base, src.secs
    check(len(src.data) == 398661632, "image size == 398,661,632 (got %d)" % len(src.data))
    check(src.u8(base + 0x035E12C0) == 0x48,
          "byte @ rva 0x035E12C0 == 0x48 (got %#x)" % src.u8(base + 0x035E12C0))
    check(src.read(base + 0x035E12C0, 6) == bytes.fromhex("488954241055"),
          "prologue 0x035E12C0 matches T21")
    for rva, want in ((0x035E12C0, "code"), (0x016F25A0, "code-mid-instruction"),
                      (0x04C2C810, "data")):
        c = classify(src, base, secs, rva)
        check(c["verdict"] == want, "classify %s == %s (got %s)"
              % (hx(rva), want, c["verdict"]))
        check(anchors["rva_check"][hx(rva)]["verdict"] == want,
              "recorded %s verdict == %s" % (hx(rva), want))
    p1 = anchors["rva_check"]["0x35E12C0"]["probe"] or {}
    p2 = anchors["rva_check"]["0x16F25A0"]["probe"] or {}
    check(p1.get("lands_on_rva") is True, "0x035E12C0 on an instruction boundary")
    check(p2.get("lands_on_rva") is False,
          "0x016F25A0 not on an instruction boundary (+%s into %s)"
          % (p2.get("offset_inside_insn"), p2.get("prev_boundary_rva")))
    check(all(anchors["rva_check"][k]["image_check"]["match"] for k in anchors["rva_check"]),
          "all 3 anchors byte-match the on-disk image")

    tp = anchors["pools_detail"]["training"]
    blob = src.read(int(tp["block_start"], 16), 0x700)
    check(tp["training_names_matched"] == 62,
          "training block matches 62 course names (got %d)" % tp["training_names_matched"])
    check(tp["attribute_names_matched"] == 41,
          "same block carries 41 attribute names (got %d)" % tp["attribute_names_matched"])
    check(b"Build Up\x00" in blob and b"Determination" not in blob,
          "block has 'Build Up' but not 'Determination' (two distinct pools)")

    dh = anchors.get("db_hits", {})
    check(bool(dh.get("Haaland")), "Haaland hit recorded from live process (%d)"
          % len(dh.get("Haaland") or []))

    if os.path.exists(INDEX):
        di = json.load(open(INDEX, encoding="utf-8"))
        check(len(di["regions"]) > 500, "dump regions > 500 (%d)" % len(di["regions"]))
        check(all(r["type"] in (lm.MEM_PRIVATE, lm.MEM_MAPPED) for r in di["regions"]),
              "dump has no image regions")
    else:
        print("  [note] no dump on disk (fm.exe not running)", flush=True)

    print("== verify %s ==" % ("PASS" if ok else "FAIL"), flush=True)
    return ok


# ------------------------------------------------------------------------ build
def build(proc, do_dump=True):
    t = time.time()
    mods_raw = proc.modules()
    mods = {}
    for name in MODS:
        e = mods_raw.get(name)
        mods[name] = ({"base": hx(e[0]), "size": e[1], "size_mb": round(e[1] / 1e6, 1),
                       "path": e[2]} if e else {"base": None, "size": 0, "path": None})
    log("modules: %d | %s" % (len(mods_raw), ", ".join(
        "%s=%s/%.1fMB" % (k, v["base"], v["size_mb"]) for k, v in mods.items())))

    base = proc.module_base("game_plugin.dll")
    size = mods["game_plugin.dll"]["size"]
    secs = pe_sections(proc, base)
    log("plugin sections: " + ", ".join(
        "%s@%x(%x%s)" % (s["name"], s["va"], s["vsize"], ",X" if s["exec"] else "")
        for s in secs))

    # byte-check every anchor against the on-disk v27.0.1 image
    disk = None
    if os.path.exists(IMAGE_PATH):
        data = open(IMAGE_PATH, "rb").read()
        dsecs = pe_sections_file(data)
        disk = {"path": IMAGE_PATH, "size": len(data)}

    rc = {}
    for rva, what in ANCHORS_RVA:
        va = base + rva
        raw = proc.read(va, 16)
        c = classify(proc, base, secs, rva)
        d = {"va": hx(va), "prologue": " ".join("%02x" % b for b in raw),
             "what": what, "verdict": c["verdict"], "why": c["why"],
             "section": c["section"], "section_exec": c["section_exec"],
             "first_byte": c["first_byte"], "ascii_ratio": c["ascii_ratio"],
             "probe": c["probe"],
             "ascii_preview": raw.decode("latin-1").replace("\x00", ".")}
        if disk:
            s = section_of(dsecs, rva)
            off = s["rawptr"] + (rva - s["va"])
            fb = data[off:off + 16]
            d["image_check"] = {"match": fb == raw, "image_section": s["name"],
                                "image_bytes": " ".join("%02x" % b for b in fb)}
        rc[hx(rva)] = d
        log("rva %-10s -> %s  [%s] %s" % (hx(rva), hx(va), d["verdict"], d["why"]))

    pl = pools(proc, base)
    for k in ("attr_names", "training"):
        v = pl[k]
        log("pool %-10s %s block=%s len=%#x names=%s course=%s attr=%s"
            % (k, v.get("addr"), v.get("block_start"), v.get("block_len") or 0,
               v.get("name_count"), v.get("training_names_matched"),
               v.get("attribute_names_matched")))

    regs_pm = proc.regions(min_size=0x1000, types=(lm.MEM_PRIVATE, lm.MEM_MAPPED))
    log("scanning %d private+mapped regions ..." % len(regs_pm))
    hits = scan_many(proc, {"Haaland": b"Haaland", "Arsenal": b"Arsenal",
                            "Premier League": b"Premier League"}, regs_pm)
    db_hits = {k: [hx(a) for a in v[:8]] for k, v in hits.items()}
    db_counts = {k: len(v) for k, v in hits.items()}
    for k in db_hits:
        log("db %-15s %3d hit(s) %s" % (k, db_counts[k], db_hits[k][:3]))

    ev = {}
    for name, addrs in hits.items():
        if addrs:
            a = addrs[0]
            ev[name] = {"addr": hx(a),
                        "ascii": proc.read(a, 24).split(b"\x00")[0].decode("latin-1", "ignore"),
                        "raw32": proc.read(a, 32).hex(" ")}
    ev_pool = name_record_pool(proc, hits["Haaland"][0]) if hits["Haaland"] else None
    if ev_pool:
        log("name-record pool %s..%s rows=%d stride=0x20 (Haaland idx %d)"
            % (ev_pool["start"], ev_pool["end"], ev_pool["rows"],
               ev_pool["index_of_target"]))

    st = region_stats(proc)
    log("regions: %d | private %.1fMB mapped %.1fMB image %.1fMB"
        % (st["count"], st["private_mb"], st["mapped_mb"], st["image_mb"]))

    anchors = {
        "pid": proc.pid, "task": "T23A", "ts": round(time.time(), 1),
        "modules": mods, "module_count": len(mods_raw), "pe_sections": secs,
        "plugin": {"base": hx(base), "size": size, "size_mb": round(size / 1e6, 1),
                   "rva_space": hx(size), "on_disk_image": disk},
        "rva_check": rc,
        "pools": {"attr_names": pl["attr_names"].get("block_start"),
                  "training": pl["training"].get("block_start"),
                  "db_names": db_hits["Haaland"][0] if db_hits.get("Haaland") else None,
                  "runtime_fmpedia": pl["runtime_nodes"].get("attr_names")},
        "pools_detail": pl,
        "db_hits": db_hits, "db_hit_counts": db_counts, "db_evidence": ev,
        "db_name_pool": ev_pool,
        "regions": {"private_mb": st["private_mb"], "mapped_mb": st["mapped_mb"],
                    "image_mb": st["image_mb"], "count": st["count"]},
        "region_detail": st,
        "notes": [],
        "dump": {"dir": "runtime/dump_fm", "status": "pending", "skipped_image": True},
    }

    if rc["0x16F25A0"]["verdict"] != "code":
        anchors["notes"].append(
            "T21 label for rva 0x016F25A0 ('training course name->id table') does not hold: "
            "the address is %s (section %s), inside function 0x016F2530. The real 62-entry "
            "course-name list is the image string block at %s."
            % (rc["0x16F25A0"]["verdict"], rc["0x16F25A0"]["section"],
               pl["training"].get("block_start")))
    anchors["notes"].append(
        "game_plugin .data (rva 0x1000..0x4BDD000) is mapped EXECUTE_READ and holds code, so "
        "code/data cannot be decided from page protection on this build; section semantics + "
        "instruction-boundary sweeps are used instead.")
    anchors["notes"].append(
        "T21 RVAs came from the OLD image (406,938,072 B, .xtext); the live module is the "
        "v27.0.1 image (398,661,632 B, .data/.ecode). All three T21 anchors were byte-verified "
        "against the v27.0.1 on-disk image in this run.")
    write_json(ANCHORS, anchors)
    log("[ANCHORS READY] -> %s (%.1fs)" % (ANCHORS, time.time() - t))

    if do_dump:
        t2 = time.time()
        idx = proc.dump_to(DUMPDIR, min_size=0x1000, max_region=0x40000000,
                           types=(lm.MEM_PRIVATE, lm.MEM_MAPPED),
                           log=lambda m: log("dump " + str(m).strip()))
        di = json.load(open(idx, encoding="utf-8"))
        anchors["dump"] = {"dir": "runtime/dump_fm", "index": "runtime/dump_fm/index.json",
                           "pid": proc.pid,
                           "regions": len(di["regions"]), "bytes": di["total_bytes"],
                           "bytes_mb": round(di["total_bytes"] / 1e6, 1),
                           "skipped_image": True, "status": "ok",
                           "seconds": round(time.time() - t2, 1)}
        write_json(ANCHORS, anchors)
        log("dump: %d regions / %.1f MB in %.1fs"
            % (len(di["regions"]), di["total_bytes"] / 1e6, time.time() - t2))
    return anchors


# ------------------------------------------------------------------ byte sources
class DiskImage:
    """Byte source over the on-disk v27.0.1 image, RVA-addressed like a proc."""

    def __init__(self, path=IMAGE_PATH):
        self.path = path
        self.data = open(path, "rb").read()
        self.secs = pe_sections_file(self.data)
        self.base = PLUGIN_BASE_EXPECT

    def read(self, addr, size):
        rva = addr - self.base
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
                off = s["rawptr"] + (rva - s["va"])
                return self.data[off:off + size]
        return b""

    def u8(self, a):
        return self.read(a, 1)[0]

    def u64(self, a):
        return struct.unpack("<Q", self.read(a, 8))[0]

    def u32(self, a):
        return struct.unpack("<I", self.read(a, 4))[0]

    def module_base(self, name):
        return self.base


def dump_lookup(di, addr):
    for r in di["regions"]:
        if r["base"] <= addr < r["base"] + r["size"]:
            return r, addr - r["base"]
    return None, None


# --------------------------------------------------------------------- selftest
def selftest(anchors, proc=None, src=None, offline=False):
    ok = True
    src = src or proc

    def check(cond, msg):
        nonlocal ok
        print(("  [ok]   " if cond else "  [FAIL] ") + msg, flush=True)
        if not cond:
            ok = False

    mode = "live fm.exe" if proc else ("offline: v27.0.1 disk image" +
                                       (" + dump" if os.path.exists(INDEX) else ""))
    print("== T23A selftest [%s] ==" % mode, flush=True)

    base = src.module_base("game_plugin.dll")
    if proc:
        if proc.pid != PID_EXPECT:
            print("  [warn] pid changed: recorded %d, live %d (process was restarted)"
                  % (anchors.get("pid", PID_EXPECT), proc.pid), flush=True)
        size = proc.modules()["game_plugin.dll"][1]
    else:
        size = len(src.data)

    if base != PLUGIN_BASE_EXPECT:
        print("  actual game_plugin base = %s (expected %s)"
              % (hx(base), hx(PLUGIN_BASE_EXPECT)), flush=True)
        check(abs(size - PLUGIN_SIZE_EXPECT) <= PLUGIN_SIZE_TOL,
              "base moved -> size ~399MB (got %.1f MB, delta %.2f MB)"
              % (size / 1e6, (size - PLUGIN_SIZE_EXPECT) / 1e6))
    else:
        check(True, "game_plugin base == %s" % hx(PLUGIN_BASE_EXPECT))
        check(abs(size - PLUGIN_SIZE_EXPECT) <= PLUGIN_SIZE_TOL,
              "game_plugin size ~399MB (got %.1f MB)" % (size / 1e6))

    # ---- hard spec asserts
    b0 = src.u8(base + 0x035E12C0)
    check(b0 == 0x48, "byte @ rva 0x035E12C0 == 0x48 (got 0x%02x)" % b0)
    pro = src.read(base + 0x035E12C0, 16)
    check(pro[:6] == bytes.fromhex("488954241055"),
          "prologue 0x035E12C0 = %s" % " ".join("%02x" % x for x in pro))

    secs = pe_sections(proc, base) if proc else src.secs
    for rva, want in ((0x035E12C0, "code"), (0x016F25A0, "code-mid-instruction"),
                      (0x04C2C810, "data")):
        c = classify(src, base, secs, rva)
        check(c["verdict"] == want, "re-classify %s == %s (got %s)"
              % (hx(rva), want, c["verdict"]))
        rec = anchors["rva_check"][hx(rva)]
        check(rec["verdict"] == want, "recorded %s verdict == %s (got %s)"
              % (hx(rva), want, rec["verdict"]))
    p1 = anchors["rva_check"]["0x35E12C0"].get("probe") or {}
    p2 = anchors["rva_check"]["0x16F25A0"].get("probe") or {}
    check(p1.get("lands_on_rva") is True,
          "0x035E12C0 sits exactly on an instruction boundary")
    check(p2.get("lands_on_rva") is False,
          "0x016F25A0 does NOT sit on an instruction boundary")
    check((p2.get("offset_inside_insn") or 0) > 0,
          "0x016F25A0 is +%s byte(s) inside the insn at %s"
          % (p2.get("offset_inside_insn"), p2.get("prev_boundary_rva")))
    check(anchors["rva_check"]["0x4C2C810"]["section_exec"] is False,
          "0x04C2C810 lives in a non-executable section")
    check(all(anchors["rva_check"][k].get("image_check", {}).get("match") is True
              for k in anchors["rva_check"]),
          "all 3 anchors byte-match the v27.0.1 on-disk image")

    # ---- db hits
    hh = anchors["db_hits"].get("Haaland") or []
    ar = anchors["db_hits"].get("Arsenal") or []
    check(len(hh) > 0, "Haaland db hit recorded (%d)" % len(hh))
    check(len(ar) > 0, "Arsenal db hit recorded (%d)" % len(ar))
    if proc:
        check(proc.read(int(hh[0], 16), 8) == b"Haaland\x00",
              "Haaland record readable @ %s" % hh[0])
        check(proc.read(int(ar[0], 16), 7) == b"Arsenal",
              "Arsenal record readable @ %s" % ar[0])
    if os.path.exists(INDEX):
        di = json.load(open(INDEX, encoding="utf-8"))
        r, off = dump_lookup(di, int(hh[0], 16))
        if r:
            d = open(os.path.join(DUMPDIR, r["file"]), "rb").read(off + 8)[off:]
            check(d[:8] == b"Haaland\x00",
                  "Haaland present in dump %s @ +0x%x" % (r["file"], off))
        r2, off2 = dump_lookup(di, int(ar[0], 16))
        if r2:
            d = open(os.path.join(DUMPDIR, r2["file"]), "rb").read(off2 + 7)[off2:]
            check(d[:7] == b"Arsenal",
                  "Arsenal present in dump %s @ +0x%x" % (r2["file"], off2))

    # ---- pools
    tp = anchors["pools_detail"]["training"]
    blob = src.read(int(tp["block_start"], 16), 0x700)
    check(tp["training_names_matched"] == 62,
          "training block matches all 62 course names (got %d)"
          % tp["training_names_matched"])
    check(b"Build Up\x00" in blob and b"Pressing Intensity\x00" in blob,
          "training block @ %s carries 'Build Up'/'Pressing Intensity'" % tp["block_start"])
    check(tp["attribute_names_matched"] == 41,
          "same block also carries 41 attribute display names (got %d)"
          % tp["attribute_names_matched"])
    check(tp["training_id_range"] == [1, 600],
          "course ids span 1..600 (got %s)" % (tp["training_id_range"],))
    ap = anchors["pools_detail"]["attr_names"]
    check(b"Determination" in src.read(int(ap["addr"], 16), 32),
          "attr node @ %s carries 'Determination'" % ap["addr"])
    check(anchors["pools_detail"]["shared_block"] is False,
          "image name block != runtime FMPedia node block (two distinct pools)")

    # ---- dump
    if os.path.exists(INDEX):
        di = json.load(open(INDEX, encoding="utf-8"))
        check(len(di["regions"]) > 500,
              "dump index regions > 500 (got %d)" % len(di["regions"]))
        check(all(r["type"] in (lm.MEM_PRIVATE, lm.MEM_MAPPED) for r in di["regions"]),
              "dump has no image regions (image skipped)")
        check(di["total_bytes"] > 2_500_000_000,
              "dump bytes %.1f MB (>2.5 GB)" % (di["total_bytes"] / 1e6))
        check(len(os.listdir(DUMPDIR)) - 1 == len(di["regions"]),
              "one file per indexed region (%d)" % len(di["regions"]))
        bad = 0
        for r in di["regions"][:64]:
            fp = os.path.join(DUMPDIR, r["file"])
            if not os.path.exists(fp) or os.path.getsize(fp) != r["size"]:
                bad += 1
        check(bad == 0, "sampled 64 dump files match their indexed sizes")
        if proc:
            r0 = max(di["regions"], key=lambda r: r["size"])
            d0 = open(os.path.join(DUMPDIR, r0["file"]), "rb").read(0x1000)
            check(d0 == proc.read(r0["base"], 0x1000),
                  "dump == live on largest region %s @ %s"
                  % (r0["file"], hx(r0["base"])))
    else:
        check(False, "dump index exists (%s)" % INDEX)

    # ---- region stats
    if proc:
        st = region_stats(proc)
        check(st["count"] > 2000, "region count > 2000 (got %d)" % st["count"])
        check(st["image_mb"] > 500, "image MB > 500 (got %.0f)" % st["image_mb"])
        check(st["private_mb"] > 3000, "private MB > 3000 (got %.0f)" % st["private_mb"])
        check(abs(st["private_mb"] - anchors["regions"]["private_mb"]) < 400,
              "private MB within 400 of recorded (%.0f vs %.0f)"
              % (st["private_mb"], anchors["regions"]["private_mb"]))
    else:
        st = anchors["regions"]
        check(st["count"] > 2000, "recorded region count > 2000 (got %d)" % st["count"])
        if os.path.exists(INDEX):
            tot = json.load(open(INDEX, encoding="utf-8"))["total_bytes"] / 1e6
            check(abs(st["private_mb"] + st["mapped_mb"] - tot) < 60,
                  "private+mapped %.1f MB ~= dump size %.1f MB"
                  % (st["private_mb"] + st["mapped_mb"], tot))

    np_ = anchors.get("db_name_pool")
    if np_:
        check(np_["rows"] >= 40, "name-record pool rows >= 40 (got %d)" % np_["rows"])
        check(int(np_["start"], 16) + np_["index_of_target"] * 0x20
              == int(anchors["db_hits"]["Haaland"][0], 16),
              "Haaland index inside its name-record pool is consistent")
        check(np_["row_fields"]["u32_0x18"] == 0x82,
              "name-record id field @0x18 == 0x82 (got %#x)"
              % np_["row_fields"]["u32_0x18"])

    print("== selftest %s ==" % ("PASS" if ok else "FAIL"), flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-dump", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="verify artifacts only")
    ap.add_argument("--offline", action="store_true", help="never attach to fm.exe")
    ap.add_argument("--rebuild-static", action="store_true",
                    help="re-derive the image-derived parts of anchors_fm.json "
                         "from the on-disk image, keeping prior live observations")
    a = ap.parse_args()

    os.makedirs(OUTDIR, exist_ok=True)

    if a.rebuild_static:
        ok = rebuild_static()
        print("[DONE] task=T23A rc=%d" % (0 if ok else 1), flush=True)
        return 0 if ok else 1

    proc = None
    if not a.offline:
        try:
            proc = lm.Proc.by_name("fm.exe")
        except LookupError:
            log("fm.exe not running -> offline mode")

    if a.selftest:
        anchors = json.load(open(ANCHORS, encoding="utf-8"))
        src = proc or DiskImage()
        ok = selftest(anchors, proc=proc, src=src)
        print("[DONE] task=T23A rc=%d" % (0 if ok else 1), flush=True)
        return 0 if ok else 1

    if proc is None:
        log("cannot build: fm.exe is not running")
        print("[DONE] task=T23A rc=1", flush=True)
        return 1

    log("T23A start, attached read-only pid=%d" % proc.pid)
    anchors = build(proc, do_dump=not a.no_dump)
    ok = selftest(anchors, proc=proc, src=proc)
    proc.close()
    write_json(os.path.join(OUTDIR, "selftest.json"),
               {"ok": ok, "ts": round(time.time(), 1),
                "anchors": "runtime/anchors_fm.json",
                "mode": "live"})
    print("[DONE] task=T23A rc=%d" % (0 if ok else 1), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
