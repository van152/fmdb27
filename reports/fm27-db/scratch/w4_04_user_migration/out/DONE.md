# W4-04 — 部分验收；迁移仍阻断

仅静态分析。用 IDA 9.4 idalib 打开 `scratch/w4_04_user_migration/fm27_editor_work.i64`，没有打开源 IDB、启动或附加编辑器/游戏、写入外部目录或提交 Git。**L4 = 0**。

## 运行与退出码

`py -V:3.12 -B scripts/w4_04_user_fmf_codec.py --selftest` → **0**：

```text
世界0.3.8.fmf: 12365 changes, 992248 plaintext bytes, diff=0 (diagnostic XML + re-encoding); paired standard XML rows=12493, matched row identities=12365
中国入欧洲.fmf: 217 changes, 104951 plaintext bytes, diff=0 (diagnostic XML + re-encoding); paired standard XML rows=217, matched row identities=217
unsaved_current_rules.tmp: 0 changes, 1883 plaintext bytes, diff=0 (diagnostic XML + re-encoding); paired standard XML rows=None, matched row identities=None
Supported scope PASS; standard Editor XML conversion and FM27 user archive acceptance held; L4=0
```

`py -V:3.12 -B scripts/w4_04_fm24_to_fm27_migrator.py --selftest` → **0**：

```text
Supported scope PASS: 12493 rows, 137 4CCs, 14 rules, four review-only clear removals, eight competition/person overlaps
Full migration/zero dangling references/standard XML-to-FMF assertions are HELD; L4=0
```

`py -V:3.12 -B scripts/w4_04_fm24_to_fm27_migrator.py "<home>/Documents/Sports Interactive/Football Manager 2024/editor data/世界0.3.8.xml" --review-candidate` → **1**（有审计结果，无可导入产物）：

```text
migration held; no import-ready artifact emitted
audit: 12493 rows, 137 4CCs, 14 rules; 232 unmatched targets, 24 cross-table numeric collisions
review-only candidate: 12489 rows, strict XML roundtrip PASS
```

另测：`inspect-fmf`、`to-xml --diagnostic`、`to-fmf --diagnostic --template ...` 在真实 `中国入欧洲.fmf` 上退出 0。W4-04 新解析器复测官方独立 CBD：`22 official standalone CBD files / 16126 changes, plaintext diff=0`。诊断 XML 不是标准编辑器 XML。源码输入 `世界0.3.8.xml` 在自测重读比较通过。

## 交付与验收范围

- `scripts/w4_04_user_fmf_codec.py`：两个 AFE 样本读取完整成员、重加密重建（档案逐字节相同）；重新压缩再解包，以及 FM27 PMT 明文闭合。两个标准 XML 对照验证五个变更标识字段，不等同于全值树互转。`世界0.3.8.xml` 有 128 个 XML 独有行标识，未将它当成二进制的无差精确导出。
- `scripts/w4_04_fm24_to_fm27_migrator.py`：对 `世界0.3.8.xml` 运行审计；所有 137 种属性码均命中 FM27 schema 或属于操作码，但不是全部运行时表分派证明。`世界0.3.8_fm27_review_only.xml` 仅重标候选顶层版本并移除两家缺失俱乐部的四条空清除；保持 `files`、`rule_group`、日期和历史变更版本不变。**不要导入该候选文件。**
- `世界0.3.8_migration_report.json`：逐编辑含原始 XML、UID/DBID、碰撞、规则块与日期汇总；中文报告在同目录。
- `fm27_database_table_types.json`：22 个静态命名注册，范围 0..65 中未证值明确标记；55 仅有 ADDR 源包装用途的实样证据。未证明完整跨代枚举。
- 没有生成 `世界0.3.8_fm27.xml` 或 `世界0.3.8_fm27.fmf`；未证明零悬空引用、零全局冲突或赛历等价。两个退出 0 的自测仅覆盖各自明确声明的范围。

IDA 地址、差异计数、未完成项见 `REPORT.md`；逐样本哈希和类型见 `codec_selftest.json`。
