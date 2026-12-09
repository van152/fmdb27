# b62 变长表行边界研究交接

**交接时间（shell）：2026-11-17T18:39:50+0800**

## 结果

新增只读工具 `scripts/b62_varlen_tables.py`，输出位于 `reports/b62_varlen/`。对七张目标表完成逐表判定：

| 表 | 行数 | 边界状态 | 证据/未解项 |
|---:|---:|---|---|
| t3 club | 84,259 | **unresolved** | 通用 13B trailer 仅覆盖 84,256 个 ordinal，仍缺 3 个；存在 608 个多候选 ordinal。旧 b47 名称/DUNI 链仅 84,250/84,259，不能升级为全表边界。报告保留候选计数和负证据，不输出切片。 |
| t24 team | 84,507 | **unresolved** | 通用 trailer 锚点只覆盖 387 个 ordinal；`table_extra_24` 的 82B ordinal 记录不是已证实的主表偏移索引，无法独立映射主表边界。 |
| t10 nation | 251 | **confirmed** | 251 个 `lang_db/8_9` 英语 key 与 `rdui=i,duni=key,duni-copy=key,flag=0` 一一对应；连续覆盖 payload 的 14B header 到 8B footer。实体绑定另有官方 XML 基线。 |
| t9 nation | 251 | **confirmed** | 同一独立语言 key 锚点 251/251 命中，尾部严格有序并完整闭合；行语法切分不等于业务字段语义解码。 |
| t45 未绑定 | 84,477 | **confirmed（结构）** | 每个 ordinal 均有候选 13B 身份尾；正/反向无重叠全流均闭合。两链只在 row 0 不同；正向链有重复 duni。另有 2 个可在选定相邻边界间替换的单行候选，二者都与其他行 duni 冲突；唯一 duni 链因此唯一。身份严格递增。实体与业务字段均 unknown。 |
| t12 未绑定 | 28,597 | **unresolved** | ordinal 候选有大量 body 内重复模式，无法仅凭 trailer 唯一选边界。 |
| t59 未绑定 | 9,079 | **unresolved** | row 0 在 payload offset 23、32 有两个重叠的 `[rdui=0,duni=1,duni-copy,0]` 候选；两种选择都可延伸成到 footer 的非重叠全流，现有证据不能裁定。 |

因此，本轮**三张表达到可复现的全表行边界**：t9、t10、t45。边界确认不意味着业务字段已经命名：三张表的业务区均以 `unknown raw bytes` 保留；t45 实体仍未绑定。

## 文件

- `scripts/b62_varlen_tables.py`：支持 `--help`、`--source-root`、`--out`、`--table`、`--limit`、`--selftest`；只读解压输入，输出路径限定在当前工作树。
- `reports/b62_varlen/table_{3,9,10,24,45,12,59}.json`：每表包含 `table_id/rows/row_model/boundary_method/tail_structure/unknown_spans/entity_mapping`。确认表记录全量行索引、起止偏移和 duni；未确认表保留整个 raw span 与已排除假设，不估算边界。
- `scratch/b62/PROGRESS.md`：真实时间检查点。

## 复现命令与真实退出码

在 `<work-root>\fm24_worktree\b62`：

```powershell
py -V:3.12 -I scripts/b62_varlen_tables.py --help
# rc=0

py -V:3.12 -I scripts/b62_varlen_tables.py --selftest
# rc=0，3/3 合成检查通过

py -V:3.12 -I scripts/b62_varlen_tables.py --source-root '<steam-lib>/steamapps/common/Football Manager 2024/data/database/db' --out reports/b62_varlen --table 9 --limit 3
# rc=0；全表验证 251 行，只将报告行列表限制为 3 条

py -V:3.12 -I scripts/b62_varlen_tables.py --source-root '<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm' --out scratch/b62/source_root_probe --table 10 --limit 0
# rc=0；验证版本子目录解析、2400 语言层查找与 limit=0

py -V:3.12 -I scripts/b62_varlen_tables.py --source-root '<steam-lib>/steamapps/common/Football Manager 2024/data/database/db' --out reports/b62_varlen
# rc=1；七表报告均已生成，因 t3/t24/t12/t59 unresolved 而按检查未通过返回 1

py -V:3.12 -I scripts/b62_varlen_tables.py --source-root '<steam-lib>/steamapps/common/Football Manager 2024/data/database/db' --out ../b62_escape --table 9
# rc=2；拒绝工作树外输出

py -V:3.12 -I scripts/repository_inventory.py --check
# rc=1；目录索引 STALE。按 b62 硬约束未修改共享 scripts/README.md。
```

另以隔离 Python 直接重读数据库 payload，对七份 JSON 逐项检查 declared count、完整行跨度 coverage、13B trailer 中 rdui/duni/copy/flag；t9/t10 再逐行对照语言 keys，t45 验证 duni 唯一性。结果 `all_pass=true`，rc=0。脚本输出 JSON 即使含 unresolved 也已完整写盘。

## 证据与范围

- t9/t10：行边界结构自检为 L1；语言层 key 与主表身份逐值对照为独立 L2 锚点。t10 的 nation 绑定沿用协调基线 `TABLE_ENTITY_BINDING.md` 官方 XML 证据；不重新声称其业务字段已解。
- t45：全表 rdui、重复 duni、flag 与 footer 闭合为 L1 结构证据；竞争行界的单行替代也经身份唯一性排除。没有独立实体参照，故 `entity_mapping=unknown`，不命名任何业务字段。
- t3/t24/t12/t59：保留明确负结果；未以平均行长、整除、值域或单一统计相关性作为边界证据。
- 未运行游戏/Editor/GUI，没有写安装目录或主树，没有改共享文件；未提交、推送或合并。
