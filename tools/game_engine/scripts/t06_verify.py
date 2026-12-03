#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T06 — GameAssembly.dll + il2cpp.usym v2 + global-metadata.dat v39
联合静态逆向的可执行构建/验证器。

用法:
    py -V:3.12 -B scripts/t06_verify.py --build
    py -V:3.12 -B scripts/t06_verify.py --selftest

所有输入来自 Z: 只读源目录；所有输出仅写入
tracks/t06_gameassembly_il2cpp/out/ 与 lib/。绝不启动或调试游戏。
"""

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "lib"))

import fm27_config as cfg
from il2cpp_v39 import (
    LIFECYCLE_METHODS,
    NATIVE_ENTRYPOINTS,
    MetadataV39,
    PEImage,
    UnityFrontend,
)
from usym_parser import USymParser

GAME = cfg.GAME_DIR
OUT = REPO / "tracks" / "t06_gameassembly_il2cpp" / "out"

MD_PATH = GAME / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"
PE_PATH = GAME / "GameAssembly.dll"
USYM_PATH = GAME / "fm_Data" / "il2cpp_data" / "il2cpp.usym"

ARTIFACTS = (
    "usym_architecture.json",
    "native_bridge_full.json",
    "subsystems_dump.json",
)


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frontend = UnityFrontend(MD_PATH, PE_PATH, USYM_PATH)

    usym_arch = frontend.usym_architecture()
    native_bridge = frontend.native_bridge_dump()
    subsystems = {
        "source": {
            "metadata": str(MD_PATH),
            "gameassembly": str(PE_PATH),
            "usym": str(USYM_PATH),
            "note": "纯离线静态解析；字段名/枚举值均来自二进制，不含推测。",
        },
        "subsystem_1_match_engine_and_pkm_bridge": frontend.match_dump(),
        "subsystem_2_tactics_data_model": frontend.tactics_dump(),
        "subsystem_3_ui_skin_styles_addressables": frontend.ui_skin_dump(),
        "subsystem_4_database_fmf_save_network_licensing": frontend.database_dump(),
    }

    for name, obj in (
        ("usym_architecture.json", usym_arch),
        ("native_bridge_full.json", native_bridge),
        ("subsystems_dump.json", subsystems),
    ):
        (OUT / name).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(f"T06 BUILD OK -> {OUT}")
    print(
        f"  USYM {usym_arch['format']['record_count']} records; "
        f"PE {native_bridge['pe']['exports']['count']} exports / "
        f"{len(native_bridge['pe']['imports'])} imported DLLs; "
        f"native methods {native_bridge['native_method_count']}"
    )


def selftest() -> int:
    failures = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    for name in ARTIFACTS:
        check((OUT / name).is_file(), f"missing artifact: {name}")
    if failures:
        print("T06 SELFTEST FAILED:")
        for f in failures:
            print("  -", f)
        return 1

    arch = json.loads((OUT / "usym_architecture.json").read_text("utf-8"))
    native = json.loads((OUT / "native_bridge_full.json").read_text("utf-8"))
    subs = json.loads((OUT / "subsystems_dump.json").read_text("utf-8"))

    # Re-derive everything from the read-only sources.
    md = MetadataV39(MD_PATH)
    pe = PEImage(PE_PATH)
    usym = USymParser(USYM_PATH, md.methods())
    frontend = UnityFrontend(MD_PATH, PE_PATH, USYM_PATH)

    # ---- USYM header/records ----
    h = arch["format"]
    uh = usym.header()
    for key in ("size", "sha256", "magic", "magic_value", "version", "record_count",
                "header_size", "record_size", "strings_offset", "strings_size",
                "id", "os", "arch"):
        check(h[key] == uh[key], f"USYM header mismatch: {key}")
    rec0 = usym.record(0)
    check(arch["cross_validation"]["verified"] is True, "USYM cross-validation not verified")
    check(rec0["method_index"] == 143619, "USYM record 0 method index mismatch")
    check(rec0["symbol"] == "<ApplyAlternateStyle>b__0", "USYM record 0 symbol mismatch")
    check("AlternateStyleContainerComponent.cs" in rec0["source_file"], "USYM record 0 file mismatch")
    check(rec0["line"] == 52, "USYM record 0 line mismatch")
    sample = arch["sample_address_mappings"][-1]
    check(sample["index"] == usym.record_count - 1, "last USYM sample index mismatch")
    check(arch["distribution"] == usym.method_index_distribution(), "USYM distribution mismatch")
    check(arch["namespace_stats"] == usym.namespace_stats(frontend._ns), "namespace stats mismatch")
    from collections import Counter
    full_ns = Counter(frontend._ns.get(mi, "<unmapped>") for mi in usym.method_indices)
    check(arch["namespace_top"] == [
        {"namespace": ns, "records": count} for ns, count in full_ns.most_common(40)
    ], "namespace top mismatch")
    check(arch["source_tree_top"] == usym.source_tree(200), "source tree mismatch")

    # ---- metadata v39 ----
    check(md.sanity == 0xFAB11BAF, "metadata sanity mismatch")
    check(md.version == 39, "metadata version mismatch")
    check(len(md.tables) == 31, "metadata table count mismatch")
    check(len(md.methods()) == 143695, "method count mismatch")
    check(len(md.fields()) == 91932, "field count mismatch")
    check(len(md.types()) == 20104, "type count mismatch")
    check(len(md.images()) == 143, "image count mismatch")
    check(sum(int(i["typeCount"]) for i in md.images()) == 20104, "image typeCount sum mismatch")

    # ---- PE ----
    check(pe.magic == 0x20B, "PE32+ magic mismatch")
    check(pe.section_count == 8, "PE section count mismatch")
    check(pe.image_base == 0x180000000, "PE image base mismatch")
    check(native["pe"]["summary"]["sha256"] == pe_summary_sha(pe), "PE sha256 mismatch")
    check(native["pe"]["exports"]["count"] == pe.exports()["count"], "export count mismatch")
    check(native["pe"]["exports"]["named_exports"] == pe.exports()["named_exports"],
          "export list mismatch")
    check(native["pe"]["imports"] == pe.imports(), "import list mismatch")
    dlls = {i["dll"] for i in pe.imports()}
    check("baselib.dll" in dlls, "baselib.dll import missing")
    check("game_plugin.dll" not in dlls, "unexpected game_plugin.dll import")
    check("KERNEL32.dll" in dlls and "WS2_32.dll" in dlls, "core DLL imports missing")

    # ---- native bridge ----
    nb = frontend.native_bridge_dump()
    check(native["native_entrypoints"] == list(NATIVE_ENTRYPOINTS), "native entrypoint list mismatch")
    check(native["lifecycle_methods"] == list(LIFECYCLE_METHODS), "lifecycle list mismatch")
    check(native["native_methods"] == nb["native_methods"], "native methods mismatch")
    check(native["native_method_count"] == nb["native_method_count"], "native method count mismatch")
    check(native["marshal_method_count"] == nb["marshal_method_count"], "marshal method count mismatch")
    mw = [m for m in md.methods() if m in NATIVE_ENTRYPOINTS]
    check(len(mw) == 3, "three native entrypoints must exist in metadata method table")
    check(all(m["native_rva"] is None or m["native_rva"].startswith("0x")
              for m in native["native_methods"]), "bad native RVA format")
    for name in NATIVE_ENTRYPOINTS:
        check(any(m["name"] == name for m in native["native_methods"]),
              f"{name} missing from native_methods")
    check(native["metadata_evidence"]["DllImportAttribute"], "DllImportAttribute evidence missing")
    check(native["metadata_evidence"]["MonoPInvokeCallbackAttribute"],
          "MonoPInvokeCallbackAttribute evidence missing")
    check(native["metadata_evidence"]["UnmanagedFunctionPointer"],
          "UnmanagedFunctionPointer evidence missing")
    check(native["autogen_marshalling_types"] == nb["autogen_marshalling_types"],
          "autogen marshalling types mismatch")
    check(any(t["full_name"].startswith("SI_Match_") for t in native["autogen_marshalling_types"]),
          "SI_Match_* autogen marshalling types missing")
    check(any(t["full_name"].endswith("_Delegate") for t in native["autogen_marshalling_types"]),
          "reverse P/Invoke delegate types missing")

    # ---- subsystem dumps ----
    check(subs["subsystem_1_match_engine_and_pkm_bridge"] == frontend.match_dump(),
          "match subsystem dump mismatch")
    check(subs["subsystem_2_tactics_data_model"] == frontend.tactics_dump(),
          "tactics subsystem dump mismatch")
    check(subs["subsystem_3_ui_skin_styles_addressables"] == frontend.ui_skin_dump(),
          "UI/skin subsystem dump mismatch")
    check(subs["subsystem_4_database_fmf_save_network_licensing"] == frontend.database_dump(),
          "database subsystem dump mismatch")

    tactics = subs["subsystem_2_tactics_data_model"]
    check(tactics["enum_count"] >= 15, "too few tactics enums")
    by_name = {e["full_name"]: e for e in tactics["enums"]}
    for full, expected in (
        ("FM.UI.TacticMentalities", ["None", "VeryDefensive", "Defensive", "Cautious",
                                     "Balanced", "Positive", "Attacking", "VeryAttacking"]),
        ("FM.UI.TacticalStyles", ["Invalid", "ControlPossession", "Gegenpress", "TikiTaka",
                                   "VerticalTikiTaka", "WingPlay", "RouteOne",
                                   "FluidCounterAttack", "DirectCounterAttack", "Catenaccio",
                                   "ParkTheBus", "BlankSlate", "Max"]),
        ("RoleID", ["None", "GK", "SK", "FB", "WB", "NFB", "CWB", "IWB", "CD"]),
        ("DutyID", ["None", "De", "St", "Co", "Su", "Au", "At", "Count"]),
        ("PositionID", ["None", "GK", "DR", "DCR", "DC", "DCL", "DL", "WBR", "DMR", "DMC"]),
    ):
        check(full in by_name, f"tactics enum missing: {full}")
        if full in by_name:
            members = by_name[full]["members"]
            check([m["name"] for m in members[:len(expected)]] == expected,
                  f"tactics enum member mismatch: {full}")
            check(by_name[full]["decoded_values"] >= len(expected),
                  f"tactics enum values not decoded: {full}")
    # Values verified directly from T7/T8, not from JSON.
    mental = by_name["FM.UI.TacticMentalities"]["members"]
    check([m["value"] for m in mental] == list(range(8)), "TacticMentalities values mismatch")
    duty = by_name["DutyID"]["members"]
    check([m["value"] for m in duty] == list(range(8)), "DutyID values mismatch")

    if failures:
        print("T06 SELFTEST FAILED:")
        for f in failures:
            print("  -", f)
        return 1

    print("T06 SELFTEST PASS")
    print(
        f"  USYM v{uh['version']} {uh['record_count']:,} records "
        f"({arch['distribution']['mapped_to_method']:,} mapped to methods); "
        f"metadata v{md.version}: {len(md.types()):,} types / {len(md.methods()):,} methods"
    )
    print(
        f"  PE exports {native['pe']['exports']['count']}; "
        f"native methods {native['native_method_count']}; "
        f"tactics enums {tactics['enum_count']}"
    )
    return 0


def pe_summary_sha(pe: PEImage) -> str:
    from usym_parser import sha256
    return sha256(pe.path)


def main() -> int:
    ap = argparse.ArgumentParser(description="T06 FM27 IL2CPP joint static verifier")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="rebuild JSON artifacts")
    group.add_argument("--selftest", action="store_true", help="verify artifacts against sources")
    args = ap.parse_args()
    if args.build:
        build()
        return 0
    return selftest()


if __name__ == "__main__":
    sys.exit(main())
