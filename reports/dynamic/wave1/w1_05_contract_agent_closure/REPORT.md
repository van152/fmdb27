# W1-05 合同对象体解码、条款向量 & 经纪人谈判逻辑动态核验

**目标**：攻克旧 `t26_contract_agent_negotiation` + `t37_contract_negotiation_fix` 的 2/4 FAIL。
**数据**：2026-12-09 实机直采，FM27 Steam build `26797085`，模块基址 `0x7FFB8A2D0000`，存档 `2026-d099`。
**验证**：`python verify_w1_05.py` → `overall_pass=true`，**42/42 PASS**（见 `verification.json`）。

> 证据标签：`[L4-动态实机闭环]`=本波实机二进制/JSON 现算；`[L3-静态反汇编确认]`=DLL 定点反汇编；`[已证伪旧结论]`=推翻旧报告；`[待Wave2/3动态Hook]`=必须交互触发才能观测，绝不伪造。

---

## 1. 结论摘要（旧 2/4 FAIL 的处置）

| 旧失败项 | 本波结果 | 证据 |
|---|---|---|
| 拿不到实机合同样本、Linux 无法回测 | **已闭环**：`players_sample.bin` 解析出 **9,889** 份 200 字节 FULL_CONTRACT 对象，全部字段级解码并在本地跑回归 | `[L4-动态实机闭环]` |
| 基址错位 / 池 header 解析错误 | **已闭环**：以本波 base 重算 vtable RVA 得 `0x4C5DFB8`（9,889/9,889 命中）；池头 `slot_size` 正确在 `+0x38` 低 32 位，旧脚本读成了 `+0x28` 指针低 32 位 | `[L4-动态实机闭环]` `[已证伪旧结论]` |
| 条款向量 kind 枚举与 28 种条款表 | **部分闭环 + 修正**：entry 布局被推翻并重写；堆外条款项未抓包，kind 直方图/T29 名称表仍缺 → Wave3 | `[L3-静态反汇编确认]` `[待Wave2/3动态Hook]` |
| 报价接受/拒绝状态机、佣金/签字费/解约金公式 | **未闭环**：确认了结构/状态校验链而非数值阈值；保留为 Wave3 Hook | `[L3-静态反汇编确认]` `[待Wave2/3动态Hook]` |

**不得误读**：本波没有声称还原完整谈判公式；`reimpl_contract_negotiation_v2.py` 只复刻有指令与字节双重约束的片段。

---

## 2. 合同对象体字段级解码（N=9,889）

`[L4-动态实机闭环]` 全部 9,889 份对象 vtable 指针 = `0x7FFB8EF2DFB8`，减本波 base `0x7FFB8A2D0000` 得 RVA `0x4C5DFB8`，命中率 **100%**（与旧 T26 的 `0x4C5DFB8` 一致，证明旧失败是跨 PID/base 误用绝对地址，不是 RVA 漂移）。

| 偏移 | 类型 | 实机取值/分布 | 证据与语义 |
|---|---|---|---|
| `+0x00` | ptr | `0x7FFB8EF2DFB8` ×9889 | FULL_CONTRACT vtable |
| `+0x08/0x10/0x18` | ptr | 人物/上下文引用 | `[L4]` 对象关系 |
| `+0x20` | i32 | min 0 / max 3,413,698 / mean 17,331.27 / median 2,662 / 0 值 57 | 工资基值；`[L3] 0x2413CC2` 写入、`0x24137C0` 读取 |
| `+0x38` | u32 | 0 占 2,491；其余为 10~28 的小整数 | 状态码/角色码，语义 `[待Wave2]` |
| `+0x3C` | u64 | `0xFFFFFFFFFFFFFFFF` ×9,666 | 哨兵 |
| `+0x44` | u32 | 年<<16 \| 低 16；低 16 常见 `0x1A21`（3,645 份） | 起始/生效日；`0x1Axx` 为标记变体，`[L3] 0x24138E7` 传入日期 helper |
| `+0x48` | u32 | 到期年：2027×4,413 / 2026×2,120 / 2028×1,565 / … | 到期日；低 16 = 181(5,281)、365(2,564)、182(1,332)、366(203) → 典型 6/30 与年末 |
| `+0x4C` | u32 | 复核/续约起点日 | `[L4]` |
| `+0x50` | u32 | `0x076C0001` 为主（1900, d1） | 默认日期哨兵 |
| `+0x54/0x56` | u16/u16 | 小整数 | 球队角色/承诺字段候选，`[L3]` 未定位属性码 |
| `+0x5A/0x5C/0x5D` | u16/u8/u8 | `20/40/60/80...`、`255` 哨兵 | 标志位组 |
| `+0x68/+0x70/+0x78` | 3×ptr | 非空 9,776 / 9,889 = **98.86%** | 条款向量 `(begin,end,capacity_ptr)` |
| `+0x80/+0x88/+0x90` | 3×ptr | 非空 257 | 第二向量（用途 `[待Wave2]`） |
| `+0x98` | ptr | 8 份非空 | 未知引用 |
| `+0xC3/+0xC4` | u8/u8 | `1`×9,434 / `255`×9,340 | 尾部标志 |

**工资单位**：周薪 GBP 量级判断来自 `[L3]` 写入点 + `[L4]` 实机分布，未取得 UI 真值，故标注为 `[L3/L4]` 推断而非独立验证。

---

## 3. 条款向量：T29 布局被证伪

`[L3-静态反汇编确认]`（`0x24136A0`，逐字节核对机器码）：

| 旧 T29 主张 | 本波反汇编事实 | 结论 |
|---|---|---|
| `u16 kind` 存于 `+6`，big-endian（`rol ax,8`） | `0x2413804: 38 58 06` = `cmp byte [rax+6], bl`；`0x241388B: 88 5A 06` = `mov [rdx+6], bl` | `[已证伪旧结论]` kind 是 **u8 @+6** |
| `+7` 未定义 | `0x241388E: C6 42 07 00` = `mov byte [rdx+7], 0` | `+7` 是 tag 字节，恒写 0 |
| condition `u16 @+4` | `0x2413885: 66 C7 42 04 FF FF` | 保留，sentinel `0xFFFF` |
| kind 域无界 | `cmp bl,0x29` + `bt r9, r8`，`r9=0x3002778EF38` | kind 比较域 `0..0x29`；仅掩码内 kind 读取 condition |

**正确 entry 布局**：`u32 amount@+0 | u16 condition@+4 | u8 kind@+6 | u8 tag@+7`，8 字节/项。

**实机向量统计** `[L4]`：有向量 9,776 份；条目数分布 top：`3→5,424`、`4→2,636`、`2→782`、`5→660`、`6→192`、`0→113`。有条款合同平均工资 17,436.79，无条款 8,202.64（描述性差异，非因果）。

**kind 直方图**：`null`。`[待Wave2/3动态Hook]` 条款项位于 `begin..end` 指向的堆外内存，`players_sample.bin` 只含对象体，未包含该堆区；因此 **不能用本波数据验证 T29 的 28/30 种 kind→名称表**，也不编造分布。Hook 配方见 §6。

---

## 4. 静态反汇编链与已确认常量

| 函数 RVA | 已确认行为 | 证据 |
|---|---|---|
| `0x24136A0` | `desired = min(i32(contract+0x20) * factor, 0x1DCD6500)`；factor 由 vfunc `[vtable+0x40]` 取属性；随后遍历 `+0x68` 向量，按 kind/condition 掩码覆盖或新增条款项 | `[L3]` |
| `0x2413CA0` | `contract+0x20 = edx` → call `0x24136A0` → `candidate = trunc(f32(wage) * 1.1f)`；`r8b==0` 时 `cmove` 保留原工资；删除 kind `0x0C/0x0D/0x13` 中 `amount <= candidate` 的项 | `[L3]` |
| `0x2413AC0` | `tier = clamp(attr[0x41] // 10, 2, 20)`，`deduction = trunc(f32(tier*0.04f) * delta_wage)`，`result = wage - deduction` | `[L3]` |
| `0xDBB790` | 入口 call `0x1AD84E0`；多组 `[rdi+0x7D0..0x7E0]` 状态检查；最多 `0x3C` 项循环，call `0x1AD8BE0` 与 `0x1D53250` | `[L3]` |
| `0x1AD84E0` | 读取提案向量两项，逐项 call `0x1AD8BE0` → `0x1D53250` → vfunc `+0x70` → `0xCACBE0` | `[L3]` |
| `0x1AD8BE0` | `kind 1..11` 跳表 @`0x4F14AAC`；kind 5/6 共用默认 `0x1AD90B1`；构造 0x90/0xA0/0xD0 字节对象 | `[L3]` |
| `0x1D53250` | 逐字段检查提案 `+0x38/+0x40/+0x48/+0x58/+0x5C/+0x60/+0x64/+0x84/+0x85/+0x8D` 等，返回 al 作为门控 | `[L3]`，最终 accept 位 `[待Wave2/3]` |

| 常量 | 机器值 | RVA / 指令 | 备注 |
|---|---|---|---|
| 工资上限 | `0x1DCD6500` = **500,000,000** | `0x24137CB` (`cmp rcx, imm32`) | `[已证伪旧结论]` 旧 T26/T37 写成 30,000,000（真值 0x1C9C380）。实机 0/9,889 触顶 |
| 续约乘数 | `0x3F8CCCCD` = f32 `1.1000000238` | `0x4C5D400` | `[L3]` |
| 诉求步进 | `0x3D23D70A` = f32 `0.0399999991` | `0x4DE7E48` | `[L3]` |
| condition 敏感掩码 | `0x3002778EF38` | `0x24137EE` (`movabs r9`) | `[L3]` |
| 工资相关 clause kind | `0x0C / 0x0D / 0x13` | `0x2413E91 / 0x2413DD2 / 0x2413DCD` | `[L3]` |

---

## 5. 池头修复（旧 T26 误读已复现并推翻）

`[L4-动态实机闭环]` 72 字节池头正确布局：

| 偏移 | 含义 |
|---|---|
| `+0x00` | 首 chunk 指针 |
| `+0x08` | 容量基数（常见 `0x1000`） |
| `+0x10/0x18/0x20` | begin / end / last 指针 |
| `+0x30` 低/高 u32 | free_count / capacity |
| `+0x38` 低/高 u32 | **slot_size** / high_water |
| `+0x40` 低/高 u32 | chunk_size / watermark(100) |

| 池 | RVA（本波） | free | capacity | slot_size | high_water | chunk |
|---|---|---|---|---|---|---|
| AGENT | `0x587F430` | 0 | 242 | **224** | 242 | 64 |
| BASIC_CONTRACT | `0x586C7B8` | 69 | 1,550 | **40** | 1,619 | 128 |
| ACTUAL_PERSON_EXTRA_CONTRACTS | `0x5883540` | 63 | 2,310 | **32** | 2,373 | 64 |
| B_CLUB_CONTRACT | `0x587C9B8` | 0 | 15 | **104** | 15 | 128 |
| FAILED_CONTRACT_NEGOTIATION_INFO | `0x587CD28` | 0 | 33 | **32** | 33 | 128 |
| FULL_CONTRACT | `0x586C860` | 未在 raw header 抓包中 | — | 200（对象体实读） | — | — |

旧脚本把 `+0x28` 指针低 32 位当 `slot_size`（如 BASIC_CONTRACT 得 4,037,147,792），把 `+0x00` 指针字节 4 (`0x82`=130) 当 `used`，把 `+0x18` 低 32 位当 `free` —— 已由 `decode_pool_header()` 精确复现并标为 `[已证伪旧结论]`。旧 T26 的 `FULL_CONTRACT 0x586C810` 与本波 `0x586C860` 不符，按本波实机 RVA 采用。

`AGENT_MANAGER` / `CONTRACT_MANAGER` 全局 RVA 本波抓包未包含，保持 `[待Wave2/3动态Hook]`，不声称复核。

---

## 6. 实机回归（描述性，非公式）

`[L4-动态实机闭环]` N=9,889，特征来自 `players_corpus_all.json` 与合同工资按 `idx` 连接：

| 指标 | 值 |
|---|---|
| R² | 0.272936 |
| MAE | 17,115.90 |
| 最大绝对误差 | 3,330,592.48 |
| Pearson r（ca） | 0.4927 |
| Pearson r（rep_world） | 0.5168 |
| Pearson r（rep_home） | 0.4846 |
| Pearson r（rep_cur） | 0.4651 |
| Pearson r（pa） | 0.4640 |

**年龄/联赛字段未进入本波 corpus**，故不输出年龄/联赛系数；`[待Wave2]` 需从球员对象体补抓年龄与俱乐部/联赛引用后再回归。线性模型仅作关联基线，**不是游戏工资公式**。

---

## 7. Wave 3 动态 Hook 精确配方

目标：补齐堆外条款项、r8b 来源、accept/reject 位、佣金/签字费/解约金。仅在游戏模拟逻辑下断点，不涉及保护层/反调试。

| # | 断点 RVA | 触发时机 | 需记录寄存器/内存 | 目的 |
|---|---|---|---|---|
| 1 | `0x24137D9` | 合同更新调用 `0x24136A0` 后 | `rcx=contract`；`qword[rcx+0x68]/+0x70/+0x78`；dump `[begin, end)` 每 8B：`u32 amount, u16 condition, u8 kind, u8 tag` | **补抓条款堆外项**，验证/重建 T29 kind 分布 |
| 2 | `0x2413CA0`（入口） | 谈判界面提交续约/报价 | `rcx=contract`, `edx=new_wage`, `r8b=renewal_flag`；`[rcx+0x20]` 写前/后 | 确认 `1.1x` 触发条件 `r8b` 来源 |
| 3 | `0x2413CD1` / `0x2413CD9` | 同上 | `xmm0`（乘前/乘后）、`edi=candidate` | 验证 float32 截断 |
| 4 | `0x2413AC0`（入口） | 工资诉求调整 | `rcx`, `rdx`（对比合同）, `r8+0x41`（属性字节）；常量 `0x4DE7E48` | 确认 0.04f/tier 语义 |
| 5 | `0xDBB7D0` | 报价校验入口 | `rcx=offer`, `rdx=context`, `r8d` | 锁定报价对象 |
| 6 | `0x1AD8C09` | 逐条款构造 | `edx=kind(1..11)`, `rcx=out`；跳表 `0x4F14AAC` | kind→对象类型映射 |
| 7 | `0x1AD85B7` / `0x1AD86C5` | 条款校验 | `byte[rsp+0x23]=kind`, `qword[rsp+0x28]=条款对象` | 条款被采纳/丢弃判定 |
| 8 | `0x1D53250`（入口与返回） | 字段逐项校验 | `rcx=offer` 的 `+0x38/+0x40/+0x48/+0x58/+0x5C/+0x60/+0x64/+0x84/+0x85/+0x8D`；`rdx=context`；返回 `al` | accept/reject 门控链 |
| 9 | `0x1AD85E0` / `0x1AD86EE` | vfunc `+0x70` 返回 | `al`（旧报告见 `0x0B`/`0x04` 分支） | 状态机转移条件 |

**触发配方**：加载 `FM27-DIAG-CLEAN-NO-FMF-0409.fm`，进入任意合同谈判 UI（续约到期合同、提交报价）；在 `0x2413CA0` 下断后逐步执行，按上表 dump。若要抓年龄/联赛，额外从球员对象体补抓相应偏移并与 `players_corpus_all.json` 的 `idx` 对齐。

---

## 8. 交付物与复现

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本报告 |
| `contracts_live_decoded_summary.json` | 9,889 份合同解码统计、池头、常量、回归结果、修正清单 |
| `reimpl_contract_negotiation_v2.py` | 解码器 + 可复刻算术片段 + 回归 |
| `verify_w1_05.py` | 42 项自检，全部从原始数据/DLL 现算 |
| `verification.json` | `overall_pass=true`，42/42 |

复现命令（在本目录）：

```bash
python reimpl_contract_negotiation_v2.py
python verify_w1_05.py
```

**证据纪律**：所有 L4 数字均来自本地实机抓包，L3 常量/机器码由 `pefile` 从 DLL 现读；未将合成测试冒充实机回测，未对未抓包的状态机或条款 kind 分布作任何填充。
