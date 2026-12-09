# Track T28-02: FM27 战术角色与职责（TACTICAL_ROLE IP/OOP 双阶段）关键属性权重表与角色适配度评分算法逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，完整挖出 FM27 战术角色（Tactical Roles & Duties，含 FM27 全新有球 IP / 无球 OOP 双阶段角色）的**关键/推荐属性权重表与角色适配度（Role Suitability）计算公式**！

## 已有精确锚点
- `simatchshared::TACTICAL_ROLE`: vtable **`0x4C5E6E8`**（首 vfunc `0x323F70`）
- `TACTICS_MANAGER`: 全局 **`0x586F940`** → 实机 `0xB0CFA66F90`，vtable `0x50369F8`，已证实双阶段战术布局（IP `@0x118` / OOP `@0x438`）
- `PLAYER_INSTRUCTIONS_MANAGER`: 全局 **`0x587C560`** (`vt=0x5095750`)
- 球员属性偏移与 15×54 CA 权重表：参考 `<fm27game>\tracks\t25_ca_rca_engine\out\weights_extracted.json`

## 核心任务清单
1. **反汇编 `TACTICAL_ROLE` (`0x4C5E6E8`) 全部虚函数与角色对象池/静态表**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `TACTICAL_ROLE`、`ROLE_ABILITY`、`POSITION_ROLE`、`DUTY`、`IN_POSSESSION`、`OUT_OF_POSSESSION` 相关类、活跃池与全局数组。
   - 在实机 PID 2436 中定位已加载的全部战术角色实例（列出 IP / OOP 角色总数、名称、适用位置掩码、默认指令位掩码）。
2. **还原角色适配度（Role Suitability / Role Rating）计算公式与关键属性权重**：
   - 追踪计算“某球员在某角色+职责下的适配度评分”的核心函数 RVA（搜索同时访问 `TACTICAL_ROLE` 属性权重表与球员属性块的代码），还原 Key Attribute vs Preferable Attribute 权重比例（例如 2:1 / 3:1 / 精确浮点权重）与最终归一化公式。
3. **提取至少 20+ 个代表性角色（涵盖门将/后卫/边卫/后腰/中场/边锋/前锋）的真实属性权重**：
   - 从实机内存或 `.rdata` 静态表导出角色的关键属性索引清单（映射到已知 54 属性名）。
4. **实机只读验证脚本**：
   - 编写 `verify_tactical_roles_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `TACTICAL_ROLE` vtable、`TACTICS_MANAGER` IP/OOP 结构、角色实例数量与导出的属性权重表一致性，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有角色权重、公式、常量、RVA 必须来自真实反汇编指令与实机核验，禁止照搬网传攻略或编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_tactics_roles_duties_weights_decomp\out\`）
1. `REPORT.md`
2. `tactical_roles_catalog.json`
3. `verify_tactical_roles_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
