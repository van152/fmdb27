#!/usr/bin/env python3
"""Read-only static triage of FM24's existing IDA database for save loading."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDA_HOME = Path(r"<ida-root> Professional 9.4")
os.environ["IDADIR"] = str(IDA_HOME)
sys.dont_write_bytecode = True
sys.path.insert(0, str(IDA_HOME / "idalib" / "python"))

import idapro  # noqa: E402
import ida_auto  # noqa: E402
import ida_bytes  # noqa: E402
import ida_funcs  # noqa: E402
import ida_hexrays  # noqa: E402
import ida_idaapi  # noqa: E402
import ida_segment  # noqa: E402
import idautils  # noqa: E402
import idc  # noqa: E402

DB = ROOT / "ida" / "fm.i64"
OUT = ROOT / "reports" / "save_decode" / "ida"


def func_record(ea: int) -> dict[str, object] | None:
    f = ida_funcs.get_func(ea)
    if not f:
        return None
    return {"start": hex(f.start_ea), "name": ida_funcs.get_func_name(f.start_ea)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    idapro.enable_console_messages(True)
    rc = idapro.open_database(str(DB), False)
    if rc:
        raise RuntimeError(f"IDA open_database returned {rc}")
    ida_auto.enable_auto(False)

    segments = []
    for i in range(ida_segment.get_segm_qty()):
        seg = ida_segment.getnseg(i)
        segments.append({"name": ida_segment.get_segm_name(seg),
                         "start": seg.start_ea, "end": seg.end_ea,
                         "class": ida_segment.get_segm_class(seg)})

    # Explicit format and checksum constants. Addresses are VAs from IDA.
    patterns = {
        "fmf_magic": bytes.fromhex("0201666d662e080000"),
        "zstd_magic": bytes.fromhex("28b52ffd"),
        "tad_magic": bytes.fromhex("03017461642e"),
        "tmc_magic": bytes.fromhex("0301746d632e"),
        "small_object_pool": b"SMALL_OBJECT_POOL",
        "xxh32_prime1": bytes.fromhex("b179379e"),
        "xxh32_prime2": bytes.fromhex("77caeb85"),
        "xxh32_prime3": bytes.fromhex("3daeb2c2"),
        "xxh64_prime2_low": bytes.fromhex("4febd4273daeb2c2"),
        "crc32_ieee_poly": bytes.fromhex("2083b8ed"),
        "crc32c_poly": bytes.fromhex("783bf682"),
        "adler32_modulus": bytes.fromhex("f1ff"),
    }
    constant_hits = {}
    constant_functions: dict[int, dict[str, object]] = {}
    for label, pattern in patterns.items():
        hits = []
        for seg in segments:
            start, end = int(seg["start"]), int(seg["end"])
            ea = ida_bytes.find_bytes(pattern, start, range_end=end)
            while ea != ida_idaapi.BADADDR:
                xrefs = []
                for x in idautils.XrefsTo(ea):
                    ref = func_record(x.frm)
                    if ref:
                        xrefs.append({"from": hex(x.frm), "function": ref})
                owner = func_record(ea)
                if (owner and label in ("zstd_magic", "xxh32_prime1", "xxh32_prime2",
                                         "xxh32_prime3", "xxh64_prime2_low", "crc32_ieee_poly")
                        and 0x145250000 <= ea < 0x145300000):
                    constant_functions[int(owner["start"], 16)] = owner
                hits.append({"va": hex(ea), "segment": seg["name"], "xrefs": xrefs[:30],
                             "containing_function": owner})
                ea = ida_bytes.find_bytes(pattern, ea + 1, range_end=end)
        constant_hits[label] = hits[:200]

    disasm_windows = []
    disasm_targets = [0x1452A5DD0, 0x1452A6080, 0x1452A6935, 0x1452AE890, 0x1452AF767]
    for label in ("zstd_magic", "xxh32_prime2", "xxh32_prime3", "crc32_ieee_poly"):
        disasm_targets.extend(int(hit["va"], 16) for hit in constant_hits[label][:20])
    for target in sorted(set(disasm_targets)):
        start, end = max(0x140000000, target - 0x28), target + 0x30
        lines = []
        for ea in idautils.Heads(start, end):
            text = idc.generate_disasm_line(ea, 0) or ""
            if text:
                size = max(1, min(16, ida_bytes.get_item_size(ea)))
                raw = ida_bytes.get_bytes(ea, size) or b""
                lines.append({"va": hex(ea), "bytes": raw.hex(), "disasm": text})
        disasm_windows.append({"target": hex(target), "lines": lines})

    pointer_targets = {
        "zstd_stream_decoder": 0x1452AE890,
        "zstd_frame_decoder": 0x1452A6080,
        "zstd_header_parser": 0x1452A5DD0,
        "xxh_checksum_finalizer": 0x145293DB0,
    }
    function_pointer_hits = {}
    for label, target in pointer_targets.items():
        pattern = target.to_bytes(8, "little")
        hits = []
        for seg in segments:
            start, end = int(seg["start"]), int(seg["end"])
            ea = ida_bytes.find_bytes(pattern, start, range_end=end)
            while ea != ida_idaapi.BADADDR:
                refs = [{"from": hex(x.frm), "function": func_record(x.frm)}
                        for x in idautils.XrefsTo(ea)]
                hits.append({"va": hex(ea), "segment": seg["name"], "xrefs": refs[:20]})
                ea = ida_bytes.find_bytes(pattern, ea + 1, range_end=end)
        function_pointer_hits[label] = hits[:100]

    keyword_set = ("save", "load", "memory", "pool", "database", "game_db",
                   "fmf", "tad.", "zstd", "crc", "checksum", "hash", "corrupt", "version",
                   "archive", "stream", "serializer", "summary", "game_info")
    string_hits = []
    string_counts = {key: 0 for key in keyword_set}
    relevant_functions: dict[int, dict[str, object]] = {}
    strings = idautils.Strings()
    strings.setup()
    for item in strings:
        text = str(item)
        lowered = text.lower()
        matched = [key for key in keyword_set if key in lowered]
        if not matched:
            continue
        for key in matched:
            string_counts[key] += 1
        refs = []
        for x in idautils.XrefsTo(item.ea):
            rec = func_record(x.frm)
            if rec:
                refs.append({"from": hex(x.frm), "function": rec})
                relevant_functions[int(rec["start"], 16)] = rec
        string_hits.append({"va": hex(item.ea), "text": text[:1000],
                            "matched_keywords": matched, "xrefs": refs[:40]})

    named_functions = []
    function_keyword_set = ("zstd", "xxh", "crc32", "adler", "fmf", "tad", "memory_pool",
                            "save_game", "savegame", "load_game", "loadgame", "serialize")
    for ea in idautils.Functions():
        name = ida_funcs.get_func_name(ea)
        low = name.lower()
        if any(key in low for key in function_keyword_set):
            named_functions.append({"va": hex(ea), "name": name})

    # RTTI xrefs are attached to MSVC TypeDescriptor headers, 16 bytes before the name.
    rtti_refs = []
    structural_string_refs = []
    for hit in string_hits:
        text = hit["text"]
        low = text.lower()
        if any(key in low for key in ("zstd_input_stream", "zstd_seekable", "game_db_record",
                                      "game_database_record", "save_system", "load_game_finished",
                                      "save_game_summary", "small_object_pool",
                                      "invalid memory pool code")):
            ea = int(hit["va"], 16)
            probes = []
            for address in (ea, ea - 8, ea - 16, ea - 24, ea - 32):
                refs = []
                for x in idautils.XrefsTo(address):
                    refs.append({"from": hex(x.frm), "function": func_record(x.frm)})
                probes.append({"target": hex(address), "xrefs": refs[:40]})
            structural_string_refs.append({"va": hit["va"], "text": text,
                                           "address_xrefs": probes})
            if ("zstd_input_stream" in low or "zstd_seekable" in low or "game_db_record" in low
                    or "game_database_record" in low or "save_system" in low
                    or "load_game_finished" in low):
                rtti_refs.append(structural_string_refs[-1])

    class_rva_hits = {}
    for hit in rtti_refs:
        text = hit["text"].lower()
        if not any(key in text for key in ("zstd_input_stream", "game_db_record",
                                           "game_database_record", "save_system",
                                           "load_game_finished")):
            continue
        name_ea = int(hit["va"], 16)
        descriptor_ea = name_ea - 16
        rva_pattern = (descriptor_ea - 0x140000000).to_bytes(4, "little")
        hits = []
        for seg in segments:
            start, end = int(seg["start"]), int(seg["end"])
            ea = ida_bytes.find_bytes(rva_pattern, start, range_end=end)
            while ea != ida_idaapi.BADADDR:
                raw = ida_bytes.get_bytes(max(start, ea - 12), 40) or b""
                refs = [{"from": hex(x.frm), "function": func_record(x.frm)}
                        for x in idautils.XrefsTo(ea)]
                hits.append({"va": hex(ea), "segment": seg["name"],
                             "bytes_around": raw.hex(), "xrefs": refs[:20]})
                ea = ida_bytes.find_bytes(rva_pattern, ea + 1, range_end=end)
        class_rva_hits[hit["text"]] = hits[:100]

    # Decompile functions that reference high-value memory-pool/save strings, and
    # functions containing Zstd/XXH/checksum code constants.
    selected = dict(constant_functions)
    for hit in string_hits:
        low = hit["text"].lower()
        if "small_object_pool" in low or "memory pool" in low or "memory_pools" in low:
            for ref in hit["xrefs"]:
                selected[int(ref["function"]["start"], 16)] = ref["function"]
    decompilations = []
    if ida_hexrays.init_hexrays_plugin():
        for ea, rec in sorted(selected.items()):
            try:
                text = str(ida_hexrays.decompile(ea))
            except Exception as exc:  # keep partial static evidence if one function fails
                text = f"DECOMPILATION ERROR: {type(exc).__name__}: {exc}"
            target = OUT / f"{ea:x}.c"
            target.write_text(text, encoding="utf-8")
            decompilations.append({"va": hex(ea), "name": rec["name"],
                                   "file": str(target.relative_to(ROOT)),
                                   "text": text[:30000]})

    result = {
        "database": str(DB),
        "imagebase": "0x140000000 (PE OptionalHeader.ImageBase)",
        "segments": [{"name": x["name"], "start": hex(int(x["start"])),
                      "end": hex(int(x["end"])), "class": x["class"]} for x in segments],
        "format_and_checksum_constant_hits": constant_hits,
        "compression_constant_functions": [
            {"va": hex(ea), "name": rec["name"], "file": str((OUT / f"{ea:x}.c").relative_to(ROOT))}
            for ea, rec in sorted(selected.items()) if ea in constant_functions
        ],
        "structural_string_refs": structural_string_refs,
        "rtti_refs": rtti_refs,
        "class_type_descriptor_rva_hits": class_rva_hits,
        "disasm_windows": disasm_windows,
        "function_pointer_hits": function_pointer_hits,
        "string_keyword_counts": string_counts,
        "strings": string_hits,
        "named_function_matches": named_functions,
        "memory_pool_decompilations": decompilations,
        "all_string_match_count": len(string_hits),
        "function_count_scanned": len(list(idautils.Functions())),
        "note": "Static IDA database inspection only; no game process launched.",
    }
    result_path = OUT / "probe.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    idapro.close_database(False)
    print(f"Saved {result_path}; strings={len(string_hits)} funcs={len(named_functions)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
