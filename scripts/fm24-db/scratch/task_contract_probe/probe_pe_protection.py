#!/usr/bin/env python3
"""Is fm.exe (the game binary) packed or encrypted? Read-only probe.

Question: the repo has an IDA database for editor.exe only. To recover the
game-side logic (e.g. how the contract-length picker is built) one would have
to reverse fm.exe. Before spending that effort it matters whether fm.exe is
readable at all, or protected by a packer/cryptor.

This probe inspects both binaries at the PE level:
  * section table: name, virtual/raw size, Shannon entropy, characteristics
  * imports: does it have a normal import table or a stub?
  * signature strings for known protectors (VMProtect / Themida / Enigma / UPX)
  * overall file entropy and the fraction of the file that is high-entropy

Read-only; writes only its own JSON report beside this file.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(r"<work-root>/fm24/tools/python")))

import fm24_config as _cfg  # noqa: E402

import pefile  # noqa: E402  (vendored)

INPUT = Path(r"<work-root>/fm24/input")
OUT = Path(__file__).resolve().parent / "pe_protection_probe.json"

PROTECTOR_SIGS = [
    b"VMProtect", b".vmp0", b".vmp1", b"Themida", b"WinLicense", b"ENIGMA",
    b"UPX0", b"UPX1", b"UPX!", b"ASPack", b"PECompact", b"Obsidium",
    b"tElock", b"MPRESS", b"ExeCryptor", b"SmartAssembly",
]
# FM's own protection: the game ships with its own obfuscation; look for the
# typical markers of a custom protector instead of a commercial one.
CUSTOM_MARKERS = [b"Strawberry", b"strawberry", b"StrawberryGUI"]


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    freq = [0] * 256
    for b in data:
        freq[b] += 1
    n = len(data)
    ent = 0.0
    for f in freq:
        if f:
            p = f / n
            ent -= p * math.log2(p)
    return round(ent, 4)


def sample_entropy(data: bytes, block: int = 1 << 20, step: int = 1 << 20) -> float:
    """Entropy over sampled blocks (keeps a 491 MB file cheap)."""
    vals = []
    for off in range(0, len(data), step):
        vals.append(entropy(data[off:off + block]))
    return round(sum(vals) / len(vals), 4) if vals else 0.0


def probe(path: Path) -> dict:
    raw = path.read_bytes()
    pe = pefile.PE(data=raw, fast_load=False)

    sections = []
    for s in pe.sections:
        name = s.Name.rstrip(b"\x00").decode("latin1", "replace")
        data = s.get_data()
        sections.append({
            "name": name,
            "vsize": s.Misc_VirtualSize,
            "raw_size": s.SizeOfRawData,
            "entropy": entropy(data),
            "characteristics": hex(s.Characteristics),
            "executable": bool(s.Characteristics & 0x20000000),
        })

    imports = []
    if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        for entry in pe.DIRECTORY_ENTRY_IMPORT:
            dll = entry.dll.decode("latin1", "replace")
            names = []
            for imp in entry.imports[:6]:
                names.append(imp.name.decode("latin1", "replace") if imp.name else f"ord{imp.ordinal}")
            imports.append({"dll": dll, "count": len(entry.imports), "sample": names})

    sig_hits = {}
    for sig in PROTECTOR_SIGS + CUSTOM_MARKERS:
        if sig in raw:
            sig_hits[sig.decode("latin1", "replace")] = raw.count(sig)

    # printable ASCII ratio (a packed/encrypted blob is much less stringy)
    printable = sum(1 for b in raw[::16] if 32 <= b < 127)
    sampled = len(raw[::16])

    ep = pe.OPTIONAL_HEADER
    return {
        "file": path.name,
        "size_bytes": len(raw),
        "sha256_first16": None,
        "machine": hex(pe.FILE_HEADER.Machine),
        "timestamp": pe.FILE_HEADER.TimeDateStamp,
        "image_base": hex(ep.ImageBase),
        "entry_point": hex(ep.AddressOfEntryPoint),
        "subsystem": ep.Subsystem,
        "section_count": len(sections),
        "sections": sections,
        "import_dll_count": len(imports),
        "imports": imports[:40],
        "protector_signatures": sig_hits,
        "file_entropy_sampled": sample_entropy(raw),
        "printable_ascii_ratio_sampled": round(printable / sampled, 4) if sampled else None,
        "overlay_size": len(raw) - (pe.OPTIONAL_HEADER.SizeOfHeaders
                                    + sum(s.SizeOfRawData for s in pe.sections)),
    }


def main() -> int:
    report = {}
    for name in ("editor.exe", "fm.exe"):
        p = INPUT / name
        if not p.exists():
            report[name] = {"error": "missing"}
            continue
        print(f"probing {name} ...", flush=True)
        report[name] = probe(p)
        r = report[name]
        print(f"  size={r['size_bytes']:,} sections={r['section_count']} "
              f"imports={r['import_dll_count']} entropy={r['file_entropy_sampled']} "
              f"ascii_ratio={r['printable_ascii_ratio_sampled']}")
        for s in r["sections"]:
            print(f"    {s['name']:<10} raw={s['raw_size']:>12,} vsize={s['vsize']:>12,} "
                  f"entropy={s['entropy']:>7} exec={s['executable']}")
        print(f"    protector_sigs={r['protector_signatures']}")

    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nreport -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
