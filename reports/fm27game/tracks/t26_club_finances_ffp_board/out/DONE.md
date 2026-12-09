# T26-01 完成摘要

**状态：全部 5 个交付物已落盘；实机只读验证 15/15 项通过。**

## 关键发现

1. **完整 vs 精简财务记录**：19,064 家俱乐部中仅 **112 家**使用 `db::CLUB_FINANCE`（vtable **0x4E52C38**，与标定配置一致），18,944 家使用 `db::CLUB_FINANCE_BASE`（vtable 0x4E52768）。越过 base 对象尾部读预算字段会得到浮点位模式假值，必须按 vtable 过滤。
2. **字段真值**：balance 0x0C、transfer_budget 0x7C4、next_transfer 0x7CC、total_wage_budget 0x808、wage_budget 0x814、next_wage 0x834（−1 哨兵）、ticket_price 0x864 (f32)、corporate **0x8AD**（build 26797085 覆盖；112/112 在 [1,20]，旧值 0x8A9 全为 0）。
3. **全局单件**（只读指针扫描实测）：FINANCE_MANAGER 全局 0x587C600、BOARD_TAKEOVER_MANAGER 0x587C6F8、TRANSFER_MANAGER 0x586CA40。
4. **预算公式**（`0x1475350`，由 `0x1966F70` 调用）：换算率 = `trunc(32/rate)`，rate 按球队声望分档 0.375/0.275/0.225/0.175/0.075/0.025…；预算基数 `(3n²+750)*rep − |balance| + 1,000,000`，封顶 `rep²+1,500,000`，再乘联赛系数 0.275/0.333 与 0.75；薪资预算超限时同步抬高 0x808/0x834。
5. **赞助结算**（`0x143CAA0`）：`per_season = total / clamp(seasons,1,30)`，seasons 由日期跨度（≥331 天进 1 位）推出；`0x143C760` 的 4 字符 hash setter 交叉验证了预算字段偏移。
6. **董事会信心**（`0x21CBDD0`）：`w=(rating−1)*0.55/19+0.05`（rating∈[1,20] → w∈[0.05,0.60]），`score=trunc(A·w)+trunc(B·(1−w))`，clamp [1,1000]；合并 `0.6·A′+0.4·B′`；新闻生成器 `0x1D27CF0` 引用 board/supporter/total confidence。
7. **FFP**：规则分类串位于 0x4EF5C55–0x4EF5F6D（周期口径、收支项、embargo/扣分/工资帽等制裁、触发条件），重算补丁在 `0x197CF50` 注册。

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告：RTTI/vtable 表、结构体布局、函数 RVA 与反汇编摘要、公式、实机统计、未解边界 |
| `finance_board_catalog.json` | 25 类 / 27 vtable / 7 关键函数 / 常量 / 单件 / 池 / 40 条样本的结构化目录 |
| `verify_club_finances_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机验证输出（all_pass=true，15 项检查，19,064 家扫描统计） |
| `DONE.md` | 本文件 |

辅助工作文件在 `out/work/`（vtable 解析、全量扫描、反汇编摘录），工具脚本在 `scripts/t26_*.py`。

## 未解边界

- FFP 重算补丁目标函数与逐条阈值；转会收入留成百分比字段偏移；对象池 `used/free` 与 112 条记录的对应关系；信心在 MANAGER 对象内的实机字段偏移。均未臆测，详见 REPORT.md 第 5 节。
