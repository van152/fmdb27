# T26-02 完成摘要

**状态：全部 5 个交付物已落盘；实机只读验证 9/9 项通过（`all_pass=true`）。**

## 已确认的关键发现

1. **全局单件（实机只读扫描）**：`SCOUT_MANAGER` 全局 **`0x586CDD8`**（vtable `0x4F8A4F8`，实机对象 `0xAFD2F29650`）；`SHORTLIST_MANAGER` 全局 **`0x586B6F0`**（vtable `0x4E1E150`）。均唯一命中。
2. **知识度池**：`KNOWLEDGE_ARRAY` 全局 `0x586C200`（槽 24 B，初始容量 256），由 `0x290070/0x290130` 调用 `pool_init(0x102A3A0→0xA358E10)` 创建；实机 `+0x38=24` 与静态 `r9d=0x18` 交叉验证。`SCOUTED_PERSON` 池 `0x5887D58`（used=177）。
3. **字段真值**：球员 home/current/world rep = `0x25E/0x260/0x262`（u16），CA/PA = `0x264/0x266`（i16），team = `0x130`；球队声望 = `team+0xA8`（u16）；俱乐部经 `club+0x18 → team` 获取；职员 rep `0xD4/D6/D8`、CA/PA `0xDA/0xDC`、JPA/JPP `0x2C/0x2D`（raw 0–100 → 界面 1–20）。
4. **属性隐藏**：开局规则 `ATTRIBUTE_MASKING` @ `0x4DFB003`，在 `0xC2CD90` 的 `0xC30788` 经 10 项跳转表 `0x4DFCF54` 分派；动作追踪 `last_enable_attribute_masking` @ `0xE98050`。
5. **声望/CA 派生函数**：`0x16721F0` 实证 CA/PA/current_rep 联合计算（常量 500 / 1.05 / 1.1 / 0.5，均实机内存校验一致）；`0x166B6C0` 的浮点表 `0x4E8B5FC`/`0x4E8B628` 已读出。声望新闻类构造点 `0x17DA6F9`（年度俱乐部声望变化）、`0x2DC3AD0`（球员好状态声望）。
6. **实机统计**（1,500 球员 / 600 俱乐部 / 500 职员）：球员声望全部 [0,10000]；home_rep↔CA r=0.9729，CA↔PA r=0.8742，home↔world r=0.9039；俱乐部声望 mean 2,123 / max 8,147。

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告（RTTI/vtable、单件/池、函数 RVA 与反汇编摘要、常量表、实机统计、未解边界） |
| `scouting_rep_catalog.json` | 15 类 / 17 函数 / 字段偏移 / 常量表 / 单件 / 池 / 验证统计的结构化目录 |
| `verify_scouting_rep_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | all_pass=true，9 项检查，32,881/19,064/20,719 阵列全扫描统计 |
| `DONE.md` | 本文件 |

辅助脚本在 `scripts/t26_*.py`，工作文件在 `out/work/`。

## 未解边界（详见 REPORT.md 第 8 节）

星级显示的确切函数 RVA、JPA/JPP 估计误差注入、知识度增长/衰减速率与阈值、属性隐藏逐属性显示逻辑、声望逐日/逐月更新公式——均未臆测，已列出已定位的锚点与证据。
