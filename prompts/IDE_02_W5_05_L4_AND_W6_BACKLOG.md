# IDE-02 — 收尾 L4 真机验收（W5-05）与后续可选联赛深度补全清单

> **用途**：供在 IDE 中按需执行（因为 W5-05 需要你先关闭桌面上打开的 `editor.exe` 窗口，不宜在后台 CLI 强行处理）。
> **工作区**：`<source repo>`（完成验收后再同步新枚举结论到开源版 `<open-source repo>`）。

---

## 任务 A（推荐优先完成，5 分钟）：补跑 `w5_05_l4_verify.py` 完成 L4 闭环

### 背景
阶段 2 的 `scripts/w5_05_l4_verify.py` 已经开发完成并通过了安全防线与离线校验，但因为运行前检测到桌面已有 `editor.exe`（PID 21592）打开，脚本严格遵守“不挂载、不强杀用户进程”红线而主动停在 `preflight`。

### IDE 执行步骤
1. **人工关闭桌面上已打开的 FM27 Pre-Game Editor (`editor.exe`)**，并确认无残留进程：
   ```powershell
   Get-Process editor -ErrorAction SilentlyContinue
   ```
2. **执行单点隔离 L4 验收**（脚本内置：28 档原盘只读 SHA-256 前后比对 + write-restricted token + kill-on-close Job + 一次性隔离 profile）：
   ```powershell
   Set-Location <source repo>
   py -V:3.12 -B scripts/w5_05_l4_verify.py --build
   py -V:3.12 -B scripts/w5_05_l4_verify.py --selftest
   ```
3. **检查产出**：
   - `scratch/w5_05_l4_verify/out/hard_enums_l4_dump.json`：核查 15 个硬枚举（重点是静态尚未完全拿全的 `crrp`, `mdjc`, `mdnj`, `nprl`, `ovrl`）是否从 `0x1405F6E00` 运行时内存成功捕获整数映射；
   - `scratch/w5_05_l4_verify/out/l4_league_field_verify.json`：核查 `Cyfn=1879`、`Csnm`、`cnam`、`kickoff=1515` 是否在原生 `Import → Prepare Rules → Test Rules` 下全绿通过、0 致命错误；
   - 若某些枚举为惰性注册（启动未触发），按 `REPORT.md` 提示记录真实边界，不做臆测。
4. **回灌数仓与开源词典**：
   - 将 L4 实证通过的硬枚举整数表同步写入 `w5_04` 联赛数仓与开源版 `<open-source repo>/schemas/`（仅保留纯整数↔英文/中文标签映射，不含版权大段文本）。

---

## 任务 B（按需开启，仅当你做联赛又遇到具体缺字段时再做）

经过本轮 阶段 5 后，FM27 全库 13 个 `.dat` / 30 个特殊成员已 **100% 字节闭合**，联赛规则组（80 XML / 4,723 字段）和 `db_changes`（9 实体 / 1,918 字段）写词典已全覆盖。后续只剩 3 个深水区，**无需一次性全做，缺哪块再开哪块**：

1. **B1 — `COMP (25)` 剩余赛制/历史/奖金列表 + `CLUB (3)` 财务/设施细项**
   - 现状：`COMP` 已具名 69/188（`held=119`），`CLUB` 已具名 30/131（`held=101`）；`CLUB_FINANCE_BASE` 入口 `0x14115fe40` 已定位。
   - 触发时机：当你需要从原版底库批量读取俱乐部精确转会预算/工资预算/青训设施等级/历史冠军列表时再补。
2. **B2 — `NTC (9)` `FUTURE_REGEN` 与 `TEAM (24)` 战术/指针路由**
   - 现状：`NTC` `FUTURE_REGEN` 已定位构造器 `0x140f30640` 和 reader `0x140f31610`；`TEAM` 已具名 26/91。
   - 触发时机：当你需要批量修改/分析国家青训随机人分布或球队阵型/战术预设时再补。
3. **B3 — 联赛 XML 构建工具直连 `fm27_league_warehouse.sqlite`**
   - 让 `w4_07`～`w4_10`（及开源版通用联赛构建 CLI）直接查询 `fm27_league_warehouse.sqlite`，自动填准 `odvl` 初值、自动校验 `nation`→`NTC`（367 条搬迁字段）与男女足 UID 冲突，彻底减少手工改 XML 的报错。
