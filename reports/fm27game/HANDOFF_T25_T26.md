# FM27 原始逻辑多代理逆向项目 — 换号无缝交接文档（T25 / T26）

> **历史记录（已过期）**：本文保留 2026-12-04 交接时的机器、任务排程、进程 PID 和截止时间。不要据此启动旧任务、复用旧 PID 或认定仍有后台工作在运行。当前文档入口见 [README](README.md) 和 [报告总导航](reports/PROJECT_GUIDE.md)。安全权限方面，T38 授权书（2026-12-04 16:50）已覆盖本文旧的只读限制；当前操作边界应以 [T38 授权书](runtime/t38/AUTHORIZATION.md) 为准。本文中的逆向证据仍按其采集时的样本和方法解释。

> **交接时间**：2026-12-04 01:42+08:00  
> **最终截止目标**：2026-12-04 09:00+08:00（持续自主推进、自行找深层任务直到 08:35 汇总总报告）  
> **项目根目录**：`<fm27game>`（只读参考基线：`<work-root>\fmrte\fmrte2.0`）

---

## 1. 环境与实机基线（已验证，直接复用）

- **目标进程**：`fm.exe` **PID `2436`**（路径 `<game-root>\Football Manager 27\fm.exe`，RAM ~4.08 GB，系统总内存 64 GB / 空闲 ~30–40 GB）
- **目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
  - Steam build `26797085`，大小 `406,938,072 B`，`SizeOfImage = 0x1849A000`，`Timestamp = 0x6AFF57A2`
  - 实机基址：`0x7FF9BBE50000`
  - 已加载存档：`32,881` 球员、`19,064` 俱乐部、`20,719` 职员，`current_date = 2027-d305` (`0x7eb0131`)
- **核心基础设施（已建好，直接调用）**：
  - 只读内存单通道代理（含文件锁 + 空闲内存 >= 6GB 看门狗）：`<fm27game>\scripts\t25_live_broker.py`
  - 极速 mmap 静态分析工具链：`<fm27game>\scripts\t25_re_toolkit.py`（`rtti / vtable / vtable-name / disasm / xref-call / xref-data / pdata / read-f32`）
  - 基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `meta.json`、`pools_live.json` 224 个活跃对象池、4 个核心单件 `.bin`、500 球员 + 100 俱乐部样本）
  - RTTI 全表缓存：`<fm27game>\runtime\live_t25\rtti_all.txt`
  - 标定配置：`<work-root>\fmrte\fmrte2.0\profiles\fm27\steam-26797085.toml`
  - 实机日期推进监听守护：`t25_live_broker.py watch --out <fm27game>\runtime\live_t25\dated_captures --interval 5`

### 安全红线（绝对不可违背，防止死机）
> **2026-12-04 16:50 更新：本节已由 [`runtime/t38/AUTHORIZATION.md`](runtime/t38/AUTHORIZATION.md) 解除。**
> 现在允许附加调试器、下断点、读写内存、Frida 插桩、远程调用内部函数。
> 工具入口：`scripts/t38_kernel.py` / `t38_frida.py` / `t38_trace.py` /
> `t38_rip_sampler.py` / `t38_snapshot.py` / `t38_desktop.py`，用法见 `runtime/t38/README.md`。
> 仅保留：写前自动备份 + WAL + 回读校验（保险，不阻止任何操作）。
>
> 以下为历史条款，仅供理解旧报告为何采取只读策略：

1. ~~**严禁**附加调试器（`x64dbg`）、**严禁**下断点、**严禁**挂起线程、**严禁**写 `fm.exe` 内存、**严禁**多 GB 全进程 dump。~~（已解除）
2. ~~所有实机分析必须走**只读 Win32 内存读取**~~（已解除，读写均可）
3. **证据纪律（仍然有效）**：禁止猜测/编造公式，所有公式、权重表、RVA、字段偏移必须同时有真实反汇编指令与实机验证脚本交叉确认。

---

## 2. 模型路由与调度实测结论（换号后必看）

| 渠道 / 模型 | 并发策略 | 实测表现与注意事项 |
|---|---|---|
| **`CH-E` `hy4flash-free`**（0.00x 免费） | **严格单并发（=1）** | **极强且完全免费！** `t26_club_finances_ffp_board` 仅 12 分钟完整交付 5 个文件且实机 15/15 PASS。换号后务必**始终保持 1 个免费任务常驻接力**！启动命令见下方。 |
| **Antigravity 原生 `self` 子代理** | 2–4 路按需并行 | 走 Antigravity 自身额度，稳定高速。注意控制并发数避免新号额度过快消耗。 |
| **`qodercn` `MiniMax-M4`** | **停用（不再新开）** | 逆向能力极强但消耗大、用户额度少；等当前 `t25_ca_rca_engine` 跑完后**不要再派新任务**。 |
| **CH-H `gpt-6-luna:high@CH-B`** | 视代理恢复情况 | 01:30 实测本机代理 `127.0.0.1:7897` 连 `chatgpt.com` 报 TLS `ECONNRESET`（`curl.exe -x http://127.0.0.1:7897 https://chatgpt.com/` exit 35）。若后续代理节点恢复可用，启动时务必加 `$env:HTTP_PROXY="http://127.0.0.1:7897"; $env:HTTPS_PROXY="http://127.0.0.1:7897"; $env:NODE_USE_ENV_PROXY="1"` 并用 `$null | pi -p ...`。 |
| **CH-H `deepseek-v4.1-flash-free`** | 仅作轻量辅助 | 容易在探索中途未写文件就退出，不适合单独承担最终交付。 |

**`CH-E hy4flash-free` 单并发标准启动模板（PowerShell）**：
```powershell
Set-Location "<fm27game>"
$prompt = Get-Content -Raw -Encoding UTF8 "<fm27game>\runtime\agents\prompts\<track_name>.md"
$null | CH-E -p --model "hy4flash-free" --permission-mode "bypassPermissions" --output-format "stream-json" "$prompt`n`n请立即自主开工，持续推进直到全部 5 个交付物落盘并实机验证通过。" > "<fm27game>\runtime\agents\logs\<track_name>.jsonl" 2>&1
```

---

## 3. 当前这一波（Wave 1 + Wave 2 首批）状态清单

> **换号接手第一步**：先检查下列每个 `out/` 目录是否已有 `DONE.md` + `REPORT.md` + `verify_result.json`（并重跑对应 `verify_*.py` 核验）。若有任意一条因会话切换未写完最终文件，直接基于其 `out/` 已有中间产物补完验收。

| Track | 执行通道 | 交接时状态 | 输出目录 | Prompt 路径 |
|---|---|---|---|---|
| **`t26_club_finances_ffp_board`** | `CH-E hy4flash-free` | **已完成（15/15 实机 PASS）** | `tracks\t26_club_finances_ffp_board\out\` | `runtime\agents\prompts\t26_club_finances_ffp_board.md` |
| **`t25_ca_rca_engine`** | `qodercn MiniMax-M4` | 收尾中（已产出 54+ 中间/实机/权重扫描文件） | `tracks\t25_ca_rca_engine\out\` | `runtime\agents\prompts\t25_ca_rca_engine.md` |
| **`t25_training_growth`** | `self` 子代理 | 本波运行中 | `tracks\t25_training_growth\out\` | `runtime\agents\prompts\t25_training_growth.md` |
| **`t25_transfer_valuation`** | `self` 子代理 | 本波运行中 | `tracks\t25_transfer_valuation\out\` | `runtime\agents\prompts\t25_transfer_valuation.md` |
| **`t25_match_engine_logic`** | `self` 子代理 | 本波运行中 | `tracks\t25_match_engine_logic\out\` | `runtime\agents\prompts\t25_match_engine_logic.md` |
| **`t25_morale_injury_newgen`** | `self` 子代理 | 本波运行中 | `tracks\t25_morale_injury_newgen\out\` | `runtime\agents\prompts\t25_morale_injury_newgen.md` |
| **`t25_live_singletons_pools`** | `self` 子代理 | **已完成（301 实机单件 / 242 活跃池 364万对象，修复 MEMORY_POOL +0x10 偏移）** | `tracks\t25_live_singletons_pools\out\` | `runtime\agents\prompts\t25_live_singletons_pools.md` |
| **`t25_all_editor_handlers`** | `self` 子代理 | 本波运行中 | `tracks\t25_all_editor_handlers\out\` | `runtime\agents\prompts\t25_all_editor_handlers.md` |
| **`t26_scouting_stars_reputation`** | `CH-E hy4flash-free` | 本波运行中（免费单并发） | `tracks\t26_scouting_stars_reputation\out\` | `runtime\agents\prompts\t26_scouting_stars_reputation.md` |

### 已落盘代表性成果（`t26_club_finances_ffp_board`）
- 19,064 家俱乐部中 **112 家**为完整 `db::CLUB_FINANCE`（vtable `0x4E52C38`），**18,944 家**为 `db::CLUB_FINANCE_BASE`（`0x4E52768`）；build `26797085` 企业设施偏移实测 `0x8AD`（112/112 ∈ [1,20]）。
- 全局单件：`FINANCE_MANAGER` `0x587C600`、`BOARD_TAKEOVER_MANAGER` `0x587C6F8`、`TRANSFER_MANAGER` `0x586CA40`。
- 预算分配公式（`0x1475350`）、赞助分季结算（`0x143CAA0`）、董事会信心权重公式（`0x21CBDD0`）全部完成反汇编还原与 15/15 实机只读验证。

---

## 4. 新号接手后的后续接力任务池（Wave 2 / Wave 3 直到 09:00）

完成上面 9 条线的盘点与验收后，按优先级持续派发（优先让免费 `CH-E hy4flash-free` 单并发无缝接力 + 适量 `self` 子代理并行，**不要停**直到 08:35 汇总）：

1. **`t26_ai_manager_squad_tactics`**：AI 主教练首发排阵、轮换、体能保护、临场换人触发阈值与转会竞价 AI 决策逻辑。
2. **`t26_match_ai_decision_tree`**：基于 `t25_match_engine_logic` 成果，深挖比赛引擎内传球/射门/盘带/抢断/盯人评分函数、定位球执行与 `.jsb` 物理参数在内存中的绑定。
3. **`t26_competition_rules_awards_intl`**：联赛赛程编排、注册/外援规则、积分/排名/升降级、年度奖项（金球/最佳阵容）与国家队征召逻辑。
4. **`t26_promises_dynamics_hierarchy`**：更衣室层级（Team Leaders / Influential Players）、社交圈（Social Groups）、球员承诺（Promises）违约惩罚与队内互动公式。
5. **`t26_staff_coaching_medical_logic`**：教练星级评定（各训练项 1–5 星精确公式）、队医/运动科学家防伤与恢复加成、球探/青训主管（HoYD）对新星性格与 PA 的影响。
6. **`t26_contract_agent_negotiation`**：经纪人性格（Patience/Fee Demands）、合同谈判违约金/出场费/降级条款/续约加薪公式与 AI 报价接受阈值。
7. **`t27_cross_audit_regression`（08:15 启动）**：独立交叉审计员，自动重跑所有 `t25_*` / `t26_*` 的 `verify_*_live.py` 实机脚本，核查反汇编 RVA 证据，产出统一回归报告。
8. **最终总报告（08:35–08:55 产出）**：写入 `<fm27game>\reports\T25_T27_LIVE_ORIGINAL_LOGIC_MASTER_REPORT.md`，汇总全部已确认原始公式、权重表、RVA、单件/对象池地图与实机验证通过率，09:00 前向用户汇报。

---

## 5. 新号一键接手提示词（直接复制发送）

```text
请先阅读交接文档 <fm27game>\HANDOFF_T25_T26.md ，严格遵守里面的安全红线（只读内存、禁止调试器/写内存/全量dump）与模型路由规则（CH-E hy4flash-free 0.00x 免费单并发务必持续接力，不再新开 MiniMax-M4）。
第一步：先验收当前 Wave 1/2 全部 9 个 track 的 tracks\t2*\out\ 产出并补齐未完成项；
第二步：按交接文档第 4 节任务池继续自主找活、派发深层原始逻辑逆向任务，一直持续推进到 2026-12-04 09:00+08:00 前输出最终总报告并完成全量实机回归验证，不要中途停工。
```
