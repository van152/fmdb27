#!/usr/bin/env python3
"""IDB-independent xref scan for a PE (FM24 fm.exe / editor.exe).

Finds every reference to a target VA by byte scanning instead of relying on a
possibly incomplete IDA analysis state:

* ``call rel32`` (``E8``) and ``jmp rel32`` (``E9``) straight at the target,
* any 32-bit RIP-relative displacement whose resolved address equals the target
  (covers ``lea``/``mov``/``cmp``/... references and MSVC ``??_R`` pointer tables
  addressed via RIP),
* the absolute 8-byte little-endian pointer value inside data sections
  (vftables, call tables, RTTI structures).

Function bounds come from the PE unwind table (``focus_disasm``) so no IDA
database is required. Output is JSON written below ``reports/save_decode/ida/``
(or ``--out``); the input binaries are only read.

Usage:
    python -I scripts/pe_xref_scan.py --targets 0x1418BDB40,0x1418BF390
    python -I scripts/pe_xref_scan.py --pe input/editor.exe --targets 0x140067A80

Exit codes: 0 = scan completed, 2 = usage / input error.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SECTION_EXEC = 0x20000000
SECTION_READ = 0x40000000


def pe_sections(data: bytes) -> tuple[int, list[dict[str, int | str]]]:
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off : pe_off + 4] != b"PE\0\0":
        raise ValueError("not a PE image")
    nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    image_base = struct.unpack_from("<Q", data, pe_off + 24 + 24)[0]
    sections = []
    cursor = pe_off + 24 + opt_size
    for _ in range(nsec):
        name = data[cursor : cursor + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, cursor + 8)
        chars = struct.unpack_from("<I", data, cursor + 36)[0]
        sections.append({"name": name, "va": vaddr, "vsize": vsize,
                         "raw": rawptr, "rawsize": rawsize, "chars": chars})
        cursor += 40
    return image_base, sections


def owner(va: int, image_base: int, records: list[tuple[int, int, int]]) -> dict | None:
    import bisect
    starts = [r[0] for r in records]
    index = bisect.bisect_right(starts, va - image_base) - 1
    if index >= 0:
        rec = records[index]
        if rec[0] <= va - image_base < rec[1]:
            return {"start": hex(rec[0] + image_base), "end": hex(rec[1] + image_base)}
    return None


def load_unwind(pe_path: Path, image_base: int) -> list[tuple[int, int, int]]:
    try:
        import pefile
        pe = pefile.PE(str(pe_path), fast_load=True)
        directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        return sorted(struct.iter_unpack("<III", pe.get_data(directory.VirtualAddress,
                                                             directory.Size)))
    except Exception:
        return []


def main() -> int:
    parser = argparse.ArgumentParser(description="IDB-independent PE xref scan")
    parser.add_argument("--pe", default="input/fm.exe", help="PE to scan (default input/fm.exe)")
    parser.add_argument("--targets", default="",
                        help="comma-separated target VAs (hex)")
    parser.add_argument("--callees", default="",
                        help="comma-separated function VAs whose direct E8 call targets are listed")
    parser.add_argument("--out", default="reports/save_decode/ida/xref_scan",
                        help="output directory (inside the workspace)")
    parser.add_argument("--max-section-bytes", type=int, default=512 * 1024 * 1024,
                        help="skip executable sections larger than this (default 512 MiB; "
                             ".arch is 377 MiB and normally out of scope)")
    args = parser.parse_args()

    pe_path = Path(args.pe)
    if not pe_path.is_absolute():
        pe_path = ROOT / pe_path
    if not pe_path.is_file():
        print(f"error: PE not found: {pe_path}", file=sys.stderr)
        return 2
    out_dir = (ROOT / args.out).resolve()
    if not out_dir.is_relative_to(ROOT):
        print(f"error: --out must stay in the workspace: {out_dir}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        import numpy as np
    except ImportError:
        print("error: numpy is required for the vector scan", file=sys.stderr)
        return 2

    data = pe_path.read_bytes()
    image_base, sections = pe_sections(data)
    unwind = load_unwind(pe_path, image_base)
    print(f"{pe_path.name}: {len(data)} bytes, image base {image_base:#x}, "
          f"{len(sections)} sections, {len(unwind)} unwind records", flush=True)

    def sections_to_scan(executable: bool):
        for sec in sections:
            is_exec = bool(int(sec["chars"]) & SECTION_EXEC)
            if is_exec != executable:
                continue
            if not executable and int(sec["chars"]) & SECTION_EXEC:
                continue
            if executable and int(sec["rawsize"]) > args.max_section_bytes:
                print(f"  skipping {sec['name']} ({int(sec['rawsize'])} bytes > "
                      f"--max-section-bytes)", flush=True)
                continue
            raw, rawsize = int(sec["raw"]), int(sec["rawsize"])
            if rawsize:
                yield sec, data[raw : raw + rawsize]

    code_sections = list(sections_to_scan(True))
    data_sections = list(sections_to_scan(False))

    def phase_view(block: bytes, phase: int):
        """int32 view whose element k holds the 4 bytes at byte offset 4*k + phase."""
        tail = block[phase : phase + ((len(block) - phase) // 4) * 4]
        if len(tail) < 4:
            return np.zeros(0, dtype="<i4")
        return np.frombuffer(tail, dtype="<i4")

    callee_reports: dict[str, dict] = {}
    for text in args.callees.replace(" ", "").split(","):
        if not text:
            continue
        va = int(text, 16)
        rec = owner(va, image_base, unwind)
        if not rec:
            callee_reports[hex(va)] = {"error": "no unwind bounds for this VA"}
            continue
        start, end = int(rec["start"], 16), int(rec["end"], 16)
        block = data[start - image_base : end - image_base]
        targets_found: list[dict] = []
        for i in range(len(block) - 4):
            if block[i] != 0xE8:
                continue
            disp = struct.unpack_from("<i", block, i + 1)[0]
            landing = start + i + 5 + disp
            if start <= landing < end:
                continue  # intra-function call, keep the list readable
            targets_found.append({"call_va": hex(start + i), "target": hex(landing),
                                  "target_function": owner(landing, image_base, unwind)})
        callee_reports[hex(va)] = {"function": rec, "call_count": len(targets_found),
                                   "calls": targets_found}
        unique = sorted({c["target"] for c in targets_found})
        print(f"callees of {hex(va)}: {len(targets_found)} calls, {len(unique)} targets", flush=True)
        for call in targets_found[:40]:
            print("   ", json.dumps(call, ensure_ascii=False)[:180], flush=True)

    targets = [int(t, 16) for t in args.targets.replace(" ", "").split(",") if t]
    results: dict[str, dict] = {}
    for target in targets:
        rva = target - image_base
        hits: list[dict] = []
        # 1) direct call/jmp rel32 + 2) any RIP-relative displacement resolving to target
        for sec, block in code_sections:
            sec_va = int(sec["va"])
            img = np.frombuffer(block, dtype=np.uint8)
            for opcode, label in ((0xE8, "call"), (0xE9, "jmp")):
                idx = np.nonzero(img[:-4] == opcode)[0]
                for phase in range(4):
                    sel = idx[(idx + 1) % 4 == phase]
                    if not len(sel):
                        continue
                    disps = phase_view(block, phase)
                    k = (sel + 1 - phase) // 4
                    k = k[k < len(disps)]
                    sel = sel[: len(k)]
                    landing = (sec_va + sel.astype(np.int64) + 5
                               + disps[k].astype(np.int64))
                    for pos in sel[landing == rva][:32]:
                        va = image_base + sec_va + int(pos)
                        hits.append({"kind": label, "va": hex(va),
                                     "section": sec["name"],
                                     "bytes": block[int(pos) : int(pos) + 5].hex(),
                                     "function": owner(va, image_base, unwind)})
            for phase in range(4):
                disps = phase_view(block, phase).astype(np.int64)
                if not len(disps):
                    continue
                resolved = (sec_va + np.arange(len(disps), dtype=np.int64) * 4
                            + phase + 4 + disps)
                for k in np.nonzero(resolved == rva)[0][:32]:
                    pos = int(k) * 4 + phase
                    va = image_base + sec_va + pos
                    start = max(0, pos - 8)
                    hits.append({"kind": "rip-rel-disp", "va": hex(va),
                                 "section": sec["name"],
                                 "bytes": block[start : pos + 8].hex(),
                                 "window_start_va": hex(image_base + sec_va + start),
                                 "function": owner(va, image_base, unwind)})
        # 3) absolute 8-byte pointer in data sections
        for sec, block in data_sections:
            if len(block) < 8:
                continue
            pointers = np.frombuffer(block[: len(block) // 8 * 8], dtype="<u8")
            idx = np.nonzero(pointers == target)[0]
            for pos in idx[:32]:
                hits.append({"kind": "abs64-pointer",
                             "va": hex(image_base + int(sec["va"]) + int(pos) * 8),
                             "section": sec["name"], "function": None})
        results[hex(target)] = {"target": hex(target), "hit_count": len(hits), "hits": hits}
        print(f"target {hex(target)}: {len(hits)} hits", flush=True)
        for hit in hits[:12]:
            print("   ", json.dumps(hit, ensure_ascii=False)[:200], flush=True)

    path = out_dir / f"{pe_path.stem}-xref-scan.json"
    path.write_text(json.dumps({"pe": str(pe_path), "image_base": hex(image_base),
                                "scan_note": ("byte-level reference scan: direct E8/E9 rel32, any "
                                              "RIP-relative disp resolving to the target, and "
                                              "absolute 8-byte pointers in data sections"),
                                "callees": callee_reports,
                                "results": results}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    print("report:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
