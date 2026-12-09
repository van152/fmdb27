#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
W5-16: FM24 vs FM27 全二进制模块、命名空间与浮点常量池全景普查
输出目录: <fm-dynamic>/wave5/w5_16_fm24_fm27_prng_constants_and_strings_diff
严禁触碰 .arch 等保护区段。
优化：一次读取每个目标区段到内存，避免超大文件的分块正则开销。
"""

import struct
import json
import os
import re
import sys
from collections import defaultdict

# ---------------------------------------------------------------------------
# 路径配置
# ---------------------------------------------------------------------------
OUT_DIR = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5" + "/" + "w5_16_fm24_fm27_prng_constants_and_strings_diff"
FM24_EXE = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "fm24" + "/" + "fm.exe"
FM27_DLL = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"

# ---------------------------------------------------------------------------
# PE 解析
# ---------------------------------------------------------------------------

def parse_pe_sections(pe_path):
    with open(pe_path, "rb") as f:
        dos = f.read(64)
        if dos[:2] != b"MZ":
            raise ValueError(f"{pe_path}: not a PE (no MZ)")
        e_lfanew = struct.unpack_from("<I", dos, 0x3C)[0]
        f.seek(e_lfanew)
        sig = f.read(4)
        if sig != b"PE\x00\x00":
            raise ValueError(f"{pe_path}: not a PE (no PE sig)")
        coff = f.read(20)
        machine, num_sections, timestamp, _, _, opt_size, characteristics = struct.unpack_from("<HHIIIHH", coff, 0)
        opt_hdr = f.read(opt_size)
        magic = struct.unpack_from("<H", opt_hdr, 0)[0]
        if magic == 0x20B:
            imagebase = struct.unpack_from("<Q", opt_hdr, 24)[0]
        else:
            imagebase = struct.unpack_from("<I", opt_hdr, 24)[0]
        sec_table_offset = e_lfanew + 24 + opt_size
        sections = []
        for i in range(num_sections):
            f.seek(sec_table_offset + i * 40)
            sec = f.read(40)
            name = sec[:8].rstrip(b"\x00").decode("ascii", errors="replace")
            vsize, vaddr, rsize, raddr = struct.unpack_from("<IIII", sec, 8)
            sections.append({
                "name": name,
                "vsize": vsize,
                "vaddr": vaddr,
                "rsize": rsize,
                "raddr": raddr,
            })
        sections.sort(key=lambda s: s["vaddr"])
    return sections, imagebase


def section_raw_range(sec):
    return sec["raddr"], sec["raddr"] + sec["rsize"]


def section_for_offset(sections, file_offset):
    for s in sections:
        if s["rsize"] == 0:
            continue
        if s["raddr"] <= file_offset < s["raddr"] + s["rsize"]:
            return s["name"]
    return None


# ---------------------------------------------------------------------------
# 字符串提取：内存中线性扫描，比 regex 更快
# ---------------------------------------------------------------------------

def extract_strings_from_data(data, base_off, sections, banned_names=(".arch",)):
    """
    在内存缓冲区 data 中提取 >=4 可打印 ASCII 字符串。
    返回 (string, file_offset, section_name) 列表。
    base_off: data 在文件中的起始偏移
    """
    results = []
    banned = set(banned_names)
    n = len(data)
    i = 0
    while i < n:
        b = data[i]
        if 0x20 <= b <= 0x7E:
            start = i
            while i < n and 0x20 <= data[i] <= 0x7E:
                i += 1
            length = i - start
            if length >= 4:
                s = data[start:i].decode("ascii", errors="replace")
                abs_off = base_off + start
                sec = section_for_offset(sections, abs_off)
                if sec not in banned:
                    results.append((s, abs_off, sec))
        else:
            i += 1
    return results


# ---------------------------------------------------------------------------
# 常量搜索：内存中 find
# ---------------------------------------------------------------------------

def search_pattern_in_data(data, base_off, sections, pattern, banned_names=(".arch",)):
    hits = []
    banned = set(banned_names)
    start = 0
    pat_len = len(pattern)
    while True:
        idx = data.find(pattern, start)
        if idx == -1:
            break
        abs_off = base_off + idx
        sec = section_for_offset(sections, abs_off)
        if sec not in banned:
            hits.append((abs_off, sec))
        start = idx + 1
    return hits


# ---------------------------------------------------------------------------
# 命名空间解析
# ---------------------------------------------------------------------------

NS_PREFIXES = ("db::", "simatch::", "sicomps::", "sitactics::", "wmns::", "wm::")

def parse_namespace_symbols(strings):
    ns_data = defaultdict(lambda: {"classes": set(), "full_symbols": set()})
    pattern = re.compile(r"^(db|simatch|sicomps|sitactics|wmns|wm)::([A-Za-z0-9_:]+)$")  # noqa: W605
    for s, off, sec in strings:
        m = pattern.match(s)
        if not m:
            continue
        ns = m.group(1)
        rest = m.group(2)
        parts = rest.split("::")
        class_name = parts[0] if parts else rest
        ns_data[ns]["classes"].add(class_name)
        ns_data[ns]["full_symbols"].add(s)
    return ns_data


def jaccard(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def dice(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return (2.0 * len(a & b)) / (len(a) + len(b))


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    fm24_sections, fm24_ib = parse_pe_sections(FM24_EXE)
    fm27_sections, fm27_ib = parse_pe_sections(FM27_DLL)

    print(f"[INFO] FM24 sections: {[(s['name'], hex(s['raddr']), s['rsize']) for s in fm24_sections]}")
    print(f"[INFO] FM27 sections: {[(s['name'], hex(s['raddr']), s['rsize']) for s in fm27_sections]}")

    # FM24: 只扫描 .sdata 和 .idata，严禁 .arch
    fm24_target = [s for s in fm24_sections if s["name"] in (".sdata", ".idata")]
    fm24_banned_names = {s["name"] for s in fm24_sections if s["name"] == ".arch"}

    # FM27: 扫描所有区段（DLL 中无 .arch）
    fm27_target = list(fm27_sections)

    # -------------------------------------------------------------------
    # 读取区段数据到内存
    # -------------------------------------------------------------------
    def read_section(pe_path, sec):
        with open(pe_path, "rb") as f:
            f.seek(sec["raddr"])
            return f.read(sec["rsize"])

    print("[INFO] Reading FM24 .sdata/.idata into memory ...")
    fm24_section_data = {}
    for s in fm24_target:
        data = read_section(FM24_EXE, s)
        fm24_section_data[s["name"]] = data
        print(f"  {s['name']}: {len(data):,} bytes")

    print("[INFO] Reading FM27 sections into memory ...")
    fm27_section_data = {}
    for s in fm27_target:
        data = read_section(FM27_DLL, s)
        fm27_section_data[s["name"]] = data
        print(f"  {s['name']}: {len(data):,} bytes")

    # -------------------------------------------------------------------
    # 1. 字符串提取
    # -------------------------------------------------------------------
    print("[INFO] Extracting strings from FM24 ...")
    fm24_strings = []
    for s in fm24_target:
        data = fm24_section_data[s["name"]]
        strs = extract_strings_from_data(data, s["raddr"], fm24_sections, banned_names=fm24_banned_names)
        fm24_strings.extend(strs)
    print(f"[INFO] FM24 strings: {len(fm24_strings):,}")

    print("[INFO] Extracting strings from FM27 ...")
    fm27_strings = []
    for s in fm27_target:
        data = fm27_section_data[s["name"]]
        strs = extract_strings_from_data(data, s["raddr"], fm27_sections)
        fm27_strings.extend(strs)
    print(f"[INFO] FM27 strings: {len(fm27_strings):,}")

    # -------------------------------------------------------------------
    # 2. 命名空间普查
    # -------------------------------------------------------------------
    fm24_ns = parse_namespace_symbols(fm24_strings)
    fm27_ns = parse_namespace_symbols(fm27_strings)

    census = {}
    all_ns = sorted(set(fm24_ns.keys()) | set(fm27_ns.keys()))
    for ns in all_ns:
        f24_classes = fm24_ns.get(ns, {}).get("classes", set())
        f27_classes = fm27_ns.get(ns, {}).get("classes", set())
        f24_symbols = fm24_ns.get(ns, {}).get("full_symbols", set())
        f27_symbols = fm27_ns.get(ns, {}).get("full_symbols", set())

        added_classes = sorted(f27_classes - f24_classes)
        removed_classes = sorted(f24_classes - f27_classes)
        retained_classes = sorted(f24_classes & f27_classes)

        added_symbols = sorted(f27_symbols - f24_symbols)
        removed_symbols = sorted(f24_symbols - f27_symbols)
        retained_symbols = sorted(f24_symbols & f27_symbols)

        census[ns] = {
            "fm24_class_count": len(f24_classes),
            "fm27_class_count": len(f27_classes),
            "added_classes": added_classes,
            "removed_classes": removed_classes,
            "retained_classes": retained_classes,
            "added_class_count": len(added_classes),
            "removed_class_count": len(removed_classes),
            "retained_class_count": len(retained_classes),
            "added_symbols": added_symbols,
            "removed_symbols": removed_symbols,
            "retained_symbols": retained_symbols,
            "added_symbol_count": len(added_symbols),
            "removed_symbol_count": len(removed_symbols),
            "retained_symbol_count": len(retained_symbols),
            "jaccard_classes": round(jaccard(f24_classes, f27_classes), 6),
            "dice_classes": round(dice(f24_classes, f27_classes), 6),
            "jaccard_symbols": round(jaccard(f24_symbols, f27_symbols), 6),
            "dice_symbols": round(dice(f24_symbols, f27_symbols), 6),
        }

    # -------------------------------------------------------------------
    # 3. 浮点常量池对照
    # -------------------------------------------------------------------
    float_constants = {
        "16.459": (struct.pack("<f", 16.459), struct.pack("<d", 16.459)),
        "7.32": (struct.pack("<f", 7.32), struct.pack("<d", 7.32)),
        "2.44": (struct.pack("<f", 2.44), struct.pack("<d", 2.44)),
        "105.0": (struct.pack("<f", 105.0), struct.pack("<d", 105.0)),
        "68.0": (struct.pack("<f", 68.0), struct.pack("<d", 68.0)),
        "1/24": (struct.pack("<f", 1.0 / 24.0), struct.pack("<d", 1.0 / 24.0)),
        "-1/48": (struct.pack("<f", -1.0 / 48.0), struct.pack("<d", -1.0 / 48.0)),
        "0.0289644": (struct.pack("<f", 0.0289644), struct.pack("<d", 0.0289644)),
        "8.31446": (struct.pack("<f", 8.31446), struct.pack("<d", 8.31446)),
        "273.15": (struct.pack("<f", 273.15), struct.pack("<d", 273.15)),
    }

    int_constants = {
        "0x1DCD6500": struct.pack("<I", 0x1DCD6500),
        "PCG64_mult_0x5851F42D4C957F2D": struct.pack("<Q", 0x5851F42D4C957F2D),
    }

    def scan_constants(binary_path, sections, section_data, target_sections, banned_names):
        results = {}
        for name, (fp32, fp64) in float_constants.items():
            hits = []
            for s in target_sections:
                data = section_data[s["name"]]
                for pat in (fp32, fp64):
                    hits.extend(search_pattern_in_data(data, s["raddr"], sections, pat, banned_names=banned_names))
            results[name] = {"count": len(hits), "hits": hits[:100]}
        for name, pat in int_constants.items():
            hits = []
            for s in target_sections:
                data = section_data[s["name"]]
                hits.extend(search_pattern_in_data(data, s["raddr"], sections, pat, banned_names=banned_names))
            results[name] = {"count": len(hits), "hits": hits[:100]}
        return results

    print("[INFO] Scanning FM24 constants ...")
    fm24_consts = scan_constants(FM24_EXE, fm24_sections, fm24_section_data, fm24_target, fm24_banned_names)

    print("[INFO] Scanning FM27 constants ...")
    fm27_consts = scan_constants(FM27_DLL, fm27_sections, fm27_section_data, fm27_target, set())

    # -------------------------------------------------------------------
    # 4. 汇总 JSON
    # -------------------------------------------------------------------
    report = {
        "schema": "w5_16_module_census",
        "scope": {
            "fm24_binary": FM24_EXE,
            "fm27_binary": FM27_DLL,
            "fm24_sections_scanned": [s["name"] for s in fm24_target],
            "fm27_sections_scanned": [s["name"] for s in fm27_target],
            "banned_sections": sorted(fm24_banned_names),
            "evidence_level": "L3-静态反汇编确认",
        },
        "strings": {
            "fm24_total_strings": len(fm24_strings),
            "fm27_total_strings": len(fm27_strings),
        },
        "namespace_census": census,
        "float_constants": {
            "fm24": fm24_consts,
            "fm27": fm27_consts,
        },
    }

    census_json_path = os.path.join(OUT_DIR, "fm24_fm27_module_census.json")
    with open(census_json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"[INFO] Census JSON written: {census_json_path}")
    print(f"[INFO] FM24 namespaces: {sorted(fm24_ns.keys())}")
    print(f"[INFO] FM27 namespaces: {sorted(fm27_ns.keys())}")

    total_added = sum(v["added_class_count"] for v in census.values())
    total_removed = sum(v["removed_class_count"] for v in census.values())
    total_retained = sum(v["retained_class_count"] for v in census.values())
    print(f"[SUMMARY] Classes: added={total_added}, removed={total_removed}, retained={total_retained}")

    return report


if __name__ == "__main__":
    main()
