#!/usr/bin/env python3
"""Direct-call reachability over a PE, independent of any IDA database state.

Builds a caller -> callee graph from ``E8 rel32`` call instructions inside the PE
unwind-table function ranges and answers "is function B reachable from function A
and through which path". Only direct calls are covered: indirect calls through
vtables/function pointers are invisible, and a missing path is therefore **not**
evidence of absence (state that explicitly when quoting results).

Usage:
    python -I scripts/pe_call_graph.py --from 0x1431FCE00 --to 0x1418BDB40 --depth 6
    python -I scripts/pe_call_graph.py --from 0x1431EDB10 --to 0x1418C0110,0x1418BF390

Output: JSON + stdout path listing under reports/save_decode/ida/xref_scan/.

Exit codes: 0 = completed, 2 = usage / input error.
"""
from __future__ import annotations

import argparse
import bisect
import json
import struct
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CODE_FLAG = 0x00000020


def pe_layout(path: Path):
    data = path.read_bytes()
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
        sections.append({"name": name, "va": vaddr, "vsize": vsize, "raw": rawptr,
                         "rawsize": rawsize, "chars": chars})
        cursor += 40
    return data, image_base, sections


def unwind_records(data: bytes, path: Path, image_base: int) -> list[tuple[int, int, int]]:
    import pefile
    pe = pefile.PE(str(path), fast_load=True)
    directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    return sorted(struct.iter_unpack("<III", pe.get_data(directory.VirtualAddress,
                                                        directory.Size)))


def scan_calls(data: bytes, image_base: int, sections, records) -> dict[int, list[int]]:
    starts = [r[0] for r in records]
    starts_set = set(starts)
    graph: dict[int, list[int]] = {}
    for sec in sections:
        if not int(sec["chars"]) & CODE_FLAG:
            continue
        raw, rawsize, sec_va = int(sec["raw"]), int(sec["rawsize"]), int(sec["va"])
        block = data[raw : raw + rawsize]
        for i in range(len(block) - 4):
            if block[i] != 0xE8:
                continue
            disp = struct.unpack_from("<i", block, i + 1)[0]
            landing_rva = sec_va + i + 5 + disp
            if landing_rva not in starts_set:
                continue
            caller_rva = bisect.bisect_right(starts, sec_va + i) - 1
            if caller_rva < 0:
                continue
            rec = records[caller_rva]
            if not (rec[0] <= sec_va + i < rec[1]):
                continue
            graph.setdefault(rec[0] + image_base, []).append(landing_rva + image_base)
    for key in graph:
        graph[key] = sorted(set(graph[key]))
    return graph


def shortest_paths(graph: dict[int, list[int]], source: int, targets: set[int],
                   depth: int) -> dict[int, list[int] | None]:
    parents: dict[int, int] = {}
    seen = {source}
    queue = deque([(source, 0)])
    found: dict[int, int] = {}
    while queue:
        node, level = queue.popleft()
        if level >= depth:
            continue
        for child in graph.get(node, ()):
            if child in seen:
                continue
            seen.add(child)
            parents[child] = node
            if child in targets:
                found.setdefault(child, level + 1)
            queue.append((child, level + 1))
    result: dict[int, list[int] | None] = {}
    for target in sorted(targets):
        if target == source:
            result[target] = [source]
            continue
        if target not in found:
            result[target] = None
            continue
        path = [target]
        while path[-1] != source:
            path.append(parents[path[-1]])
        result[target] = list(reversed(path))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="PE direct-call reachability probe")
    parser.add_argument("--pe", default="input/fm.exe")
    parser.add_argument("--from", dest="sources", required=True, help="comma-separated hex VAs")
    parser.add_argument("--to", dest="targets", required=True, help="comma-separated hex VAs")
    parser.add_argument("--depth", type=int, default=6, help="max path depth (default 6)")
    parser.add_argument("--out", default="reports/save_decode/ida/xref_scan")
    args = parser.parse_args()

    pe_path = Path(args.pe)
    if not pe_path.is_absolute():
        pe_path = ROOT / pe_path
    if not pe_path.is_file():
        print(f"error: PE not found: {pe_path}", file=sys.stderr)
        return 2
    out_dir = (ROOT / args.out).resolve()
    if not out_dir.is_relative_to(ROOT):
        print("error: --out must stay inside the workspace", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    data, image_base, sections = pe_layout(pe_path)
    records = unwind_records(data, pe_path, image_base)
    print(f"{pe_path.name}: image base {image_base:#x}, {len(records)} unwind functions",
          flush=True)
    graph = scan_calls(data, image_base, sections, records)
    edges = sum(len(v) for v in graph.values())
    print(f"graph: {len(graph)} callers, {edges} direct-call edges", flush=True)

    sources = [int(t, 16) for t in args.sources.replace(" ", "").split(",") if t]
    targets = {int(t, 16) for t in args.targets.replace(" ", "").split(",") if t}
    report = {"pe": str(pe_path), "depth": args.depth, "edges": edges,
              "note": ("direct E8 rel32 calls only; indirect/virtual calls are not covered, "
                       "so a missing path is not proof of absence"),
              "queries": []}
    for source in sources:
        paths = shortest_paths(graph, source, targets, args.depth)
        entry = {"source": hex(source), "targets": {
            hex(t): ([hex(x) for x in p] if p else None) for t, p in paths.items()}}
        report["queries"].append(entry)
        print(f"from {hex(source)}:", flush=True)
        for target, path in paths.items():
            if path is None:
                print(f"   {hex(target)}: no path within depth {args.depth}", flush=True)
            else:
                print(f"   {hex(target)}: depth {len(path) - 1} -> "
                      + " -> ".join(hex(x) for x in path), flush=True)

    path = out_dir / f"{pe_path.stem}-call-graph.json"
    existing = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    existing.update(report)
    path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("report:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
