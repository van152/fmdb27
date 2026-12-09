# 验证路线决议（2026-11-16 晚，用户拍板）

## 一句话

后续验证**不走"自建校验链 + 自制验证产物"这条路**（自家 encoder/decoder 复读，L1 自证，片面且局限）。改为 **editor hook**：hook Pre-Game Editor 自身，借用编辑器内置的加载与 standard tests 能力来验证。

## 为什么改

- 此前把 b42 的「59↔9 校验规则映射」、b44 的「preflight XML 入口」、replicate 语义 diff 当成"校验器能力进度"画百分比——这是**框架错误**。editor 的 standard tests 不是规则表：无集中 rule-function table、`Validating database` 精确字符串不存在，它是在已加载的完整数据库上跑真实场景（生成赛程/算场次/比排名/查杯赛日期/模拟晋降级），无法在代码里复刻成等价校验器。
- 自制验证产物（repacked / records-roundtrip / replicated / batch 包）全部基于**旧档案 0.26.2 / 0.3.2**；用户实际在用的是 `<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.6`（.fmf 11-16 13:36 / .xml 11-16 16:14）。**验证对象过时。**
- 自建验证链的全部"通过 / 0 ERROR / diff=0"按证据口径均为 L1（自家复读）或 L2（独立参照等值），对"编辑器是否真的接受"零回答。

## 新路线：editor hook

- **验证主体** = 编辑器内置的加载 + standard tests（ hinged on 完整数据库运行时）。
- **手段** = Frida attach/spawn Pre-Game Editor：
  - hook 统一错误输出 `sub_140809040`，读第 2 参数（错误字符串 VA）→ VA→文本映射还原真实错误；
  - hook 标准测试入口链 `sub_1400128A0` → `sub_14009CF00` → `sub_1400464A0` → `sub_1400415A0` 打点；
  - hook 门槛字符串判定阶段（save-first `0x1418e3743`、no-leagues `0x1418dce30`、no-db `0x14190bfad`、`Testing league requirements` `0x14193ac05`）。
- **验证对象** = 用户 `editor data` 当前档案（`世界0.3.6.fmf` / `世界0.3.6.xml`），不再用旧 0.3.2 自制产物。
- **分工** = CUA/用户只负责触发 UI（载入、点 standard tests），抓取与判定由脚本完成；目标把验证从人肉操作变成脚本化。

## 降级 / 退役（原"验证"工作重新归类）

| 原定位 | 新定位 |
|---|---|
| b42 `validator_rule_map.json`（59↔9 映射） | 构建期静态参考，不算验证、不算"校验器能力进度" |
| b44 `editor_preflight.py` XML 入口 | 构建期自检（提交前跑一遍），不算验证 |
| `editor_validate.py` / schema 静态校验 | 构建期自检 |
| `replicate` 语义 diff=0 | L1/L2 自证，可作生成器回归，不算验证 |
| README「用户实测清单」5 份旧产物 | 过时作废，仅存档 |
| 状态文档的「校验器能力 X%」进度条 | 取消，改为 editor hook 就绪状态 |

## 硬约束协调

- AGENTS.md 硬约束 1（AI 不主动启动游戏/编辑器、不写用户 Documents、不改现有 Mod）**保持**。
- editor hook 属动态验证，必须在**用户明确授权并参与**下进行：用户启动 editor、放置/选择档案，AI 只做 attach/hook、只读抓取、产物只写工作区。
- 不碰游戏安装目录、不改现有 Mod 的红线不变。

## 状态与执行归属

方向已定（用户 2026-11-16 22:38 拍板）。

**editor hook 真机验收的执行体已指定：pi agent（gpt6terra / gpt6.1terra，可操作电脑），由用户在空闲时间发起、让其操作电脑完成。主会话不主动启动编辑器、不重复规划或认领这一步。** 这里只保留方向/支点/验证对象等静态结论，供届时执行体直接取用。

L4 仍为 0，直到真机 hook 抓到编辑器接受/拒绝的实证。

> 关联：`PLAN_L4_REALMACHINE_20261116.md`（hook 支点与技术细节）、`L4_CHECKLIST_20261116.md` / `L4_CUA_TASKBOOK_20261116.md`（真机操作清单，产物需按 0.3.6 更新）。
