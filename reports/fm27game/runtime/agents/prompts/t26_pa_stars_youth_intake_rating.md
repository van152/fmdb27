# Track T26-10: FM27 负潜（PA -1..-10）映射表、CA/PA→星级评定公式与青训评级/球探误差精确逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436，32,881 球员 / 19,064 俱乐部 / 20,719 职员）**，彻底攻克前序 `t25_ca_rca_engine` 与 `t26_scouting_stars_reputation` 留下的三大最高价值未解核心逻辑：

1. **负潜（Negative PA: `-1..-10` / `-15..-105` 等随机潜力档位）映射表与随机生成函数**：
   - 在 `game_plugin.dll` 中定位负潜值转正潜 `[min_PA, max_PA]` 区间的查表/分支函数 RVA 与完整常量表（验证经典 `-10 → [170,200]`、`-95 → [160,190]`、`-9 → [150,180]` 等是否在 FM27 存在变动或新增档位）。
2. **CA / PA → 0.5–5.0 星级评定（Current / Potential Ability Star Rating）精确公式**：
   - 参考前序锚点：`<fm27game>\tracks\t26_scouting_stars_reputation\out\REPORT.md`（已定位 `SCOUT_MANAGER=0x586CDD8`、`0x16721F0`、`0x166B6C0` 浮点表 `0x4E8B5FC`/`0x4E8B628`、球员 CA/PA=`0x264/0x266`、职员 JPA/JPP=`0x2C/0x2D`）。
   - 定位将球员 CA/PA 相对本队/联赛基准 CA 换算为 1..10 半星（0.5–5.0 星）以及白星/黑星不确定区间的真实函数 RVA、阈值表与球探 JPA/JPP 误差注入逻辑。
3. **俱乐部青训评级（Youth Rating / Youth Recruitment / Junior Coaching）与青训产出 PA 分布**：
   - 定位国家 `YOUTH_RATING`、俱乐部青训设施/招募/青训教练等级对新星（Newgen）初始 CA/PA 分布的加权函数 RVA，并在实机 32,881 球员中筛选 15–18 岁年轻球员统计 PA 分布。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（`t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
2. 复用 `<fm27game>\scripts\t25_re_toolkit.py`、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\tracks\t25_ca_rca_engine\out\DONE.md`、`<fm27game>\tracks\t26_scouting_stars_reputation\out\DONE.md`。
3. 禁止猜测公式，所有 RVA/常量/表格必须来自真实反汇编或实机只读核验。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_pa_stars_youth_intake_rating\out\`）
1. `REPORT.md`
2. `pa_stars_youth_catalog.json`
3. `verify_pa_stars_live.py`（落盘在 `out/` 目录内）
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
