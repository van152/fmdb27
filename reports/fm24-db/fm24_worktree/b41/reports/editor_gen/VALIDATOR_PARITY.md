# 校验器对照表：`editor_preflight.py` ↔ `editor.exe` 校验路径（b39）

机读：`reports/editor_gen/validator_parity/RULE_PARITY.json`（9 条规则，逐条阶段/严重度/VA/xref 数）、
`reports/editor_gen/validator_parity/rule_evidence_xrefs.json`（每个 VA 的 rip 相对引用计数）、
`reports/editor_gen/validator_parity/_raw_preflight.json`（2 份真实档案的违规原文，合法 UTF-8）。

等级：**L3（静态 VA + 语料实测）**，逐条标注 `evidence_level` 区分 L1/L3。

## 0. 关键数字

- `editor_preflight.py` 目前 **9 条规则 ID**（`RULES` 字典），不是 79 条；VALIDATION_V4 §2 的 59 条是**种子规则清单**，
  与本工具的 9 条不是同一集合，**逐条对应关系未建立**（见 §4）。
- **实测命中**：官方 `Stadium improvements`（16,024 条记录）→ 65 条 `PREFLIGHT-DUPLICATE-CHANGE`（WARNING）；
  `中国入欧洲`（217 条）→ 4 条同类；12 份用户档 → 0 违规；`--self-test` 7/7 PASS。
- 阶段分布：`load` 1 / `load-conditional` 1 / `apply` 6 / `schema` 1。

## 1. 逐条对照

| 规则 ID | editor 阶段 | 预期严重度 | 证据 VA（rip xref 命中/总数） | 静态结论 |
|---|---|---|---|---|
| `PREFLIGHT-DUPLICATE-CHANGE` | 加载时报 | WARNING | `0x141919356` (1/1) | 字符串 `unique id should not already be stored`；只禁同一 table/DBID/property/subfield/item 快照的**完全重复** payload，不禁止同字段不同值 |
| `PREFLIGHT-DANGLING-REFERENCE` | 加载时条件报 | WARNING | `0x141927101` (1/1) | 字符串 `non custom comp ... failing due to missing competition`；只在提供完整已知 ID 索引时启用，属**构成性**检查 |
| `PREFLIGHT-DATE-START-AFTER-END` | 应用时炸 | ERROR | `0x14190b13b` (1/1)、`0x140b46e00` (0/1) | `FIXTURE_MANAGER::get_fixture()` 的 `invalid dates: start date is > end date`；只对 schema 声明的 date 字段，opaque wire type 不解释 |
| `PREFLIGHT-ENUM-OUT-OF-RANGE` | 应用时炸 | ERROR | `0x14190ded4` (1/1)、`0x1414eacde` (0/1) | `Invalid alternative stadium type` 出自 change-apply `0x1414e90b0`；允许值由 schema 枚举提供 |
| `PREFLIGHT-SSDS-ADD-FORBIDDEN` | 应用时炸 | ERROR | `0x1414eb6c3` (0/1)、`0x141186f72` (0/1) | change-apply 快照守卫 + Ssds 面板派发；schema `stadium.Ssds` 显式 `allow_add=false` |
| `PREFLIGHT-DB-CHANGE-SHAPE` | 应用时炸 | ERROR | `0x1443318b4` (0/1) | 通用 list-change 派发调用点；DBC 外层键形状由 105,488 行语料普查反证 |
| `PREFLIGHT-DB-CHANGE-LSOP-SHAPE` | 应用时炸 | ERROR | 9 个 VA，2 个有 rip xref（`0x141430fd8`、`0x141430fec`，为跳表分支体入口） | `sub_141430CE0` 的 lsop 6 分支跳表 `0x1414313bc`；详见 `LSOP_EXECUTOR_V2.md` |
| `PREFLIGHT-DB-CHANGE-OPCODE-SHAPE` | 应用时炸 | ERROR | `0x140e47052`、`0x140e47514`、`0x140fe27a2`、`0x140fe403a`、`0x140fe48ec`（0/5） | ADDR/COPY/DELE 三个 handler 的 FourCC 比较点；**DELE 物理 row erase 未证** |
| `PREFLIGHT-SCHEMA-VALUE-RANGE` | schema 层 | ERROR | 无独立 VA（引用 `VALIDATION_V4.md §2 #4–#9`） | 完全由 schema 声明驱动，没有对应 exe 字符串 |

> 说明：`0/…` 的 VA 并非"不存在"，而是**不以 rip 相对寻址出现**——它们多为立即数比较、跳表目标或经寄存器间接引用。
> 这类 VA 的强度低于字符串 + rip xref 的组合，本表按此口径标注，不把它们写成"已验证"。

## 2. 分类为四档（用户口径）

| 档 | 含义 | 规则 |
|---|---|---|
| A. 编辑器加载就报 | 打开档案即失败/警告 | `DUPLICATE-CHANGE`、`DANGLING-REFERENCE`（条件） |
| B. 编辑器能加载但后续炸 | 加载通过，应用变更时抛 | `DATE-START-AFTER-END`、`ENUM-OUT-OF-RANGE`、`SSDS-ADD-FORBIDDEN`、`DB-CHANGE-SHAPE`、`DB-CHANGE-LSOP-SHAPE`、`DB-CHANGE-OPCODE-SHAPE` |
| C. 只是规范 | 工具侧约定，exe 无对应 | `SCHEMA-VALUE-RANGE`（schema 驱动，无 exe 字符串） |
| D. 只是构成 | 结构完整性而非合法性 | 无独立条目；`DB-CHANGE-SHAPE` 的形状要求部分属此类 |

**无一条规则能归到"编辑器加载就报"且带 rip xref 的双重证实**——A 档两条都只有字符串证据。

## 3. 证据等级诚实标注

- A 档（2 条）：`L1`。只有字符串 VA + 1 个 rip xref，未恢复调用链，**不能声称已复现编辑器行为**。
- B 档（6 条）：`L3`。有具体函数地址或字符串出自具体的 change-apply 函数，但**均未做真机偏差测试**。
- C/D 档：`L1`（纯工具约定）。

**全表无一条达到 L4（真机加载验证）。**

## 4. 缺口（不得当作已完成）

1. 用户要求的"79 条量级逐条结论表"**尚未产出**。现有 9 条是本工具的 `RULES`；VALIDATION_V4 §2 的 59 条种子规则
   与本工具不是同一集合，两者的交集/差集未做映射。
2. 机读 JSON 的 `rule_id` 直接取自 `editor_preflight.py` 的 `RULES` key，与本表逐字一致（无别名）。
3. `_raw_preflight.json` 的 `category` 字段经复核为**合法 UTF-8**（`e594afe4b880e680a7…` = `唯一性（精确重复变更身份）`），
   旧摘要中"category 乱码需修复"是误判，**文件无需修改**。
4. `0x1414E90B0`（更大的 typed change 分发）与这 9 条规则的先后顺序未恢复。

## 5. 重放

```powershell
python -I scripts/editor_preflight.py --self-test
python -I scripts/editor_preflight.py --output reports/editor_gen/validator_parity/_raw_preflight.json `
    reports/editor_fmf/dbc_decoded/Stadium improvements.json `
    reports/editor_fmf/dbc_decoded/中国入欧洲.json
```
