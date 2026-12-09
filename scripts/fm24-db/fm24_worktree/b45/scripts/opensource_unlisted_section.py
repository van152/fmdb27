#!/usr/bin/env python3
"""Emit the "unlisted scripts" markdown section for opensource/SCRIPTS_INVENTORY.md.

Reads ``reports/editor_gen/opensource_inventory_audit.json`` (produced by
``scripts/opensource_inventory_audit.py``) and prints a ready-to-paste section
classifying every script that the inventory did not cover.

Grouping is evidence-based, not name-based: an IDA toolchain script is one that
actually imports an IDA module; a PE toolchain script is one that imports
``capstone``/``pefile``. Everything else falls into the workspace research /
infrastructure bucket.

Exit codes: 0 ok, 1 audit JSON missing (run the audit first), 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Opinion is recorded separately from evidence: the evidence column is the
# detected toolchain, the "reason" column says what the script is for.
REASONS: dict[str, str] = {
    "editor_preflight": "产档前静态预检器（**b44 独占维护**；本轮只记录，不改动）",
    "run_regression": "工作区回归总装（**b44 独占维护**；本轮只记录，不改动）",
    "modding_people_fields": "人员业务字段解码（**b41 独占维护**；本轮只记录，不改动）",
    "save_write": "存档写回原型 —— **存档能力硬边界，确定不进包**",
    "check_thirdparty_absence": "开源包第三方污染检查（进包前合规工具，**可随包**）",
    "xml2dbc": "XML→DBC/FMF 直构器（生成链；与 `editor_gen` 功能重叠，可评估合并）",
    "modding_edt": "edt/ddt 解析器；格式已解但与编辑器链无耦合，可按需评估",
    "lang_update_layer": "语言更新层解码（**`modding_db_names` 的隐性依赖**，原清单漏收）",
    "modding_ltf": "ltf 语言文本层（**`modding_db_names` 的隐性依赖**，原清单漏收）",
    "lsop_corpus_census": "b45 本轮新增：lsop 语料普查（研究件）",
    "lsop_xml_crosscheck": "b45 本轮新增：二进制↔XML 直方图 L2 对照（研究件）",
    "opensource_inventory_audit": "b45 本轮新增：本清单的机器核对器（只报告，不改任何脚本）",
    "opensource_unlisted_section": "b45 本轮新增：把审计结果渲染成清单 §D（避免手抄出错），只报告不改代码",
}


def reason_for(name: str, row: dict) -> str:
    stem = name[:-3] if name.endswith(".py") else name
    if stem in REASONS:
        return REASONS[stem]
    if stem.startswith("b38_"):
        return "b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化）"
    if stem.startswith("ida_"):
        return "IDA 驱动脚本（逆向工具链硬边界）"
    if stem.startswith("pe_") or stem == "editor_pe_disasm":
        return "capstone/pefile 反汇编工具链（逆向工具链硬边界）"
    if stem == "editor_b39_dump":
        return "b39 轮次的反汇编批量转储器"
    if stem in ("editor_lsop_census", "editor_lsop_regression"):
        return "lsop 语料普查 / 形状回归（研究回归，非用户工具）"
    if stem in ("editor_resource_roots", "editor_root_archive_map"):
        return "`special folders.xml` 资源根普查（工作区专用研究件）"
    if stem in ("analyze_extra_tables", "extra_tables_verdict"):
        return "table_extra 布局裁决（研究期一次性分析）"
    if stem in ("cmt_replay_probe", "member_prefix_census", "game_info_census"):
        return "存档/成员结构探针（只读研究件，结论已固化进 save_decode 文档）"
    if stem in ("merge_state", "merge_audit"):
        return "多档叠加候选器与对抗审计（研究件，见 MULTI_FILE_* 文档）"
    if stem in ("modding_census_containers", "modding_census_selftest"):
        return "容器普查与官方回环自检（工作区回归基建）"
    if stem == "modding_editor_fmf_aom_smoke":
        return "AOM 冒烟回环（依赖 PIL；基建自检）"
    if stem == "modding_hist_dt":
        return "历史库 tadc 解码器（只读研究件）"
    return "工作区研究 / 基建件"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Emit the unlisted-scripts markdown section for SCRIPTS_INVENTORY.md")
    parser.add_argument("--audit", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "opensource_inventory_audit.json")
    parser.add_argument("--output", type=Path, default=None,
                        help="write here instead of stdout")
    args = parser.parse_args()

    audit = args.audit if args.audit.is_absolute() else ROOT / args.audit
    if not audit.exists():
        print(f"missing audit JSON: {audit} -- run scripts/opensource_inventory_audit.py first",
              file=sys.stderr)
        return 1
    data = json.loads(audit.read_text(encoding="utf-8"))
    rows = {row["name"]: row for row in data["all_scripts"]}
    unlisted = sorted(name for name, row in rows.items() if not row["in_inventory"])

    ida = [n for n in unlisted if rows[n]["ida"]]
    pe = [n for n in unlisted
          if not rows[n]["ida"] and ({"capstone", "pefile"} & set(rows[n]["third_party"]))]
    rest = [n for n in unlisted if n not in ida and n not in pe]

    lines = [
        "",
        "## D. b45 核对补入的 44 个脚本（原清单遗漏）",
        "",
        f"原清单覆盖 61 个，`scripts/` 实际 {data['counts']['scripts_on_disk']} 个；"
        f"下列 **{len(unlisted)} 个**此前完全没有分类，本轮逐一补上。",
        "分组依据是脚本**实际导入的模块**（`idapro`/`ida_*` = IDA 工具链，"
        "`capstone`/`pefile` = PE 工具链），不是名字前缀。",
        "复现：`py -V:3.12 -I scripts/opensource_inventory_audit.py` → "
        "`scripts/opensource_unlisted_section.py`。",
        "",
        f"### D.1 exe/PE 逆向工具链（不进包，硬边界）—— {len(ida) + len(pe)} 个",
        "",
        "| 脚本 | 归类理由 |",
        "|---|---|",
    ]
    for name in ida + pe:
        lines.append(f"| `{name}` | {reason_for(name, rows[name])} |")
    lines += [
        "",
        f"### D.2 其余工作区研究 / 基建件 —— {len(rest)} 个",
        "",
        "| 脚本 | 归类理由 |",
        "|---|---|",
    ]
    for name in rest:
        lines.append(f"| `{name}` | {reason_for(name, rows[name])} |")
    lines += [
        "",
        "### D.3 本轮核对发现的 5 处清单缺陷（均已在本文件正文修正）",
        "",
        "| # | 缺陷 | 位置 | 处理 |",
        "|---|---|---|---|",
        "| 1 | `modding_db_names` 漏标 `lang_update_layer` + `modding_ltf` 依赖 | §A 第一批 | 已补 |",
        "| 2 | `modding_club_stadium` 漏标 `modding_varlen_rows` 依赖 | §A 第一批 | 已补 |",
        "| 3 | `editor_id_provider` 标“纯算法”，实有 `numpy` 硬依赖 + 3 个本地模块 | §A 第二批 | 已补 |",
        "| 4 | `fmedit` / `editor_gen` 源码仍写旧路径 `D:\\tmp\\fm24` | §A 第二批 | 已标注须改 |",
        "| 5 | 统计口径 61 个 vs 实际 105 个 | §统计 | 已重算 |",
        "",
    ]
    text = "\n".join(lines) + "\n"
    if args.output:
        out = args.output if args.output.is_absolute() else ROOT / args.output
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out} ({len(unlisted)} unlisted: ida={len(ida)} pe={len(pe)} rest={len(rest)})")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
