#!/usr/bin/env python3
"""
W5-13: FM27 + FM24 RTTI / Vtable Atlas Scanner
Scans MSVC RTTI (CompleteObjectLocator / TypeDescriptor / vtable) in
game_plugin.dll (FM27) and fm.exe (FM24), filters for core simulation
managers and business entities, and builds a cross-version vtable atlas.

Output: rtti_vtable_atlas_fm27_fm24.json  (written to out/)
Evidence level: [L3-静态反汇编確認] for all structural findings.
"""

import json
import os
import re
import struct
import sys

import pefile

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.environ.get("FM_DYNAMIC_ROOT", ".")
FM27_DLL = os.path.join(BASE_DIR, "bin", "game_plugin.dll")
FM24_EXE = os.path.join(BASE_DIR, "bin", "fm24", "fm.exe")
OUT_DIR = os.path.join(BASE_DIR, "wave5", "w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas", "out")
ATLAS_PATH = os.path.join(OUT_DIR, "rtti_vtable_atlas_fm27_fm24.json")

# ImageBases (from TRUTH_TABLE.md)
FM27_IMAGEBASE = 0x180000000
FM24_IMAGEBASE = 0x140000000

# Sections to SKIP (DRM / anti-cheat / protected areas)
SKIP_SECTION_NAMES = {".tls$", ".arch", ".xtls", ".debug", ".debug$P"}

# MSVC RTTI structure sizes (x64)
COL_SIZE = 20
TYPEDESC_HEADER_SIZE = 12  # pVTable(8) + spare(4)

# Target class short names (matched against extracted class name, namespace-agnostic)
TARGET_CLASS_NAMES = {
    "ACTUAL_PLAYER", "CLUB", "CONTRACT", "INJURY",
    "MATCH_MANAGER", "MATCH_PLAYER", "MATCH_MOMENTUM_MANAGER",
    "MATCH_TEAM_SELECTOR", "MATCH_PLAYER_RATINGS_MANAGER",
    "TRAINING_MANAGER", "TRANSFER_MANAGER", "TACTICS_MANAGER",
    "REGENERATION_MANAGER",
    "GAME_ACTUAL_PLAYER", "GAME_CLUB", "GAME_CONTRACT", "GAME_AWARD",
    "GAME_MATCH_MANAGER",
    # db:: / simatch:: namespaced variants
    "db::ACTUAL_PLAYER", "db::CLUB", "db::CONTRACT", "db::INJURY",
    "db::REGENERATION_MANAGER_BASE",
    "simatch::MATCH_MANAGER", "simatch::MATCH_PLAYER",
    "simatch::MATCH_MOMENTUM_MANAGER", "simatch::MATCH_TEAM_SELECTOR",
    "simatch::MATCH_PLAYER_RATINGS_MANAGER",
}

# Known vtable RVAs from prior work (TRUTH_TABLE.md, W2-D2)
# These are verified starting points for vtable discovery
KNOWN_VTABLES_FM27 = {
    0x4C5DFB8: "db::CONTRACT",
    0x4F9FD08: "simatch::MATCH_PLAYER",
    0x4F84A98: "simatch::MATCH_MANAGER",
    0x4E1D4E0: "global::MATCH_COORDINATOR",
    0x50369F8: "global::TACTICS_MANAGER",
    0x5202418: "simatch::MATCH_TEAM_SELECTOR",
    0x4F81D88: "simatch::MATCH_MOMENTUM_MANAGER",
    0x50E0DA8: "simatch::MATCH_PLAYER_RATINGS_MANAGER",
    0x4C5E6E8: "simatchshared::TACTICAL_ROLE",
    0x4DFD180: "global::MATCHDAY_MANAGER",
    0x4E0C5B0: "global::PLAY_FIXTURE_MANAGER",
}

KNOWN_VTABLES_FM24 = {
    # Will be populated from FM24 scan
}

# ---------------------------------------------------------------------------
# PE / section helpers
# ---------------------------------------------------------------------------

def load_pe_sections(path):
    pe = pefile.PE(path, fast_load=True)
    sections = []
    for s in pe.sections:
        name = s.Name.rstrip(b"\x00").decode("utf-8", errors="replace")
        sections.append({
            "name": name,
            "va_start": s.VirtualAddress,
            "va_end": s.VirtualAddress + s.Misc_VirtualSize,
            "raw_off": s.PointerToRawData,
            "raw_size": s.SizeOfRawData,
            "executable": bool(s.Characteristics & 0x20000000),
            "readable": bool(s.Characteristics & 0x40000000),
        })
    sections.sort(key=lambda x: x["va_start"])
    fd = open(path, "rb")
    return pe, sections, fd


def section_containing(sections, rva):
    for sec in sections:
        if sec["va_start"] <= rva < sec["va_end"]:
            return sec
    return None


def is_skippable(sec):
    return sec["name"] in SKIP_SECTION_NAMES


def u32(buf, off=0):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off=0):
    return struct.unpack_from("<Q", buf, off)[0]


def read_section_into_memory(fd, sec):
    if not sec["readable"]:
        return None
    raw_size = min(sec["raw_size"], 256 * 1024 * 1024)
    fd.seek(sec["raw_off"])
    return fd.read(raw_size)


def read_cstring_from_buf(buf, max_len=260):
    end = buf.find(b"\x00")
    if end < 0:
        end = min(len(buf), max_len)
    else:
        end = min(end, max_len)
    if end < 1:
        return None
    raw = buf[:end]
    try:
        return raw.decode("ascii", errors="strict")
    except UnicodeDecodeError:
        return None


# ---------------------------------------------------------------------------
# MSVC mangled name parsing
# ---------------------------------------------------------------------------

TYPEDESC_RE = re.compile(rb'\.\?AV([^\x00@]+)(?:@([^\x00@]*))?@@')


def parse_mangled_name(mangled):
    if not mangled.startswith(".?AV"):
        return None, None
    inner = mangled[4:-2] if mangled.endswith("@@") else mangled[4:]
    if inner.startswith("?$"):
        return None, None
    parts = inner.split("@")
    if len(parts) == 1:
        return parts[0], ""
    elif len(parts) == 2:
        return parts[0], parts[1]
    else:
        return parts[0], "@".join(parts[1:])


def class_key(class_name, namespace):
    if namespace:
        return f"{namespace}::{class_name}"
    return class_name


def is_target(class_name, namespace):
    key = class_key(class_name, namespace)
    if key in TARGET_CLASS_NAMES:
        return True
    if class_name.startswith("GAME_"):
        short = class_name[5:]
        if short in TARGET_CLASS_NAMES:
            return True
    return False


def short_name(class_name):
    if class_name.startswith("GAME_"):
        return class_name[5:]
    return class_name


# ---------------------------------------------------------------------------
# TypeDescriptor discovery
# ---------------------------------------------------------------------------

def find_type_descriptors(mem_map, sections):
    td_entries = {}
    for sec in sections:
        if is_skippable(sec):
            continue
        if not sec["readable"]:
            continue
        data = mem_map.get(sec["va_start"])
        if data is None:
            continue
        va = sec["va_start"]
        for m in TYPEDESC_RE.finditer(data):
            mangled = m.group(0).decode("ascii", errors="replace")
            class_name, namespace = parse_mangled_name(mangled)
            if class_name is None:
                continue
            name_rva = va + m.start()
            td_entries[name_rva] = {
                "class_name": class_name,
                "namespace": namespace,
                "key": class_key(class_name, namespace),
                "mangled_name": mangled,
                "name_rva": name_rva,
                "td_start_rva": name_rva - TYPEDESC_HEADER_SIZE,
                "td_start_rva_alt": name_rva - 16,
            }
    return td_entries


def find_fm24_type_names(mem_map, sections):
    """FM24 uses plain type name strings without .?AV mangling."""
    targets = [
        b"GAME_ACTUAL_PLAYER", b"GAME_CLUB", b"GAME_CONTRACT", b"GAME_AWARD",
        b"GAME_MATCH_MANAGER", b"MATCH_PLAYER", b"MATCH_MANAGER",
        b"TRAINING_MANAGER", b"TRANSFER_MANAGER", b"TACTICS_MANAGER",
        b"INJURY_MANAGER", b"REGENERATION_MANAGER",
    ]
    results = []
    for sec in sections:
        if is_skippable(sec):
            continue
        if not sec["readable"]:
            continue
        data = mem_map.get(sec["va_start"])
        if data is None:
            continue
        va = sec["va_start"]
        for target in targets:
            for m in re.finditer(re.escape(target), data):
                name_rva = va + m.start()
                class_name = target.decode("ascii")
                results.append({
                    "class_name": class_name,
                    "namespace": "",
                    "key": class_name,
                    "mangled_name": class_name,
                    "name_rva": name_rva,
                    "td_start_rva": name_rva - 16,
                    "td_start_rva_alt": name_rva - 16,
                    "source": "plain_string",
                })
    return results


# ---------------------------------------------------------------------------
# COL scanning
# ---------------------------------------------------------------------------

def find_cols_for_tds(mem_map, sections, td_entries):
    td_start_set = set()
    td_start_to_names = {}
    for name_rva, info in td_entries.items():
        for rva in (info["td_start_rva"], info["td_start_rva_alt"]):
            td_start_set.add(rva)
            td_start_to_names.setdefault(rva, []).append(name_rva)

    cols = []
    for sec in sections:
        if is_skippable(sec):
            continue
        if not sec["readable"]:
            continue
        data = mem_map.get(sec["va_start"])
        if data is None:
            continue
        va = sec["va_start"]
        for i in range(0, len(data) - COL_SIZE, 4):
            p_td = u32(data, i + 12)
            if p_td in td_start_set:
                col_rva = va + i
                cols.append({
                    "col_rva": col_rva,
                    "signature": u32(data, i),
                    "offset": u32(data, i + 4),
                    "cd_offset": u32(data, i + 8),
                    "p_self_rva": u32(data, i + 16),
                    "p_type_descriptor_rva": p_td,
                    "matching_name_rvas": td_start_to_names.get(p_td, []),
                })
        if len(cols) > 300000:
            break
    return cols


# ---------------------------------------------------------------------------
# Vtable discovery (targeted, using known vtable RVAs + COL reverse lookup)
# ---------------------------------------------------------------------------

def build_pointer_index(mem_map, sections, imagebase):
    """Build index: QWORD value -> list of RVAs where it appears.
    Only scans executable sections for pointers to COLs (vtable[-1]).
    """
    index = {}  # value -> [rva, ...]
    for sec in sections:
        if is_skippable(sec):
            continue
        if not sec["readable"] or not sec["executable"]:
            continue
        data = mem_map.get(sec["va_start"])
        if data is None:
            continue
        va = sec["va_start"]
        for i in range(0, len(data) - 7, 8):
            val = u64(data, i)
            # Only index values that look like RVAs or VAs into the binary
            val_rva = val - imagebase
            if 0x1000 <= val_rva < 0x20000000:
                index.setdefault(val, []).append(va + i)
    return index


def find_vtables_for_col_via_index(pointer_index, col_rva, imagebase):
    """Find vtables where vtable[-1] points to this COL."""
    vtables = []
    target_rva = col_rva
    target_va = imagebase + col_rva

    for target in (target_rva, target_va):
        ptr_rvas = pointer_index.get(target, [])
        for ptr_rva in ptr_rvas:
            vtable_base_rva = ptr_rva + 8
            vtables.append({
                "vtable_rva": vtable_base_rva,
                "col_pointer_rva": ptr_rva,
                "col_rva": col_rva,
            })
    return vtables


def count_vtable_slots(mem_map, sections, vtable_rva, imagebase, max_slots=256):
    slots = []
    off = 0
    while off < max_slots * 8:
        sec = section_containing(sections, vtable_rva + off)
        if sec is None:
            break
        data = mem_map.get(sec["va_start"])
        if data is None:
            break
        entry_off = (vtable_rva + off) - sec["va_start"]
        if entry_off + 8 > len(data):
            break
        val = u64(data, entry_off)
        if off < 16:
            slots.append(val)
            off += 8
            continue
        val_rva = val - imagebase
        sec_val = section_containing(sections, val_rva)
        if sec_val is None or not sec_val["executable"]:
            break
        slots.append(val)
        off += 8
    vfunc_count = max(0, len(slots) - 2)
    return {
        "vtable_rva": vtable_rva,
        "raw_entries": [hex(s) for s in slots],
        "offset_to_top": slots[0] if len(slots) > 0 else None,
        "vcall_thunk_offset": slots[1] if len(slots) > 1 else None,
        "virtual_function_count": vfunc_count,
        "virtual_functions": [hex(s) for s in slots[2:]],
    }


def verify_known_vtable(mem_map, sections, vtable_rva, imagebase):
    """Check that a known vtable RVA has valid code pointers."""
    detail = count_vtable_slots(mem_map, sections, vtable_rva, imagebase)
    return detail


# ---------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------

def scan_binary(bin_path, imagebase, binary_name, is_fm24=False, known_vtables=None):
    print(f"\n=== Scanning {binary_name}: {bin_path} ===")
    pe, sections, fd = load_pe_sections(bin_path)
    print(f"  ImageBase=0x{imagebase:010X} Sections={len(sections)}")
    for sec in sections:
        skip = " [SKIP]" if is_skippable(sec) else ""
        print(f"    {sec['name']:10} VA=0x{sec['va_start']:06X}-0x{sec['va_end']:06X} "
              f"exec={sec['executable']} readable={sec['readable']}{skip}")

    mem_map = {}
    for sec in sections:
        if is_skippable(sec):
            continue
        if not sec["readable"]:
            continue
        data = read_section_into_memory(fd, sec)
        if data is not None:
            mem_map[sec["va_start"]] = data
            print(f"    Loaded {sec['name']:10} VA=0x{sec['va_start']:06X} size={len(data):,} bytes")

    # Find TypeDescriptors
    if is_fm24:
        td_list = find_fm24_type_names(mem_map, sections)
        td_entries = {info["name_rva"]: info for info in td_list}
    else:
        td_entries = find_type_descriptors(mem_map, sections)

    print(f"  Found {len(td_entries)} TypeDescriptor entries")

    target_tds = {nr: info for nr, info in td_entries.items() if is_target(info["class_name"], info["namespace"])}
    print(f"  Target TypeDescriptors: {len(target_tds)}")
    for info in target_tds.values():
        print(f"    {info['key']:45} name_rva=0x{info['name_rva']:06X}")

    # Find COLs
    cols = find_cols_for_tds(mem_map, sections, td_entries)
    print(f"  Total COLs: {len(cols)}")

    # Build pointer index for vtable discovery (executable sections only)
    print("  Building pointer index for vtable discovery...")
    pointer_index = build_pointer_index(mem_map, sections, imagebase)
    print(f"    Indexed {len(pointer_index)} unique pointer values")

    # Match COLs to type names and build atlas entries
    atlas_entries = []
    stats = {
        "total_tds": len(td_entries),
        "target_tds": len(target_tds),
        "total_cols": len(cols),
        "vtables_found": 0,
    }

    # Process known vtables first
    known_vt_details = {}
    if known_vtables:
        for vt_rva, desc in known_vtables.items():
            detail = verify_known_vtable(mem_map, sections, vt_rva, imagebase)
            known_vt_details[vt_rva] = {
                "description": desc,
                "vtable_detail": detail,
                "verified": detail["virtual_function_count"] > 0,
            }
            vf = detail["virtual_function_count"]
            print(f"  Known vtable 0x{vt_rva:06X} ({desc}): {vf} virtual functions, verified={detail['virtual_function_count'] > 0}")

    # Process target COLs
    seen_entries = {}  # key -> entry (merge multiple COLs for same class)
    for col in cols:
        p_td = col["p_type_descriptor_rva"]
        matching_name_rvas = col["matching_name_rvas"]
        if not matching_name_rvas:
            continue

        # Use the first matching name
        name_rva = matching_name_rvas[0]
        info = td_entries[name_rva]
        class_name = info["class_name"]
        namespace = info["namespace"]
        key = info["key"]

        if not is_target(class_name, namespace):
            continue

        stats["target_cols"] = stats.get("target_cols", 0) + 1

        col_rva = col["col_rva"]

        # Find vtables via pointer index
        vtables = find_vtables_for_col_via_index(pointer_index, col_rva, imagebase)

        vtable_details = []
        for vt in vtables:
            vt_detail = count_vtable_slots(mem_map, sections, vt["vtable_rva"], imagebase)
            vt_detail["col_pointer_rva"] = vt["col_pointer_rva"]
            vtable_details.append(vt_detail)

        stats["vtables_found"] += len(vtable_details)

        short = short_name(class_name)
        if short not in seen_entries:
            seen_entries[short] = {
                "class_name": class_name,
                "namespace": namespace,
                "key": key,
                "mangled_name": info["mangled_name"],
                "td_rva": hex(info["td_start_rva"]),
                "td_rva_int": info["td_start_rva"],
                "name_rva": hex(info["name_rva"]),
                "col_rvas": [],
                "vtables": [],
                "evidence_level": "L3-静态反汇编確認",
            }
        seen_entries[short]["col_rvas"].append(hex(col_rva))
        for vt in vtable_details:
            # Avoid duplicate vtables
            if not any(existing["vtable_rva"] == vt["vtable_rva"] for existing in seen_entries[short]["vtables"]):
                seen_entries[short]["vtables"].append(vt)

        vt_info = ", ".join([f"0x{v['vtable_rva']:06X}({v['virtual_function_count']}vfuncs)" for v in vtable_details])
        print(f"    {key:45} COL=0x{col_rva:06X} vtables=[{vt_info}]")

    # For FM24: create entries from target TypeDescriptors directly (no COLs available)
    if is_fm24:
        for nr, info in target_tds.items():
            short = short_name(info["class_name"])
            if short not in seen_entries:
                seen_entries[short] = {
                    "class_name": info["class_name"],
                    "namespace": info["namespace"],
                    "key": info["key"],
                    "mangled_name": info["mangled_name"],
                    "td_rva": hex(info["td_start_rva"]),
                    "td_rva_int": info["td_start_rva"],
                    "name_rva": hex(info["name_rva"]),
                    "col_rvas": [],
                    "vtables": [],
                    "evidence_level": "L3-静态反汇编確認",
                    "source": "plain_string_fallback",
                }

    # Add known vtables that weren't found via COL
    for vt_rva, vt_info in known_vt_details.items():
        desc = vt_info["description"]
        short = short_name(desc.split("::")[-1] if "::" in desc else desc)
        if short not in seen_entries:
            seen_entries[short] = {
                "class_name": desc,
                "namespace": "",
                "key": desc,
                "mangled_name": desc,
                "td_rva": None,
                "td_rva_int": None,
                "name_rva": None,
                "col_rvas": [],
                "vtables": [],
                "evidence_level": "L3-静态反汇编確認",
            }
        seen_entries[short]["vtables"].append({
            "vtable_rva": hex(vt_rva),
            "vtable_rva_int": vt_rva,
            "col_pointer_rva": None,
            "col_rva": None,
            "raw_entries": vt_info["vtable_detail"]["raw_entries"],
            "offset_to_top": vt_info["vtable_detail"]["offset_to_top"],
            "vcall_thunk_offset": vt_info["vtable_detail"]["vcall_thunk_offset"],
            "virtual_function_count": vt_info["vtable_detail"]["virtual_function_count"],
            "virtual_functions": vt_info["vtable_detail"]["virtual_functions"],
            "from_known_list": True,
        })

    atlas_entries = list(seen_entries.values())

    fd.close()
    pe.close()

    return {
        "binary": binary_name,
        "imagebase": hex(imagebase),
        "imagebase_int": imagebase,
        "stats": stats,
        "known_vtables": {hex(k): v for k, v in (known_vtables or {}).items()},
        "known_vtable_details": {hex(k): v for k, v in known_vt_details.items()},
        "entries": atlas_entries,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    all_results = {
        "schema": "w5_13_rtti_vtable_atlas_v1",
        "track": "w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas",
        "evidence_level": "L3-静态反汇编確認",
        "binaries": [],
    }

    r27 = scan_binary(FM27_DLL, FM27_IMAGEBASE, "FM27 game_plugin.dll",
                      is_fm24=False, known_vtables=KNOWN_VTABLES_FM27)
    all_results["binaries"].append(r27)

    r24 = scan_binary(FM24_EXE, FM24_IMAGEBASE, "FM24 fm.exe",
                      is_fm24=True, known_vtables=KNOWN_VTABLES_FM24)
    all_results["binaries"].append(r24)

    # Cross-reference index
    def short_name_from_entry(entry):
        cn = entry["class_name"]
        if cn.startswith("GAME_"):
            return cn[5:]
        if "::" in cn:
            return cn.split("::")[-1]
        return cn

    fm27_by_short = {}
    for e in r27["entries"]:
        sn = short_name_from_entry(e)
        fm27_by_short.setdefault(sn, []).append(e)

    fm24_by_short = {}
    for e in r24["entries"]:
        sn = short_name_from_entry(e)
        fm24_by_short.setdefault(sn, []).append(e)

    cross_ref = []
    all_shorts = sorted(set(fm27_by_short.keys()) | set(fm24_by_short.keys()))
    for short in all_shorts:
        e27_list = fm27_by_short.get(short, [])
        e24_list = fm24_by_short.get(short, [])
        entry = {
            "short_name": short,
            "fm27_entries": e27_list,
            "fm24_entries": e24_list,
            "fm27_count": len(e27_list),
            "fm24_count": len(e24_list),
        }
        cross_ref.append(entry)

    all_results["cross_reference"] = cross_ref
    all_results["summary"] = {
        "fm27_total_tds": r27["stats"]["total_tds"],
        "fm27_target_tds": r27["stats"]["target_tds"],
        "fm24_total_tds": r24["stats"]["total_tds"],
        "fm24_target_tds": r24["stats"]["target_tds"],
        "fm27_total_cols": r27["stats"]["total_cols"],
        "fm24_total_cols": r24["stats"]["total_cols"],
        "fm27_target_cols": r27["stats"].get("target_cols", 0),
        "fm24_target_cols": r24["stats"].get("target_cols", 0),
        "fm27_vtables": r27["stats"]["vtables_found"],
        "fm24_vtables": r24["stats"]["vtables_found"],
        "cross_referenced_classes": len(cross_ref),
        "classes_in_both": sum(1 for c in cross_ref if c["fm27_count"] > 0 and c["fm24_count"] > 0),
        "classes_fm27_only": sum(1 for c in cross_ref if c["fm27_count"] > 0 and c["fm24_count"] == 0),
        "classes_fm24_only": sum(1 for c in cross_ref if c["fm27_count"] == 0 and c["fm24_count"] > 0),
    }

    with open(ATLAS_PATH, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n=== Atlas written to {ATLAS_PATH} ===")
    print(f"  FM27: {r27['stats']['target_tds']} target TDs, {r27['stats'].get('target_cols', 0)} target COLs, {r27['stats']['vtables_found']} vtables")
    print(f"  FM24: {r24['stats']['target_tds']} target TDs, {r24['stats'].get('target_cols', 0)} target COLs, {r24['stats']['vtables_found']} vtables")
    print(f"  Cross-referenced: {all_results['summary']['cross_referenced_classes']} classes")
    print(f"    In both: {all_results['summary']['classes_in_both']}")
    print(f"    FM27 only: {all_results['summary']['classes_fm27_only']}")
    print(f"    FM24 only: {all_results['summary']['classes_fm24_only']}")

    return all_results


if __name__ == '__main__':
    main()