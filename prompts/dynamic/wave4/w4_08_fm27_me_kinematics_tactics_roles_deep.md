# W4-08｜FM27 比赛引擎热路径运动学 (`0x4700000–0x4980000`)、战术指令与 19 类角色职责深度逆向

> **任务编号**：`w4_08_fm27_me_kinematics_tactics_roles_deep`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_08_fm27_me_kinematics_tactics_roles_deep`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
Wave 2 (`W2-D2`) 已通过 `.pdata` 定位了 22 条赛中真机热路径 RIP 所属函数边界（`wave2\w2_d2_match_engine_hotpaths_rip_bp`），但高层语义仅做了粗粒度分类；Wave 1 (`W1-04`) 已抓出 19 条实机 `0x58` 字节 Role Registry 记录（`captures\wave1\role_registry_live.json`）。
现在请你做**硬核、深语义的机器码级拆解**（不要笼统贴 `physics_kinematics` 标签！）：
1. **深度反汇编 Top 15 赛中真机热函数（`0x4700000–0x4980000`）**：完整追踪浮点常量、向量运算、tick 步长（dt）、传球/射门/盘带/拦截/跑位评分公式、球体运动学（阻力/旋转/弹跳/速度衰减）与球员加减速/转向半径公式。
2. **团队战术指令与球员个人指令消费点**：定位心态（Mentality）、节奏（Tempo）、传球直接度（Directness）、防线/逼抢线高度（Defensive/Engagement Line）、宽度（Width）在比赛引擎中的精确乘数/偏移常量。
3. **Role Registry（19 条 `0x58` 记录）↔ 比赛引擎行为映射**：解码 `role_registry_live.json` 与 `singleton_tactics_manager.bin` 中的职责（Defend/Support/Attack/Automatic）与默认个人指令位掩码，打通“选一个角色+职责 → 引擎里到底改了哪些参数”的闭环。
4. **交付 `reimpl_me_tactics_kinematics.py`、`verify_w4_08.py`、`verification.json` 与 `REPORT.md`**（所有公式均附精确 RVA 与指令证据）。

## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>\bin\game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`）
  - FM24 主引擎二进制：`<fm-dynamic>\bin\fm24\fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 为代码段 `VA 0x1000..0x557F000`，`.idata` 为只读数据段）
  - FM27 真机快照：
    - Wave 1：`<fm-dynamic>\captures\wave1\`（12,815 实机球员含 9,889 合同块、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>\captures\wave2_dynamic\`（13,316 球员 8天/46天全量快照、8 人内存扰动因果、1,540 次 14×54 CA 矩阵、22 条赛中热 RIP）
    - Wave 4：`<fm-dynamic>\captures\wave4_fm27\`（多里程碑长周期快照 `snap_t0 / snap_t_hook10 / snap_t_jan / snap_t_feb / snap_t_apr` + 实机 inline detour hook `valuation_inline_hooks.json`）
  - FM24 真机动态快照：`<fm-dynamic>\captures\wave4_fm24\`（1,540 次原生 `0x019CA010` 14×54 CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚/多位置扫频、实机发现对象池 `t0/t1` 二进制快照、FM24 实机 Active vs Idle 热 RIP）
  - 历史成果：`<fm-dynamic>\wave1\`、`wave2\`、`wave3\`、`SUMMARY_WAVE1_TO_3.md`、`legacy_mirror\fm27game\`、`legacy_mirror\fm27db\`、`legacy_mirror\fm24db\`
  - 本地 Python：`python`（已装 `pefile`, `capstone`, `numpy`, `scipy`, `pandas`）
- **严禁触碰**：禁止分析或触及任何 DRM/Denuvo/反作弊/加壳保护区段（如 FM24 `.arch` 等保护区段），仅分析纯游戏模拟逻辑代码与实机业务数据。
- **诚实与 Fail-Closed 铁律**：
  - 每一条结论必须明确标注证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
  - 严禁编造偏移、公式或测试结果；推翻旧结论必须给出原始字节/反汇编指令/实测分布证据。
- **强制交付物（全部落盘到你专属的独立输出目录）**：
  1. `REPORT.md`：中文深度技术报告（结构清晰、带精确 RVA/汇编证据、公式、量化统计表、旧结论纠偏表）。
  2. 可执行的复现/重实现脚本与自测验证脚本 `verify_*.py`（必须亲自运行通过）。
  3. `verification.json`：由 `verify_*.py` 真实跑出落盘的结构化机器校验结果（含 `all_pass`、样本数、误差/通过率、关键发现摘要）。
  4. 任务收尾前必须检查 `REPORT.md` 和 `verification.json` 均已实际落盘非空后再结束。
