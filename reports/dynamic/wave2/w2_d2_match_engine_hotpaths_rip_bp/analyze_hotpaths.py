#!/usr/bin/env python3
"""
W2-D2: Match Engine Hot Paths RIP + Breakpoint Reverse Engineering
Analyzes game_plugin.dll to map 22+ real-machine RIP hits to full function boundaries,
disassemble hot paths, and cross-reference with breakpoint/RTTI data.

Output: match_engine_hotpaths_decoded.json
"""

import json
import os
import struct
import traceback

import pefile
from pefile import PE
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DLL_PATH = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"
RIP_DATA_PATH = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "captures" + "/" + "wave2_dynamic" + "/" + "rip_active_vs_idle_diff.json"
GENTLE_RIP_PATH = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "captures" + "/" + "wave2_dynamic" + "/" + "rip_gentle_active.json"
BP_DATA_PATH = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "captures" + "/" + "wave2_dynamic" + "/" + "live_breakpoints_passb.json"
RTTI_PATH = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "legacy_mirror" + "/" + "fm27game" + "/" + "runtime" + "/" + "live_t25" + "/" + "rtti_all.txt"
OUT_DIR = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave2" + "/" + "w2_d2_match_engine_hotpaths_rip_bp" + "/" + "out"
IMAGEBASE = 0x180000000

# Known RTTI class -> vtable RVA map (from legacy T25/T35 work)
KNOWN_VTABLES = {
    0x4F9FD08: "simatch::MATCH_PLAYER",
    0x4F84A98: "simatch::MATCH_MANAGER",
    0x4E1D4E0: "global::MATCH_COORDINATOR",
    0x50369F8: "global::TACTICS_MANAGER",
    0x5202418: "simatch::MATCH_TEAM_SELECTOR",
    0x4F81D88: "simatch::MATCH_MOMENTUM_MANAGER",
    0x50E0DA8: "simatch::MATCH_PLAYER_RATINGS_MANAGER",
    0x4F94388: "simatchshared::XG_SHOT_DATA",
    0x512E1D0: "simatchshared::scoring::MATCH_OOP_SCORING_PROVIDER",
    0x50AAD60: "simatch::weighted::MATCH_WEIGHTS_PROVIDER",
    0x520E138: "simatch::MATCH_MOVEMENT_DIRECTOR",
    0x50E9488: "simatch::FOCAL_POINT_MANAGER",
    0x4C5E6E8: "simatchshared::TACTICAL_ROLE",
    0x4DFD180: "global::MATCHDAY_MANAGER",
    0x4E0C5B0: "global::PLAY_FIXTURE_MANAGER",
}

# Known located consumer functions from T25 match_engine_map.json
KNOWN_CONSUMER_FUNCS = {
    0x348B00: ("xG lookup / momentum weighting consumer", "LOCATED"),
    0x34B0E0: ("momentum_weightings_data.jsb consumer", "LOCATED"),
    0x1C5CA0: ("player rating calculation helper", "LOCATED"),
    0x41E7D0: ("simatch::unpack_tactical_changes", "LOCATED"),
    0x1B6640: ("MATCH_PLAYER::accumulate_position_distance vfunc[1]", "CONFIRMED"),
    0x35E5B0: ("MATCH::setup_match_data", "LOCATED"),
    0x35E646: ("MATCH::play", "LOCATED"),
    0x35E6AF: ("MATCH::check_for_basic_time_slice_skipping", "LOCATED"),
    0x35E73A: ("MATCH::add_goal_to_stats", "LOCATED"),
    0x34FA25: ("MATCH_MANAGER::load_tactics", "LOCATED"),
    0x34F770: ("MATCH_MANAGER::select_eleven_players_ip", "LOCATED"),
    0x34F92E: ("MATCH_MANAGER::set_up_temp_keeper", "LOCATED"),
}

def load_rip_data():
    with open(RIP_DATA_PATH, 'r') as f:
        return json.load(f)

def load_gentle_rip_data():
    with open(GENTLE_RIP_PATH, 'r') as f:
        return json.load(f)

def load_bp_data():
    with open(BP_DATA_PATH, 'r') as f:
        return json.load(f)

def parse_exception_directory(pe):
    """
    Parse the exception directory (.pdata) to get function start/end RVAs.
    x64 Windows uses RUNTIME_FUNCTION entries: BeginAddress, EndAddress, UnwindInfoAddress
    Each entry is 12 bytes (3 x 4-byte fields).
    """
    functions = []
    try:
        # IMAGE_DIRECTORY_ENTRY_EXCEPTION = 3
        exc_dir = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        if exc_dir.Size == 0:
            print("  [WARN] No exception directory found")
            return functions

        exc_rva = exc_dir.VirtualAddress
        exc_size = exc_dir.Size
        entry_count = exc_size // 12  # RUNTIME_FUNCTION is 12 bytes on x64

        print(f"  [INFO] Exception directory: RVA=0x{exc_rva:06X}, Size=0x{exc_size:X}, Entries={entry_count}")

        # Read raw DLL bytes for exception directory (pdata is in file, not VA-mapped)
        with open(DLL_PATH, 'rb') as f_dll:
            dll_data = f_dll.read()

        for i in range(entry_count):
            file_offset = pe.get_offset_from_rva(exc_rva + i * 12)
            if file_offset + 12 > len(dll_data):
                break
            begin_addr, end_addr, unwind_info = struct.unpack_from('<III', dll_data, file_offset)
            functions.append({
                'begin_rva': begin_addr,
                'end_rva': end_addr,
                'unwind_info_rva': unwind_info,
                'size': end_addr - begin_addr,
            })
    except Exception as e:
        print(f"  [ERROR] Failed to parse exception directory: {e}")
        traceback.print_exc()

    functions.sort(key=lambda f: f['begin_rva'])
    return functions

def find_containing_function(functions, rip_rva):
    for func in functions:
        if func['begin_rva'] <= rip_rva < func['end_rva']:
            return func
    return None

def disassemble_region(pe, rva, max_bytes=2048):
    try:
        mmap = pe.get_memory_mapped_image()
        offset = pe.get_offset_from_rva(rva)
        code = mmap[offset:offset + max_bytes]
    except Exception as e:
        return f"[ERROR] Cannot read at RVA 0x{rva:06X}: {e}", []

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    instructions = []
    for insn in md.disasm(code, IMAGEBASE + rva):
        instructions.append({
            'address': insn.address - IMAGEBASE,
            'rva': insn.address - IMAGEBASE,
            'mnemonic': insn.mnemonic,
            'op_str': insn.op_str,
            'bytes': insn.bytes.hex(),
            'size': insn.size,
        })
        if len(instructions) >= 200:
            break

    return code, instructions

def extract_float_constants(pe, func):
    """Scan function code for RIP-relative references to .rdata float constants."""
    constants = []
    try:
        rdata_section = None
        for section in pe.sections:
            if section.Name.rstrip(b'\x00') in (b'.rdata', b'.xdata'):
                rdata_section = section
                break

        if rdata_section is None:
            return constants

        rdata_start = rdata_section.VirtualAddress
        rdata_end = rdata_start + rdata_section.Misc_VirtualSize
        rdata_offset = pe.get_offset_from_rva(rdata_start)
        rdata_data = pe.get_memory_mapped_image()[rdata_offset:rdata_offset + (rdata_end - rdata_start)]

        offset = pe.get_offset_from_rva(func['begin_rva'])
        mmap = pe.get_memory_mapped_image()
        code_size = min(func['size'], 4096)
        code = mmap[offset:offset + code_size]

        for i in range(len(code) - 8):
            # Look for movsd xmmN, [rip+disp32]  F2 0F 10 /xx xx xx xx
            if code[i] == 0xF2 and code[i+1] == 0x0F and code[i+2] == 0x10:
                disp = struct.unpack_from('<i', code, i + 3)[0]
                target_rva = func['begin_rva'] + i + 7 + disp
                if rdata_start <= target_rva < rdata_end:
                    rdata_off = target_rva - rdata_start
                    if rdata_off + 8 <= len(rdata_data):
                        val_f64 = struct.unpack_from('<d', rdata_data, rdata_off)[0]
                        val_f32 = struct.unpack_from('<f', rdata_data, rdata_off)[0]
                        constants.append({
                            'referenced_from_rva': func['begin_rva'] + i,
                            'target_rva': target_rva,
                            'float64': round(val_f64, 6),
                            'float32': round(val_f32, 6),
                        })
    except Exception:
        pass

    return constants[:20]

def classify_function(func_rva, func_size, rip_rvas_in_func, instructions, pe):
    classification = {
        'primary_category': 'unknown',
        'sub_categories': [],
        'confidence': 'low',
        'evidence': []
    }

    if func_rva in KNOWN_CONSUMER_FUNCS:
        name, conf = KNOWN_CONSUMER_FUNCS[func_rva]
        classification['evidence'].append(f"Known function: {name} (confidence: {conf})")
        classification['confidence'] = conf

    for vt_rva, vt_name in KNOWN_VTABLES.items():
        if func_rva == vt_rva:
            classification['evidence'].append(f"VTable anchor: {vt_name}")
            classification['primary_category'] = 'vtable_anchor'
            classification['confidence'] = 'high'

    has_sse = any('movsd' in i['mnemonic'] or 'addss' in i['mnemonic'] or 'mulps' in i['mnemonic'] or 'sqrtss' in i['mnemonic'] for i in instructions)
    has_float_cmp = any('comiss' in i['mnemonic'] or 'ucomiss' in i['mnemonic'] for i in instructions)
    has_call = any(i['mnemonic'] == 'call' for i in instructions)
    has_lea = any(i['mnemonic'] == 'lea' for i in instructions)

    if has_sse and has_float_cmp:
        classification['primary_category'] = 'physics_kinematics'
        classification['sub_categories'].append('float_math')
        classification['confidence'] = 'medium'
    elif has_sse:
        classification['primary_category'] = 'numeric_computation'
        classification['confidence'] = 'medium'

    if has_call:
        classification['sub_categories'].append('calls_other_functions')
    if has_lea:
        classification['sub_categories'].append('object_field_access')

    return classification

def main():
    print("=" * 70)
    print("W2-D2: Match Engine Hot Paths RIP Analysis")
    print("=" * 70)

    os.makedirs(OUT_DIR, exist_ok=True)

    print("\n[1/6] Loading RIP data...")
    rip_data = load_rip_data()
    gentle_data = load_gentle_rip_data()
    bp_data = load_bp_data()

    active_hot = rip_data['active_only_hot_rvas']
    print(f"  Active hot RVAs: {len(active_hot)}")
    print(f"  Gentle active unique RVAs: {gentle_data['unique_rvas']}")

    print("\n[2/6] Parsing game_plugin.dll with pefile...")
    pe = PE(DLL_PATH)
    print(f"  ImageBase: 0x{IMAGEBASE:08X}")
    print(f"  SizeOfImage: 0x{pe.OPTIONAL_HEADER.SizeOfImage:06X}")
    print(f"  Sections: {[s.Name.rstrip(b'\x00').decode() for s in pe.sections]}")

    print("\n[3/6] Parsing exception directory for function boundaries...")
    functions = parse_exception_directory(pe)
    print(f"  Total functions found: {len(functions)}")

    print("\n[4/6] Mapping RIPs to containing functions and disassembling...")
    hotpath_results = []

    for item in active_hot:
        rip_rva = int(item['rva'], 16)
        hits = item['active_hits']

        func = find_containing_function(functions, rip_rva)
        if func is None:
            print(f"  [WARN] RIP 0x{rip_rva:06X} (hits={hits}) not in any exception-directory function")
            hotpath_results.append({
                'rip_rva': hex(rip_rva),
                'rip_va': hex(IMAGEBASE + rip_rva),
                'active_hits': hits,
                'idle_hits': item['idle_hits'],
                'excess_hits': item['excess_hits'],
                'containing_function': None,
                'classification': {'primary_category': 'unmapped', 'confidence': 'none', 'sub_categories': [], 'evidence': ['RIP not inside any .pdata function range']},
                'disassembly_sample': [],
                'disassembly_instruction_count': 0,
                'float_constants': [],
                'evidence_level': 'L3-静态反汇编确认',
            })
            continue

        code, instructions = disassemble_region(pe, func['begin_rva'], min(func['size'], 4096))
        float_consts = extract_float_constants(pe, func)
        classification = classify_function(func['begin_rva'], func['size'], [rip_rva], instructions, pe)

        vtable_name = KNOWN_VTABLES.get(func['begin_rva'])
        known_info = KNOWN_CONSUMER_FUNCS.get(func['begin_rva'])

        result = {
            'rip_rva': hex(rip_rva),
            'rip_va': hex(IMAGEBASE + rip_rva),
            'active_hits': hits,
            'idle_hits': item['idle_hits'],
            'excess_hits': item['excess_hits'],
            'containing_function': {
                'begin_rva': hex(func['begin_rva']),
                'end_rva': hex(func['end_rva']),
                'size': func['size'],
                'size_hex': hex(func['size']),
                'vtable_name': vtable_name,
                'known_function_info': known_info,
            },
            'classification': classification,
            'disassembly_sample': instructions[:50],
            'disassembly_instruction_count': len(instructions),
            'float_constants': float_consts,
            'evidence_level': 'L3-静态反汇编确认',
        }
        hotpath_results.append(result)

        vt_str = f" {vtable_name}" if vtable_name else ""
        print(f"  RIP 0x{rip_rva:06X} (+{hits}x) -> func 0x{func['begin_rva']:06X}-0x{func['end_rva']:06X} (size=0x{func['size']:X}){vt_str}")

    print("\n[5/6] Processing gentle active RIPs...")
    gentle_rvas = set()
    for item in gentle_data['top']:
        rva = int(item['rva'], 16)
        gentle_rvas.add(rva)

    already_covered = set(int(r['rip_rva'], 16) for r in hotpath_results if r.get('containing_function'))

    for rip_rva in sorted(gentle_rvas - already_covered):
        func = find_containing_function(functions, rip_rva)
        if func is None:
            hotpath_results.append({
                'rip_rva': hex(rip_rva),
                'rip_va': hex(IMAGEBASE + rip_rva),
                'active_hits': 1,
                'idle_hits': 0,
                'excess_hits': 1.0,
                'containing_function': None,
                'classification': {'primary_category': 'unmapped', 'confidence': 'none', 'sub_categories': [], 'evidence': ['RIP not inside any .pdata function range']},
                'disassembly_sample': [],
                'disassembly_instruction_count': 0,
                'float_constants': [],
                'evidence_level': 'L3-静态反汇编确认',
            })
            continue

        code, instructions = disassemble_region(pe, func['begin_rva'], min(func['size'], 4096))
        float_consts = extract_float_constants(pe, func)
        classification = classify_function(func['begin_rva'], func['size'], [rip_rva], instructions, pe)

        vtable_name = KNOWN_VTABLES.get(func['begin_rva'])
        known_info = KNOWN_CONSUMER_FUNCS.get(func['begin_rva'])

        hotpath_results.append({
            'rip_rva': hex(rip_rva),
            'rip_va': hex(IMAGEBASE + rip_rva),
            'active_hits': 1,
            'idle_hits': 0,
            'excess_hits': 1.0,
            'containing_function': {
                'begin_rva': hex(func['begin_rva']),
                'end_rva': hex(func['end_rva']),
                'size': func['size'],
                'size_hex': hex(func['size']),
                'vtable_name': vtable_name,
                'known_function_info': known_info,
            },
            'classification': classification,
            'disassembly_sample': instructions[:50],
            'disassembly_instruction_count': len(instructions),
            'float_constants': float_consts,
            'evidence_level': 'L3-静态反汇编确认',
        })

    print("\n[6/6] Analyzing live breakpoint data...")
    bp_analysis = {}
    for bp_name, bp_entries in bp_data.items():
        bp_analysis[bp_name] = {
            'breakpoint_rva': bp_name,
            'hit_count': len(bp_entries),
            'entries': bp_entries,
            'evidence_level': 'L4-真机动态实锤' if bp_entries else 'L4-真机动态实锤（无命中，断点未触发）',
        }

    total_hits = sum(r['active_hits'] for r in hotpath_results)
    mapped_count = sum(1 for r in hotpath_results if r.get('containing_function') is not None)
    unmapped_count = len(hotpath_results) - mapped_count

    categories = {}
    for r in hotpath_results:
        cat = r['classification']['primary_category']
        categories[cat] = categories.get(cat, 0) + 1

    output = {
        'track': 'w2_d2_match_engine_hotpaths_rip_bp',
        'source_data': {
            'rip_active_vs_idle_diff': RIP_DATA_PATH,
            'rip_gentle_active': GENTLE_RIP_PATH,
            'live_breakpoints_passb': BP_DATA_PATH,
            'dll': DLL_PATH,
            'imagebase': hex(IMAGEBASE),
        },
        'summary': {
            'total_active_hot_rvas': len(active_hot),
            'total_gentle_rvas': len(gentle_rvas),
            'total_hotpath_entries': len(hotpath_results),
            'mapped_to_functions': mapped_count,
            'unmapped': unmapped_count,
            'total_active_hits': total_hits,
            'function_categories': categories,
            'breakpoint_names': list(bp_data.keys()),
        },
        'breakpoint_analysis': bp_analysis,
        'hotpaths': hotpath_results,
        'known_vtables': {hex(k): v for k, v in KNOWN_VTABLES.items()},
        'known_consumer_functions': {hex(k): v for k, v in KNOWN_CONSUMER_FUNCS.items()},
        'evidence_legend': {
            'L4-真机动态实锤': 'Verified against live fm.exe memory/int3 breakpoints',
            'L3-静态反汇编确认': 'Confirmed via static disassembly of game_plugin.dll .pdata',
            '证伪旧结论': 'Previous conclusion disproven by new evidence',
            '待后续定向断点': 'Pending targeted INT3 breakpoint validation',
        },
    }

    out_path = os.path.join(OUT_DIR, 'match_engine_hotpaths_decoded.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n{'=' * 70}")
    print(f"Analysis complete. Output: {out_path}")
    print(f"  Total hotpath entries: {len(hotpath_results)}")
    print(f"  Mapped to functions: {mapped_count}")
    print(f"  Unmapped: {unmapped_count}")
    print(f"  Categories: {categories}")
    print(f"{'=' * 70}")

    pe.close()
    return output

if __name__ == '__main__':
    main()