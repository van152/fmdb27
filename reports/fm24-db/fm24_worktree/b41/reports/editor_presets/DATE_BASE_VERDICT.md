# 日期基准冲突裁决与转换回归

## 结论

| 字段 | 最终约定 | 置信度 | 依据摘要 |
|---|---|---:|---|
| 日历 `mont` | **1 基**：1=Jan … 12=Dec | 高 | 原始用户 XML 的人类可读月份与日期/星期一致；editor.exe 静态月份表 ID 为 1..12；UCL 官方赛历的月份也吻合 |
| 星期 `dyow` | **1=Sun … 7=Sat** | 高 | 原始 XML 的 179 个完整日期+weekday 配对无不匹配；editor.exe 静态星期表给出对应 ID |
| 赛季窗口 `dtrn.stmn/enmn` | **1 基**：1=Jan … 12=Dec | 高 | 1,003 个完整 preset season-window 记录的两个字段都只出现 1..12、没有 0；`enmn=12` 出现 216 次；与 exe 月份 ID 及年历模板吻合 |
| 年份 | 日历记录中的 2000/2001 仍是 `base_year=2000` 相对模板年份 | 高 | 该裁决只改月份映射，不改相对年份语义 |

**纠正上轮误判：**上轮把 `stmn/enmn` 解释成 0 基，是从旧转换器的 `MONTH_NAMES[value]` 下标实现反推语义；这不是独立证据。全量语料的 `stmn/enmn` 实测值域为 1..12，且常见 `1..12` 年历窗口应解为 Jan–Dec。因此日历 `mont` 和季节窗口月份虽然用途不同，数值基准相同，均为 1 基。旧的 0 基转换会把 month=12 输出为空字符串。

## 三源证据

| 独立来源 | 观测 | 对月份/星期的含义 | 置信与边界 |
|---|---|---|---|
| 用户原始 XML：`<home>/Documents/Sports Interactive/Football Manager 2024/editor data/世界0.3.2.xml` | 89 个完整 `year/month/day_of_month` 日期记录；92 个 `month` 字符串值。月份 token 分布：`jan=3, feb=9, mar=7, apr=9, may=12, jun=7, jul=7, aug=9, sep=6, oct=11, nov=7, dec=5`。5 条完整日期含 weekday，按人类可读月份计算 0 mismatch。 | XML 本身用 `jan`…`dec` 字符串表达日历月份，不是 0 基整数。 | 直接用户文件，月份/日期为编辑器 XML 金标准；该文件 weekday 样本较少。 |
| 用户原始 XML：`…/中国入欧洲.xml` | 175 个完整日期记录；179 个 `month` 字符串值（`apr=14, jun=130, jul=30, nov=1, dec=4`）。174 条完整日期带 weekday，0 mismatch；另 1 条完整日期没有 weekday。另有 6 个 `date_range` 记录，`start_month/end_month` 也是人类可读月份字符串。 | 独立支持 Jan…Dec 的日历语义；星期名称按 Gregorian 日期校验完全吻合。 | 与世界文件合计 264 个完整日期、179 个完整日期+weekday 配对，0 mismatch。 |
| 本地静态 `input/editor.exe` 月份/星期 pointer-ID 表（按 `EXE_ENUMS.md` 的 16-byte `{pointer, enum_id}` 方法解码） | 月份行：`1=jan, 2=feb, …, 12=dec`；星期行：`1=sun, 2=mon, …, 7=sat`。月份表 file offset `0x18669c0`，weekday 表 `0x18670f0`；每行 16 bytes，字符串指针与 ID 逐项核对。 | 直接给出 editor.exe numeric ID ↔ 月份/星期名映射，分别独立裁决月份基准与星期基准。 | 只读静态二进制，没有启动 editor/game。**布局标注说明：**当前 `input/editor.exe` PE section header 将这些 file offset 标为 `.debug`；既有 `EXE_ENUMS.md` 将相邻 `subs` 表区域称为 `.rdata`。本报告按当前文件头记物理 section 名，表内容与 pointer/ID 均直接复核。 |
| 官方赛事日历（UEFA 2024/25） | UEFA 联赛阶段于 **2024-09-17 至 09-19** 开始，决赛 **2025-05-31**；联赛阶段抽签为 **2024-08-29**。来源：[UEFA 2024/25 dates](https://www.uefa.com/uefachampionsleague/news/0290-1bae124dbd1a-4a9fc08cd25c-1000/)。欧冠 preset 中可见 `mont=9` 的 9 月日期、`mont=6` 的 2001-06-02 模板决赛，以及 `dtrn.stmn/enmn=6/6`。 | `mont=9` 按 1 基为 September；模板 June 决赛处于赛事常见 5/6 月窗口。0 基会错误变成 October/July。 | 官方日期只作“月份量级”交叉验证；本 preset 的 `year=2000/2001` 是模板年份。当前 2024/25 联赛阶段抽签在 August，不与 preset 中的旧式资格轮 June `drdt` 记录混为一谈。 |

### season-window 独立核对

在 fully-consumed field-stream preset 语料中，`dtrn` 有 **1,003** 组 `stmn/enmn`；两字段各自均覆盖 1..12，**0 次出现 0**。`stmn=1` 有 217 例，`enmn=12` 有 216 例；例如阿根廷年历型 preset 可见 `{stmn=1,enmn=12}`，与 Jan–Dec 相符。三个命名样例也一致采用同一个 month ID 约定：UCL `6/6`→Jun/Jun，EPL `7/5`→Jul/May，FA Cup `9/6`→Sep/Jun。season-window 的区间角色不同于日历 `mont`，但没有证据支持把它另减 1。

## 转换层修正

- `scripts/editor_preset_to_spec.py`：`month_name()` 现在将 1..12 映射到 Jan..Dec；`convert_dateish()` 的 `mont` 和 `convert_date_range()` 的 `stmn/enmn` 共用此 1 基映射。`dyow` 保持 1=Sun…7=Sat；年份仍按 base year 2000 相对值直传。
- 同步了 `reports/editor_gen/preset_specs/SPEC_FORMAT.md`、`reports/editor_presets/PRESET_FIELDS_V2.md`，并更正了 `reports/editor_gen/PRESET_CONVERSION.md` 的 §0、§2.1、§3.2 及其冲突表述。
- 不改 `preset_field_map.json` 或其上游脚本；未改 `editor_validate.py` / `editor_gen.py`。

## 回归：转换器 → editor_gen → editor_validate

以旧映射（`MONTH_NAMES[value]`，对所有月字段做 0 基下标）临时重建修正前 XML，再与修正后的正式输出做规范化树比较；除 `month/start_month/end_month` 值外，XML 树完全相同。旧版基线在临时 workspace 目录生成并自动清理。

| 预设 | 修正前 | 修正后 | 日期/月字段差异 | XML 非月份字段 | editor_validate |
|---|---:|---:|---:|---|---:|
| 欧冠 `comp_eur_champions_cup_2024_1442` | 0 ERROR / 34 WARNING | 0 ERROR / 34 WARNING | 5（2 season-window + 3 draw dates） | 完全相同 | PASS |
| 英超 `comp_eng_prem_1435` | 0 ERROR / 19 WARNING | 0 ERROR / 19 WARNING | 9（2 season-window + 7 calendar dates） | 完全相同 | PASS |
| 足总杯 `comp_eng_fa_cup_1436` | 0 ERROR / 16 WARNING | 0 ERROR / 16 WARNING | 3（2 season-window + 1 draw date） | 完全相同 | PASS |

具体日期差异（修正前 → 修正后）：

| 预设 / 字段 | 修正前 | 修正后 | weekday |
|---|---|---|---|
| 欧冠 `dtrn.start_month/end_month` | jul / jul | jun / jun | — |
| 欧冠 `stage[0]/round[0]/draw_date` | 2000-07-13 | **2000-06-13** | Tue |
| 欧冠 `stage[0]/round[2]/draw_date` | 2000-07-20 | **2000-06-20** | Tue |
| 欧冠 `stage[1]/round[0]/draw_date` | 2000-07-20 | **2000-06-20** | Tue |
| 英超 `dtrn.start_month/end_month` | aug / jun | jul / may | — |
| 英超 break-period `start_date` | 2001-02-15 | **2001-01-15** | Mon |
| 英超 break-period `end_date` | 2001-02-29（无效日期） | **2001-01-29** | Mon |
| 英超 break-period `start_date` | 2000-11-09 | **2000-10-09** | Mon |
| 英超 break-period `end_date` | 2000-11-20 | **2000-10-20** | Fri |
| 英超 break-period `start_date` | 2001-04-19 | **2001-03-19** | Mon |
| 英超 break-period `end_date` | 2001-04-30 | **2001-03-30** | Fri |
| 英超 TV decision `start_date` | 2000-08-07 | **2000-07-07** | Fri |
| 足总杯 `dtrn.start_month/end_month` | oct / jul | sep / jun | — |
| 足总杯 `stage[0]/round[0]/draw_date` | 2000-10-11 | **2000-09-11** | Mon |

修正后的 11 个 calendar date 均与 preset weekday 一致；三份正式输出和 validation JSON 已更新到 `reports/editor_gen/preset_specs/{output,validation}/`。这证明 XML 生成与静态 schema validation 通过，不等同于已在官方编辑器中导入或游戏内运行验收。
