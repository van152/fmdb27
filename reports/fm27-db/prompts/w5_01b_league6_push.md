# W5-01B — FM27 联赛 5 大核心表剩余 `held` 深度闭合（续接 W5-01）

> 执行模型：`gpt-6.2-sol@CH-B`（Wave 1.5 续攻）
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 硬约束：外部目录只读、禁止启动 `editor.exe`/`fm.exe`、不碰 `ext5` / `w5_02` / `w5_03` 的脚本与目录、Python 一律 `py -V:3.12 -B`、诚实 L3 证据（零 `global_exact_primary`、零猜测、L4=0）。

---

## 1. 上一轮（W5-01）基线成果

你刚完成的 `scripts/w5_01_league6_wire_join.py` + `scripts/w5_01_bindings.py` + `scripts/w5_01_replay.py` 已经跑通 `--selftest (rc=0)`，并且把 `server/21 STADIUM` 推到了 **68 / 78（87.2%）**，彻底清除了 240 条跨类误挂与 2,028 条粗糙 `array_region`。

但其余 5 张做联赛最关键的主表仍有 **678 条 `held`**：
- `server/25 COMP`：当前 **19 / 188**（`held = 169`）
- `server/3 CLUB`：当前 **14 / 131**（`held = 117`）
- `server/10 NATION`：当前 **7 / 108**（`held = 101`）
- `server/9 NTC`：当前 **25 / 281**（`held = 235`，`internal = 21`）
- `server/24 TEAM`：当前 **26 / 91**（`held = 56`，`internal = 9`）

---

## 2. 本轮集中攻坚目标（按联赛价值排序）

在现有 `scripts/w5_01_league6_wire_join.py` / `scripts/w5_01_bindings.py` 上直接迭代增强（保留所有已有通过的绑定与零误挂底线），按优先级逐表批量攻克剩余 `held`：

1. **优先级 1：`server/25 COMP` & `client/25`（赛事表）**
   - 攻克 `COMP` `slot[17]` (`0x14080b800` 及子读取器) 里的核心联赛字段：赛事类型、洲际/国家归属、声望、颜色（前景色/背景色/边框色）、历史/参赛队/赛制/子赛事/奖金/转会/纪律/男女足标志等子对象与数组元素；
   - 善用 `scratch/ext2_l3_semantics/out/ida/funcs/`、`scratch/ext3_deep_closure/out/ida/funcs/` 与本任务已存在的 `scratch/w5_01_league6_wire/ida/funcs/`（如缺关键子函数，可在本任务专属 `scratch/w5_01_league6_wire/fm27_editor_work.i64` 用 `idalib` 补反编译，**严禁打开源 IDB**）。

2. **优先级 2：`server/3 CLUB` & `client/3`（俱乐部表）**
   - 攻克 `CLUB`（含 `TEAM_CONTAINER` 基类 + 财务/球衣/设施/球场/青训/声望/转会政策/关系/预备队等行内子对象与列表）的非 `this` 堆指针路径与 `slot[2]` (`0x1408ed8b0` 等) 属性处理器对接；
   - 凡经 L3 确认属于同一列表记录结构（如 `CLUB` 关联球队列表、关联球衣列表、关联设施/财务子对象）的每个子字段，精确绑定其 4CC、中英文名与枚举。

3. **优先级 3：`server/10 NATION`、`server/9 NTC`、`server/24 TEAM`（国家 / 男女足容器 / 球队）**
   - 攻克 `NATION` 的语言/洲际/协议/系数/入籍/货币/风格/颜色/双 NTC 关联；
   - 攻克 `NTC` 的 `FUTURE_REGEN`、青训、球衣/颜色、国家队声望与男女足区分；
   - 攻克 `TEAM`（含 `TEAM_BASE`）的声望、球场、阵型/战术、所属俱乐部/联赛/类型等剩余 `held`。

4. **对真正无 4CC 的内部持久化字段诚实定级**：
   - 如某批 `held` 经 `slot[17]` + `slot[2]` 交叉核对，确证在全部属性处理器中无 4CC 命名（纯引擎内部缓存/版本兼容/填充），请逐条升级为 `internal_persisted` 并附 `reader_va:line` + 负证据说明，与真正未展开的 `held` 清晰区分。

---

## 3. 验收标准

1. **量化目标**：6 大 server 主表（877 列）的 `named` 从 **159/877 (18.1%)** 大幅拉升至 **≥ 450/877 (51%+)**（或 `named + internal_persisted_proven` 达到 **≥ 65%+**），其中 `COMP (25)`、`CLUB (3)`、`NATION (10)`、`TEAM (24)` 均实现显著跃升；
2. **铁律不破**：`global_exact_primary` = 0，零 `array_region` 粗糙贴码，所有新绑定带精确 `reader_va` + `prop_handler_va` + 中英文名 + 枚举；
3. **真实著名实体卡片扩充**：在 `league6_showcase_samples.json` 中展示英超/西甲/中超、曼联/阿森纳/巴萨、英格兰/中国（含男女足 NTC）、老特拉福德的新解码核心字段值（颜色、级别、声望、国家/洲际/球场/设施等）；
4. **重新跑通全套 CLI**：
   - `py -V:3.12 -B scripts/w5_01_league6_wire_join.py --build`（rc=0）
   - `py -V:3.12 -B scripts/w5_01_league6_wire_join.py --selftest`（rc=0）
   - 更新 `scratch/w5_01_league6_wire/out/{REPORT.md, DONE.md, coverage_delta.json, league6_wire_schema.json, league6_showcase_samples.json}`。
