# Track T26-07: FM27 经纪人性格、合同谈判、薪资诉求、条款定价与 AI 报价接受阈值原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436，38,778 份 `FULL_CONTRACT` 池对象已加载）**，挖出 FM27 合同谈判与经纪人系统的原始游戏逻辑：
1. **经纪人管理器与性格属性（`AGENT_MANAGER` `0x587c6d0`, `vt=0x4dfc6c0`）**：定位 `AGENT` / `CONTRACT_OFFER` / `CONTRACT_NEGOTIATION` 相关 RTTI、vtable、活跃对象池与字段偏移（Patience 耐心、Fee Demands 佣金诉求、Willingness to Negotiate、与主帅关系）。
2. **薪资期望与续约加薪公式**：反汇编球员期望周薪（Desired Wage）随 CA/PA、声望、俱乐部财政/联赛薪资水平、年龄、定位（Star Player / Squad Player 等）的计算函数 RVA 与常量表。
3. **谈判耐心度扣减与破裂阈值**：反汇编报价与期望偏差导致经纪人耐心下降、走人（Walk Away）或接受（Accept）的真实机器码分支与阈值。
4. **条款折算与解约金/佣金计算**：追踪出场费、进球奖、解约金（Release Clause）、降级解约/降薪、签字费、经纪人佣金在谈判评估中的折算权重。
5. **实机只读验证脚本**：编写 `verify_contract_agent_live.py`（写入 `out/` 目录内！），只读抽样实机 `FULL_CONTRACT` 池（`0x586c810`, 38,778 条）与 `AGENT_MANAGER`（`0x587c6d0`）及 1,000+ 球员合同周薪与 CA/声望分布，输出 `verify_result.json`。

## 安全红线与基线资产
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（`t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
2. 复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json` 与 `active_pools_enriched.json`（含 `FULL_CONTRACT` 池 `0x586c810`、`AGENT_MANAGER` `0x587c6d0`）、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\scripts\t25_re_toolkit.py`。
3. **证据纪律**：禁止编造公式，所有 RVA/常量/字段偏移必须有真实反汇编与实机验证。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_contract_agent_negotiation\out\`）
1. `REPORT.md`
2. `contract_agent_catalog.json`
3. `verify_contract_agent_live.py`（必须落盘在 `out/` 目录内）
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
