# b64 — schema→DAT 对齐引擎交接

## 交付

- 引擎：`scripts/b64_schema_layout.py`
- 机读结果：`reports/b64_schema_layout/SCHEMA_LAYOUT_MODEL.json`
- 自测逐项输出：`scratch/b64/selftest_final.log`（86 项全部有 `PASS:` 行）
- 进度与原始运行日志：`scratch/b64/PROGRESS.md`、`scratch/b64/*.log`

只在 b64 worktree 写入。未修改主树、b59 或其他 worktree；未修改共享 `master.json`、`codec_tables.json`、`scripts/README.md`；未提交。

## 修复内容

1. **锚点优先并锁区间**：先放置独立发布的字段锚点；detector 只扫描剩余区间，禁止覆盖锚点。`rdui/duni` identity anchors 单独参与 grading，不计入业务字节。
2. **常量窗口排除**：date、enum、colour、reference、geo、cash detectors 均跳过全样本恒定窗口；t21 `+13` 的常量 `01006c07` 不再当日期。
3. **引用宽度**：无显式锚点时，目标行数 ≤255 用 1B，否则用 4B；目标 251 行→1B、56,293 行→4B。独立锚点优先，例如 t21 `Scti` 仍为 4B。合成自测覆盖 1B detector。
4. **取消 schema 顺序回填**：无字段名锚点的 detector slot 只作为 `predicted` 匿名区间记录，不从 schema 顺序猜字段名；未认领字节保留 `unknown`。
5. **硬性会计**：每个 fixed layer 都检查 `claimed + unknown == stride - 13`、unknown spans 求和、slot 边界/重叠和 row-law。unknown 本身不让自测失败。`--limit` 对 fixed 表流式只读取/保留前 N 行，并在 JSON 标 `sampled`；变长表按原行法解析。

## 校准结果与证据边界

- **t21 client**：stride 38，业务区 25B；复现 `Scti@3/4B`、`Snbs@7/4B`、`Slat@17/4B`、`Slon@21/4B`，合计 claimed=16B / unknown=9B。`+1` 上潜在 colour 窗跨入已锁的 `Scti` 区而被排除；因锚定表的残余 1B 值域 detector 证据弱，不允许再抢占该处。`+13` 的 4B 恒定窗口被 constant-column gate 排除。因此 16/9 是四个已锚字段及剩余未知区，不是放宽断言所得。
- **t21 client identity**：`rdui@25`、`duni@29`；不可被业务 detector 覆盖。server 已发布锚点同样复现；client suffix 检查通过。
- **t2 client**：stride 43，业务区 30B；复现 `Clat@1/4B`、`Clon@5/4B`、`Cnti@10/1B`，以及 `rdui@30`、`duni@34`。t2 server 已有锚点也复现。其他 detector 区间仍是预测，不作字段命名。
- **负控**：t23 client 业务区 1B，claimed=0 / unknown=1；t56 client 业务区 0B，claimed=0 / unknown=0。13B identity-only 行 law 接受，不误报为短行。
- 全量模型记录 12 个既有绑定条目。输出中的锚点组复现为表 `0, 2, 5, 6, 21, 23, 25, 56`；这仅表示**当前收录 layer 的已发布锚点逐一匹配**，不表示这些表字段全解析。各固定层业务区按字节统计如下（identity tail 不计入）：

  | 层 | reproduced 锚定字节 | predicted detector 字节 | unknown 字节 |
  |---|---:|---:|---:|
  | t0/client, t0/server | 0 | 40 | 24 |
  | t2/client | 9 | 8 | 13 |
  | t2/server | 8 | 8 | 14 |
  | t5/client, t5/server | 0 | 3 | 18 / 32 |
  | t6/client | 0 | 3 | 0 |
  | t6/server | 0 | 23 | 4 |
  | t21/client | 16 | 0 | 9 |
  | t21/server | 24 | 90 | 54 |
  | t23/client, t23/server | 0 | 0 | 1 / 1 |
  | t25/client | 12 | 41 | 61 |
  | t56/client, t56/server | 0 | 0 | 0 |

  `predicted detector 字节` 是匿名 detector 区间，不是已命名/已确认字段；例如 t21 server 168B 业务区中 114B claimed（24B 锚定 + 90B predicted）、54B unknown。
- `t9/t10/t47` 在此引擎中为变长布局，实体绑定保留但字段区未解，标作 `bound_unresolved`；t35 无 schema 实体，标作 `unbound`。没有把 predicted 说成 reproduced。其余未纳入 b59 绑定清单的表不在本输出范围。
- 结构行模板的 52 表独立验证来自协调基线；本引擎只对本次载入的表执行 row-law gate，不声称重新解析了全部 52 表。

## 可复现命令与真实退出码

均用 Python 3.12 隔离模式；日志保存在 `scratch/b64/`。

| 命令/检查 | 实际结果 |
|---|---|
| `py -V:3.12 -I scripts/b64_schema_layout.py --help` | rc=0；逐项帮助输出 `scratch/b64/help_final.log` |
| `py -V:3.12 -I scripts/b64_schema_layout.py --table 21 --limit 128 --out scratch/b64/sample_stream_128.json` | rc=0；128/48,413 行，业务区 25B，16/9，row-law PASS |
| 上述 128 行样本进程的 Windows `GetProcessMemoryInfo` 监测 | 子进程 rc=0；Peak Working Set **96,456,704 B / 91.99 MiB**，记录见 `scratch/b64/memory_sample_128_result.txt`（子进程输出为 `scratch/b64/memory_sample_128.log`） |
| `py -V:3.12 -I scripts/b64_schema_layout.py --selftest` | **rc=0，86/86 PASS**；每项输出见 `scratch/b64/selftest_final.log` |
| `py -V:3.12 -I scripts/b64_schema_layout.py --out reports/b64_schema_layout/SCHEMA_LAYOUT_MODEL.json` | rc=0；12 个条目，锚点失败 `{}`；摘要见 `scratch/b64/full_build_final.log` |
| 全量 JSON 会计/区间独立检查 | rc=0，19/19 PASS：含 slot 不重叠、预算闭合、row-law、t21/t2/t23/t56 门槛；记录见 `scratch/b64/model_validation_result.txt` |
| 显式 `--source-root '<steam-lib>/steamapps/common/Football Manager 2024' --table 21 --limit 16 --out scratch/b64/explicit_source.json` | rc=0 |
| `py -V:3.12 -I scripts/b64_schema_layout.py --table 56 --limit 1 --out <work-root>/fm24_worktree/b59/reports/b64_forbidden.json` | 应用 rc=2 拒绝；错误日志明确要求输出留在 b64；越界文件不存在 |
| `py -V:3.12 -I scripts/b64_schema_layout.py --table 56 --limit 0 --out scratch/b64/invalid_limit.json` | 应用 rc=2 拒绝 |
| `git diff --check` | rc=0 |

早期迭代自测 `scratch/b64/selftest_initial.log` 为 rc=1、80/83：发现 t56 的合法 13B identity-only 行被误判为过短，以及 t21 `+1` 弱枚举误占字节。两项均已修正；最终自测仍保留强制会计和未知区断言，没有通过放宽校验。

## 未证清单

- 未锚定 detector slot 只是值形状候选，不代表 schema 字段名、字段语义或游戏行为；匿名预测区域仍需独立 XML/官方产物逐值证据。
- t21 server 尚有 54B unknown；多个表中存在大面积 predicted 或 unknown。
- t9/t10/t47 的变长行字段级布局未由此任务解决；t35 仍未绑定实体。
- 本交付是结构/字段偏移研究，不是 Editor/游戏 L4 验收，也不证明所有表或 schema 字段已解析。
