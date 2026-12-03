# W5-05 — FM27 硬枚举与联赛字段真机验收

- UTC：2026-11-29T09:43:19.333134+00:00；验收：未通过。
- 运行阶段：`observe`；原因：editor exited: 0x00000001。
- 原盘校验：28 个文件（默认覆盖游戏与 Editor 的各 13 个 `.dat`、`editor.exe`、`basic comps.fmf`）的 SHA-256、mtime、size 前后一致 = `True`。
- 进程核验：运行前 `[]`；本任务 PID `38956`；运行后 `[]`。
- 启动调用=True；已入 kill-on-close Job=True；进程句柄已终止=True；隔离 profile 已移除=True。
- 已存在进程不挂载、不终止。隔离启动采用低完整性强制标签：只有一次性 sandbox 树被标为 Low，原盘 Editor/游戏/文档保持原标签；环境变量不是唯一写保护。未对整棵真实文档目录做事后内容扫描。

## A. 硬枚举：0/15 完整运行时回读

只从 `editor.exe` 注册器 `0x1405F6E00` 入参及返回后 registry 回读取证。部分结果不冒充完整记录；`LAZY_NOT_TRIGGERED` 只表示已观察启动但未命中注册。

| 4CC | 状态 | 命中 | 运行时整数项 | Wave 1 |
|---|---|---:|---:|---|
| `Posi` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_EXACT` |
| `afms` | `L3_STATIC_ONLY` | 0 | 0 | `L3_MAPPING_EXTRACTED` |
| `crrp` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_RULE` |
| `dfms` | `L3_STATIC_ONLY` | 0 | 0 | `L3_MAPPING_EXTRACTED` |
| `foms` | `L3_STATIC_ONLY` | 0 | 0 | `L3_MAPPING_EXTRACTED` |
| `mdbj` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_EXACT` |
| `mdjc` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_PARTIAL` |
| `mdjz` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_EXACT` |
| `mdnj` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_PARTIAL` |
| `mj+c` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_EXACT` |
| `nprl` | `L3_STATIC_ONLY` | 0 | 0 | `WAVE2_HOOK_REQUIRED` |
| `ovrl` | `L3_STATIC_ONLY` | 0 | 0 | `WAVE2_HOOK_REQUIRED` |
| `pfms` | `L3_STATIC_ONLY` | 0 | 0 | `L3_MAPPING_EXTRACTED` |
| `sfms` | `L3_STATIC_ONLY` | 0 | 0 | `L3_MAPPING_EXTRACTED` |
| `subs` | `L3_STATIC_ONLY` | 0 | 0 | `STATIC_EXACT` |

## B. 联赛字段

- 合成 XML 采用官方 `basic comps/eng.xml` 的男足规则及 W4-05 信封；仅覆盖英超开球时间并写入三个 data change 记录。规则节点经 W5-02 核对，4CC 与十进制 property 经 W5-03 核对。
- 原生 XML 回读只证明编辑器保留了变更记录／规则节点，不证明数据库对象读值或模拟中实际使用该开球时间。
- 模拟通过：`False`；致命规则错误数：`None`；总耗时：`3.75` 秒。未运行不得写成零错误。

- `Cyfn` = `1879`：`NOT_VERIFIED`。
- `Csnm` = `Man Utd W505`：`NOT_VERIFIED`。
- `cnam` = `W505 Premier Division`：`NOT_VERIFIED`。
- `kickoff` = `1515`：`NOT_VERIFIED`。

原生返回状态与完整已捕获错误见 `l4_league_field_verify.json`。
