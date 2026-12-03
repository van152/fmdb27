# O4 — FM27 v27.0.1 `game_plugin.dll` 静态 RVA Atlas

## 结论与范围

已对 `cfg.GAME_PLUGIN_DLL` 离线只读构建 SQLite 可查询索引及生成工具。没有启动/加载 DLL、附加进程、访问运行时内存或写入游戏目录。脚本位于 `scripts/o4_plugin_v2701_atlas.py`，数据库与报告全部位于本任务专属 `scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/`。

**实测源文件与提示尺寸不一致，按文件现场数据报告：**目标路径文件大小为 **398,661,632 B**（约 380.1 MiB），并非提示中的 399,216,640 B；SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`。PE ImageBase `0x180000000`，SizeOfImage `0x17CB9000`，AMD64，时间戳 `1793635748`。请以此 hash 作为索引适用样本身份，不要把索引套用于同路径更新后的文件。

## 已建立的静态基座

| 资源 | 实测数量/说明 |
|---|---|
| PE 节 / 数据目录 | 13 节、16 个目录槽；完整元数据在 `atlas_profile.json` |
| Exception Directory | **144,550** 个有效 RUNTIME_FUNCTION 区间；144,547 个范围成功扫描。范围是 unwind 描述区间，不保证严格等同源码函数 |
| 指令解码 | Capstone x86-64 线性扫描 **18,667,180** 条指令 |
| RIP-relative 引用 | **907,362** 条，均进 `refs` 表；按引用目标与所属区间建索引 |
| direct call | **1,032,759** 条，均进 `calls` 表；解析目标是否落入已知函数区间 |
| 字符串候选 | **5,202,663** 条 ≥4 个可打印 ASCII 字节候选。此为启发式原始字符串池，不等同于语义字符串数 |
| 导出 / 导入 | **282 / 806** 条，独立表保存 |
| RTTI 名候选 | **6,411** 条 `??_7` / `.?AV` / `.?AU` 文本候选；未将名字候选误称为已恢复的类/虚表 |
| 子系统标签 | Training 999、Attributes_CA_PA 263、Match_Engine_xG_Ratings 2,289、Transfers_Finance 1,449、Regen_Scouting 395、Database_Save_IO 463、Tactics 1,295 条候选命中（标签允许重叠） |

**虚表边界：**现有扫描没有产出符合本脚本 COL 结构与 `pSelf` 校验的完整 COL→vftable 候选（0 条）。故 RTTI 名称候选仅入库，未生成可证的虚表映射；本轮不声称完整恢复 RTTI/虚表。可用后续专项复核 PE 指针重定位、类型描述符边界与本版本 COL 布局。

## T21 锚点迁移检查

| T21 旧 RVA | 本次检查 | 结论 |
|---|---|---|
| 属性名→ID `0x035E12C0` | 16 字节指纹精确一致：`48 89 54 24 10 55 41 57 41 56 41 55 41 54 56 57` | **同 RVA + 字节指纹已确认**；仍需函数语义复核才能扩大为跨版本同一函数身份 |
| 训练课程名→ID `0x016F25A0` | RVA 可映射；未提供旧版本字节指纹 | held：仅同址存在，不称迁移成功 |
| `TRAINING_MANAGER` 候选 vtable `0x04E8C678` | RVA 可映射；本次 COL 校验未形成 vtable 记录 | held：未证实为新版本 vtable |
| CA/PA 初始化候选 `0x04C2C810` | RVA 可映射；未作函数级语义核验 | held：不得仅以同址推定语义 |

上述结果与 T21 的版本漂移警告一致：只有 `0x035E12C0` 有提供且匹配的字节指纹；其余旧 RVA 未被包装成已迁移锚点。属性/训练 ID 表若需要完整新版本确认，仍须在新版本函数中恢复相同名称→窄立即数映射。

## SQLite schema / 查询

`v2701_plugin_atlas.sqlite` 表：

- `metadata(key,value)`：文件身份、PE、节表、数据目录、计数及证据边界。
- `functions(begin_rva,end_rva,unwind_rva,size)`：异常目录区间。
- `strings(rva,text,subsystems)`：ASCII 候选与子系统关键词标签。
- `refs(insn_rva,target_rva,fn_rva,kind,target_text)`：RIP-relative 交叉引用；`target_text` 仅命中精确字符串起点时填入。
- `calls(insn_rva,target_rva,fn_rva,target_fn,kind)`：直接 call 及可解析的目标函数起点。
- `exports`、`imports`、`rtti_names`、`anchors`：相应静态信息与迁移证据。

快速查字符串：`py -V:3.12 -B scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/query_atlas.py training`。直接 SQL 可按 `refs_target`, `refs_fn`, `calls_target`, `calls_fn`, `strings_text` 索引查询；RVA 均以 SQLite INTEGER 保存，采用十进制 SQL 参数即可。SQLite 数据库预期体积较大，建议只读查询，避免将它放入游戏目录。

## 复现 / 验收

```powershell
py -V:3.12 -B scripts/o4_plugin_v2701_atlas.py --build
py -V:3.12 -B scripts/o4_plugin_v2701_atlas.py --selftest
```

`--build` 只读 DLL，重建任务输出目录中的索引；需要约数分钟和数 GB 临时内存/磁盘缓存。`--selftest` 核对样本身份元数据格式、函数数量、SQLite 引用计数、导入导出数量及属性函数的匹配字节指纹，成功退出 0。静态线性解码会受数据/代码混排、无效指令及异常边界质量影响，调用图/聚类均为查询线索，不应被解释为完整控制流图或源码级功能分类。
