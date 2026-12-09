# T26-10 完成摘要 — FM27 负潜/星级/青训评级逆向

**状态**：全部 5 个交付物已落盘；只读静态核验 12/12 通过（`all_pass=true`）。  
**注意**：本会话 `fm.exe` (PID 2436) 未运行，因此 `verify_result.json` 的 `all_pass=true` 反映**只读 mmap 静态核验**，`live_available=false`；待 fm.exe 重新运行后执行 `verify_pa_stars_live.py --pid 2436` 即可获得真正的实机只读验证。

## 交付物清单（`tracks/t26_pa_stars_youth_intake_rating/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 完整逆向报告（锚点、否定检索、IL2CPP 方向、未解边界、验证结果） |
| `pa_stars_youth_catalog.json` | ✅ | 结构化目录（字段偏移、代码引用、带表、浮点常量、负潜/星级/青训状态、il2cpp 锚点） |
| `verify_pa_stars_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | ✅ | 核验输出：`all_pass=true`，12/12，`live_available=false`（本会话） |
| `DONE.md` | ✅ | 本文件 |

## 已确认的关键发现（带 RVA/反汇编证据）

1. **球员字段偏移**：CA=`0x264`（`0x000B76DF: mov ecx,dword ptr [r15+0x264]`，函数 `0xB74F0`，后 `call 0x048C1650`）、PA=`0x266`；`.xtext` 中 CA 引用 929 处、PA 引用 578 处。home/current/world rep=`0x25E/0x260/0x262`；team reputation=`team+0xA8`；staff JPA/JPP=`0x2C/0x2D`（raw 0–100 → UI 1–20）。
2. **候选星级分带表**（i16 `[min,max]`，字节与目录一致，已逐项校验）：
   - `0x4F83DE2`：10 档 `[10,20]…[190,200]`（无 `.xtext` RIP-relative xref）；
   - `0x4F83B70`：5 档 `[1,10]…[150,200]`（被函数 `0x26D1E90` 站点 `0x26EAAA5` 引用）；
   - `0x4E98E08`：10 档 `[5,10]…[95,100]`；`0x4E98DF2`、`0x4F83C62`、`0x51372B4` 等。
   状态：`candidate_only_unconfirmed`，未确定哪一张用于 CA/PA→星。
3. **星级关键浮点常量**：`5.0/2.0/0.5` 等均存在，但散布全文，未聚集成单一星级显示函数。
4. **负潜映射表**：`game_plugin.dll` 数据段**未发现**经典负潜 `[min,PA_max]` 映射表（否定检索：i16/i32 连续对表、经典降序序列、负潜立即数 switch 分支均未命中）。经典 `-10→[170,200]`、`-9→[150,180]` 等在 FM27 二进制中**未确认**。
5. **星级显示函数**：`game_plugin.dll` 中**0 处星级字符串**，`f32=5.0` 无函数级聚集，usym 无游戏层 Star/Rating 方法。候选 `0x16721F0`（身价评估）与 `0x166B6C0`（阵容 CA 估值）已排除。极可能在 IL2CPP/GameAssembly 层（`FMStarRatingSettings.cs`）。
6. **青训评级/产出锚点**：RTTT 已定位 `NEWGEN_PARAMETER@db`、`PROCESS_NEWGEN_PARAMETER@db`、`STARTING_NEWGEN_PARAMETER`、`REGENERATION_YOUTH_INTAKE_NEWS`、`BEST_YOUTH_PRODUCTION_NEWS`、`TOP_YOUTH_SYSTEMS_NEWS`、`MANAGER_ASK_IMPROVE_YOUTH_*_RULE`、`YOUTH_CATEGORY_RATING_AUDIT_NEWS`；il2cpp.usym 存在 `DebugNationYouthRatingTableReference`。青训加权函数 RVA 与 15–18 岁 Newgen PA 分布**未完成**（fm.exe 未运行，无法实机采样）。

## 未解边界（未臆测）

- 负潜 `[-1..-10]/[-15..-105]` → `[min,max]` 映射表与函数 RVA（IL2CPP/托管层或运行时计算）。
- CA/PA → 0.5–5.0 星精确显示函数 RVA、阈值表、球探 JPA/JPP 误差注入（白星/黑星）。
- 青训加权函数 RVA 与 15–18 岁 Newgen PA 分布统计。
- 属性隐藏逐属性显示逻辑、声望逐日/逐月更新公式（延续前序轨迹未解项）。

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。
- ✅ 全部读取为只读 mmap（静态）或 `Win32ProcessMemory(read_only=True)`（仅当 fm.exe 运行时）。
- ✅ 实机运行时 free RAM 充足，符合 6 GB 看门狗。

## 后续接手

1. 待 `fm.exe` (PID 2436) 运行：`cd out && python verify_pa_stars_live.py --pid 2436` → 真正实机只读验证，更新 `verify_result.json`。
2. 星级/负潜/青训加权函数：解析 `fm_Data/il2cpp_data/global-metadata.dat`，将 `MethodDefinition` 映射到 `GameAssembly.dll` RVA，重点定位 `FMStarRatingSettings` 相关方法与新生代参数处理方法。
3. 若获得实机快照，对 32,881 球员筛选 15–18 岁样本，统计 PA 分布，补全青训产出验证。
