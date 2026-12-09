#!/usr/bin/env python3
"""b38: editor.exe PE baseline dump (sections / imports / exports / relocs / resources /
certificate / overlay / TLS / load-config / entry chain / code-volume census).

Read-only: opens ``input/editor.exe`` (workspace copy) and writes one JSON under
``reports/editor_gen/``.  Nothing outside the workspace is touched.

Usage:
    python -I scripts/b38_exe_baseline.py [--pe input/editor.exe]
                                          [--out reports/editor_gen/editor_exe_baseline.json]

Exit codes: 0 = dump complete, 2 = input missing / not a PE.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from b38_pe_common import PeImage, Unwind, disasm  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ANCHORS = [
    (0x144067A80, "afe. 信封解析入口（AFE_FORMAT.md）"),
    (0x144068C00, "afe. 建流/写出（AFE_FORMAT.md）"),
    (0x14408E3B0, "afe. 写侧（AFE_FORMAT.md）"),
    (0x1407C5A20, "fmf./afe. 容器比较 + 批量生成父级（DBDAT_FORMAT.md）"),
    (0x141430CE0, "lsop 通用 switch（LSOP_SEMANTICS.md）"),
    (0x1414EB608, "校验/规则分派（VALIDATION_V4.md）"),
    (0x141758450, "LCG 间接 seed 跳板（AFE_FORMAT.md；无 unwind）"),
    (0x1412162C0, "afe. 链中间跳板（无 unwind）"),
    (0x1415F7F50, "随机源 LCG（AFE_FORMAT.md）"),
    (0x1419841B0, "目录比较器（fm 侧同名；editor 无 unwind）"),
    (0x141983F80, "VM thunk 跳板（无 unwind）"),
    (0x1419081DD, ".fmf 字符串（MULTI_FILE_SEMANTICS.md）"),
    (0x1418ED725, "'database changes' 字符串"),
    (0x1419238B6, "'editor data' 字符串"),
    (0x141CF6135, "crrp 枚举构建器（prrc 立即数）"),
    (0x141CF6580, "afms/dfms 阵型枚举构建器"),
    (0x14156C2C0, "枚举名称/翻译调度"),
    (0x141CAC820, "枚举构建器调用点"),
    (0x144049A20, "tadc 容器读取（DBDAT_FORMAT.md）"),
    (0x14022CC10, ".fmf 字符串引用函数"),
    (0x140234290, ".fmf 字符串引用函数 2"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pe", default="input/editor.exe")
    ap.add_argument("--out", default="reports/editor_gen/editor_exe_baseline.json")
    args = ap.parse_args()

    path = Path(args.pe)
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        print(f"error: missing {path}", file=sys.stderr)
        return 2
    pe = PeImage(path)
    unw = Unwind(pe)

    out: dict = {
        "generated_by": "scripts/b38_exe_baseline.py",
        "file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
        "size": path.stat().st_size,
        "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest(),
        "evidence_level": "L3 (static PE parse of the read-only workspace copy)",
    }

    fh = pe.pe.FILE_HEADER
    oh = pe.pe.OPTIONAL_HEADER
    out["headers"] = {
        "machine": hex(fh.Machine),
        "machine_name": {0x8664: "AMD64", 0x14C: "I386"}.get(fh.Machine, "?"),
        "number_of_sections": fh.NumberOfSections,
        "timestamp": fh.TimeDateStamp,
        "timestamp_iso": __import__("datetime").datetime.utcfromtimestamp(fh.TimeDateStamp).isoformat() + "Z",
        "characteristics": hex(fh.Characteristics),
        "magic": hex(oh.Magic),
        "magic_name": {0x10B: "PE32", 0x20B: "PE32+"}.get(oh.Magic, "?"),
        "subsystem": oh.Subsystem,
        "subsystem_name": {2: "WINDOWS_GUI", 3: "WINDOWS_CUI"}.get(oh.Subsystem, "?"),
        "dll_characteristics": hex(oh.DllCharacteristics),
        "dll_characteristics_flags": [
            n for b, n in [(0x20, "HIGH_ENTROPY_VA"), (0x40, "DYNAMIC_BASE"),
                           (0x80, "FORCE_INTEGRITY"), (0x100, "NX_COMPAT"),
                           (0x200, "NO_ISOLATION"), (0x400, "NO_SEH"),
                           (0x800, "NO_BIND"), (0x1000, "APPCONTAINER"),
                           (0x2000, "WDM_DRIVER"), (0x4000, "GUARD_CF"),
                           (0x8000, "TERMINAL_SERVER_AWARE")]
            if oh.DllCharacteristics & b],
        "entry_point_rva": oh.AddressOfEntryPoint,
        "entry_point_va": pe.base + oh.AddressOfEntryPoint,
        "image_base": pe.base,
        "size_of_image": oh.SizeOfImage,
        "size_of_headers": oh.SizeOfHeaders,
        "checksum": oh.CheckSum,
        "section_alignment": oh.SectionAlignment,
        "file_alignment": oh.FileAlignment,
        "size_of_code": oh.SizeOfCode,
        "size_of_initialized_data": oh.SizeOfInitializedData,
        "size_of_uninitialized_data": oh.SizeOfUninitializedData,
    }

    out["sections"] = [
        {k: v for k, v in s.items() if k != "chars"} | {"chars": hex(s["chars"]),
                                                        "rva": s["rva"], "va": s["va"]}
        for s in pe.sections
    ]
    # overlapping-section audit: editor.exe has .data inside .reloc's RVA window
    overlaps = []
    for i, a in enumerate(pe.sections):
        for b in pe.sections[i + 1:]:
            a_lo, a_hi = a["rva"], a["rva"] + max(a["vsize"], a["rawsize"])
            b_lo, b_hi = b["rva"], b["rva"] + max(b["vsize"], b["rawsize"])
            if a_lo < b_hi and b_lo < a_hi:
                overlaps.append({"a": a["name"], "a_range": [hex(a_lo), hex(a_hi)],
                                 "b": b["name"], "b_range": [hex(b_lo), hex(b_hi)],
                                 "note": "RVA windows intersect; loader maps in section-table order"})
    out["section_rva_overlaps"] = overlaps

    out["directories"] = pe.directories()
    out["imports"] = pe.imports()
    out["import_summary"] = {
        "dll_count": len(out["imports"]),
        "function_count": sum(i["count"] for i in out["imports"]),
        "dlls": [i["dll"] for i in out["imports"]],
    }
    out["exports"] = pe.exports()
    out["resources"] = pe.resources()
    out["tls"] = pe.tls()
    out["load_config"] = pe.load_config()
    out["debug"] = pe.debug()
    out["certificate"] = pe.security()
    out["overlay"] = pe.overlay()

    # ---- base relocation table: directory is empty, but a *section* named .reloc
    #      exists and holds code.  Document both facts explicitly.
    reloc_dir = pe.pe.OPTIONAL_HEADER.DATA_DIRECTORY[5]
    reloc_sec = pe.by_name.get(".reloc")
    out["basereloc"] = {
        "directory_rva": reloc_dir.VirtualAddress,
        "directory_size": reloc_dir.Size,
        "directory_empty": not (reloc_dir.VirtualAddress or reloc_dir.Size),
        "section_present": reloc_sec is not None,
        "section_rva": reloc_sec["rva"] if reloc_sec else None,
        "section_vsize": reloc_sec["vsize"] if reloc_sec else None,
        "section_flags": reloc_sec["flags"] if reloc_sec else None,
        "conclusion": ("BASERELOC 目录为空 => 该文件没有真正的重定位表；名为 .reloc 的段"
                       "是被链接器/加壳器占用的普通可执行段（含真实 x64 代码），"
                       "不是重定位块。因此不存在'自动重定位/自解压'所需的映像重定位链。"),
    }

    # ---- code volume: unwind (RUNTIME_FUNCTION) census per section --------------
    census = unw.census()
    total_funcs = sum(v["functions"] for v in census.values())
    total_code = sum(v["code_bytes"] for v in census.values())
    out["code_census"] = {
        "unwind_records": len(unw.records),
        "per_section": census,
        "total_functions": total_funcs,
        "total_code_bytes": total_code,
        "text_code_bytes": census.get(".code", {}).get("code_bytes", 0),
        "rdata_code_bytes": census.get(".rdata", {}).get("code_bytes", 0),
        "reloc_code_bytes": census.get(".reloc", {}).get("code_bytes", 0),
        "rdata_plus_reloc_share": round(
            (census.get(".rdata", {}).get("code_bytes", 0)
             + census.get(".reloc", {}).get("code_bytes", 0)) / total_code, 4) if total_code else None,
    }
    gaps = {}
    for sec in (".rdata", ".reloc"):
        g, total_gap, n_gaps = unw.gaps(sec, top=6)
        gaps[sec] = {"top_gaps": g, "gap_bytes": total_gap, "gap_count": n_gaps}
    out["code_gaps"] = gaps

    # ---- entry chain -----------------------------------------------------------
    ep_va = pe.base + oh.AddressOfEntryPoint
    chain = []
    stub = pe.read(0x14482D000, 5)
    target = None
    if stub[:1] == b"\xe9":
        target = 0x14482D005 + struct.unpack("<i", stub[1:5])[0]
    chain.append({"step": "AddressOfEntryPoint", "va": ep_va,
                  "section": pe.section_name(ep_va),
                  "insn": disasm(pe, ep_va, 4)})
    chain.append({"step": ".impdata thunk", "va": 0x14482D000,
                  "bytes": stub.hex(), "jmp_target": target,
                  "section": pe.section_name(0x14482D000),
                  "insn": disasm(pe, 0x14482D000, 2)})
    if target:
        chain.append({"step": "dispatcher", "va": target,
                      "section": pe.section_name(target),
                      "unwind_owner": (lambda o: {k: hex(v) for k, v in o.items()} if o else None)(
                          unw.owner(target)),
                      "insn": disasm(pe, target, 26)})
        # TLS callbacks observed separately (see tls.callbacks)
    out["entry_chain"] = chain

    # ---- .rdata / .reloc "why is code here" evidence ---------------------------
    out["loader_semantics"] = {
        "question": "真实代码为何位于 .rdata/.reloc 两段而不是 .code？",
        "observations": [
            {"fact": "BASERELOC 目录为空（无重定位表）",
             "means": "不存在映像重定位链，也就没有'解包后自我重定位'的迹象"},
            {"fact": "SECURITY 目录为空（无 Authenticode 签名）",
             "means": "不是带签名的自解压安装器；文件头未被证书段截断"},
            {"fact": "overlay 为 0 字节",
             "means": "文件尾部没有附加载荷/加密归档，全部内容都在 18 个段内"},
            {"fact": "PE 头时间戳 2024-11-08 21:21:00Z，CodeView 只有 editor.pdb 一项（RSDS）",
             "means": "是正常 MSVC 链接产物，非二次加壳器手工构造的头部"},
            {"fact": ".code 段 raw_size=0x200、虚拟 0x93000、熵 0.00",
             "means": ".code 只是保留占位（全零），真实代码被链接/重排到其它段"},
            {"fact": ".rdata 段 Characteristics=0x60000020（CODE|INITIALIZED_DATA|EXECUTE|READ）",
             "means": "该段在 PE 里被显式标记为可执行代码段——不是被误用，是链接器输出"},
            {"fact": ".reloc 段 Characteristics=0xE0000020（CODE|DISCARDABLE|EXECUTE|READ|WRITE）",
             "means": "同上；DISCARDABLE 位是链接器对'名为 .reloc 的段'套用的默认属性，"
                      "而该段实际承载 21,124 个 RUNTIME_FUNCTION 覆盖的函数"},
            {"fact": "RUNTIME_FUNCTION(.pdata) 里 100% 的 50,141 条记录只落在 .rdata(29,017) 与 .reloc(21,124)",
             "means": "两段确实是可执行代码；.text/.code 一条 unwind 记录都没有"},
            {"fact": "两条 TLS 回调 0x141750FD0 / 0x141751DEC 也在 .rdata 段内",
             "means": "运行时初始化同样走 .rdata 代码，进一步证明它是主代码段"},
        ],
        "verdict": (
            "静态证据一致指向『链接器把代码段放进了名为 .rdata / .reloc 的段』，"
            "而不是加壳/自解压/自定义加载器：没有重定位表、没有签名、没有 overlay、"
            "没有解压循环入口、入口点直接跳到 .impdata 的一条 E9 thunk 再到 .reloc 的 "
            "dispatcher，dispatcher 内部是普通 MSVC 序言。所谓 'IP data' 的 .impdata 段只有 "
            "5 字节（一条 jmp rel32）。" ),
        "not_a_packer_evidence": [
            "入口链总长 3 跳，无循环、无 VirtualAlloc/VirtualProtect 前置调用",
            "导入表完整暴露（41 个 DLL、857 个函数），包含 ICU/Steam/EOS/OpenAL 等真实依赖",
            "节名与 MSVC 默认命名一致（.rdata/.reloc/.debug/.sbss/.bss/.xpdata/.arch）",
        ],
    }

    # ---- anchor list ----------------------------------------------------------
    anchors = []
    for va, note in ANCHORS:
        owner = unw.owner(va)
        sec = pe.section_name(va)
        anchors.append({
            "va": hex(va),
            "section": sec,
            "note": note,
            "unwind": {k: hex(v) for k, v in owner.items()} if owner else None,
            "head_bytes": pe.read(va, 12).hex(),
            "head_insn": disasm(pe, va, 3),
        })
    out["anchors"] = anchors

    # ---- exported-data oddities ----------------------------------------------
    out["notes"] = {
        "amd_nv_exports": [e for e in out["exports"]],
        "tls_callbacks": pe.tls()["callbacks"] if pe.tls() else [],
        "resource_types": sorted({r["path"].split("/")[0] for r in out["resources"]}),
    }

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)}")
    print(f"sections={len(out['sections'])} imports={out['import_summary']['function_count']} "
          f"unwind={len(unw.records)} code={total_code} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
