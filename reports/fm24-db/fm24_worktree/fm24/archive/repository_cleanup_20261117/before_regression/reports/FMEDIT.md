# FMEDIT - FM24 编辑器统一 CLI（总装 ⑩）

北极星：**代码完全替代 FM Editor**。`scripts/fmedit.py` 把既有部件接成一个入口，
全部以**库导入**方式接线（无 subprocess 互调），`python -I scripts/fmedit.py ...` 可重跑。

## 总装验收（replicate，北极星判据）

对用户 Documents `editor data` 里的两份原 XML（只读）执行全链：

```
XML → parse → records(files + 根属性 + db_changes 提取)
    → encode dbc(chcd records → cbd. 容器)
    → pack fmf(dbc + 原 jpg/aom 成员 → afe. 档案)
    → 自己 decrypt(afe./AES-CTR) + decode(cbd./zstd → chcd records)
    → 重建 XML → editor_diff 语义比对
```

| 输入 | file records | 根属性 | db_changes 行 | 语义 diff（字段级） | 状态 | 退出码 |
|---|---:|---:|---:|---|---|---|
| 世界0.3.2.xml | 13 | 23 | 10,309 | **0 added / 0 removed / 0 changed records / 0 fields** | PASS | 0 |
| 中国入欧洲.xml | 7 | 13 | 217 | **0 added / 0 removed / 0 changed records / 0 fields** | PASS | 0 |

产物（`reports/editor_gen/replicate/`）：

- `世界0.3.2-replicated.fmf`（113,338 B）/ `世界0.3.2-replicated.dbc`（98,387 B，payload 862,190 B）
- `世界0.3.2-replicated.xml`（自解码重建）、`世界0.3.2-replicate-report.json`、`世界0.3.2-replicate-diff.{json,md}`
- `中国入欧洲-replicated.fmf`（25,758 B）/ `中国入欧洲-replicated.dbc`（10,799 B，payload 146,248 B）及同名配套产物
- `codec_tables.json`（字段码词表，见下）
- 中间产物：`<stem>-members/`（装配的成员树）

链路自检全部通过：payload 自解码一致、fmf 成员逐字节回读一致（jpg/aom 原件
byte-identical，目录时间字段取自 `reports/editor_fmf/index.json` 原档）、字段级 diff 为 0。

## 命令清单

| 命令 | 功能 | 接线方式 |
|---|---|---|
| `parse <xml...> [--out-dir]` | 全字段 tree/fields JSON dump | 转发 `modding_editor_xml.parse_file`（输出到 `reports/editor_gen/parse/`，不动 `reports/editor_data/index.json`） |
| `query [--inspect/--list-tables/--scan T/--lookup ID ...]` | 数据库 .dat 只读探针 | 转发 `modding_read_dbdat`（`list_tables/scan/lookup/inspect_dat_files`；默认游戏目录只读） |
| `presets [--search KW]` | 预设库索引浏览（名称/branch/模式/大小/字段码数/schema 覆盖率，1,219 成员） | 本命令实现（读 `presets_semantics_index.json`） |
| `presets --to-spec <名> --season-year YYYY [--branch --version --id-mode]` | 预设 → editor_gen 骨架 spec + id_provider | 转发 `editor_preset_to_spec.Converter`（年/分支参数化已验证：2027 落入 spec） |
| `gen --spec X [--base Y] --out Z [--id-provider M]` | spec 驱动生成/补丁 XML + 内联校验 | 转发 `editor_gen`（`_apply_patch/_build_skeleton/_write_xml/load_id_provider`）+ `editor_validate.validate_file`（校验改为进程内，不再 subprocess） |
| `validate <xml...> [--tests db] [--output]` | schema 校验（0 ERROR 标准） | 转发 `editor_validate.validate_file/write_report` |
| `diff A B [--json-out --markdown-out]` | 语义 diff（identity 策略同 editor_diff） | 转发 `editor_diff.diff_files/render_markdown` |
| `encode [records.json...] [--output-dir --reuse-source-frame]` | 解码记录 JSON → cbd. 容器（字节级） | 转发 `modding_encode_dbc`（`encode_payload/build_dbc` + 解码回读验证；输出仍限 `reports/editor_fmf/` 下） |
| `pack --input-dir --output [--root-name --source-archive-stem]` | 成员树（dbc+jpg+aom）→ afe. FMF | 转发 `modding_editor_fmf_write`（`collect_members/build_archive/verify_roundtrip`；输出放宽到整个工作区） |
| `replicate <xml> [--members-dir --out-dir]` | 全链验收（上文） | **接线实现**：XML↔chcd wire 编解码器（本文件内）+ 转发 decode/encode/pack 部件 |

退出码约定：`0` 成功；`1` 数据未通过（validate 有 ERROR、encode/replicate 有失败项、parse 单文件失败）；`2` 用法/IO/词汇冲突等致命错误。全部子命令 `--help` 可用。

## replicate 编解码器（本命令的实现要点）

1. **字段码词表**（`codec_tables.json`）：游戏把 XML 字段 id 缩写成 4 字节 field code
   存入 wire（如 author→`htua`、version→`srev`、rule_group_version→`svGR`），缩写规则
   不可从 id 推导，因此从已解码容器 + XML 树的成对遍历中提取（files 记录、db_changes 行
   位置配对；根属性用"反转码 ⊆ id 子序列"对齐后下钻）。当前 **403** 个 id 全部双射无冲突
   （词表随处理过的文件增长；`codec_tables.json` 实查 `id_to_code=403`、`code_to_id=403`，
   旧口径"401/400+"已废弃）；未收录 id 用确定性回退码（反转前缀+冲突编号），编码时
   登记回词表，保证同机回环无损。
2. **日期打包**（0x20 opaque4）：`u32 = 2*year<<16 | 年内序数<<8 | time_code`，
   年内序数为闰年感知的 1-based doy；`time_code = (HH*60+MM-345)/15`（HHMM>0 时），
   `time=0 ⇔ time_code=0`。该公式对两份验收容器的全部 2,187 个日期元素逐一验证通过
   （1970–2033，闰年样本 1972/1976 含 2 月后日期）。**"验证通过"口径（按 README 证据等级）**：
   L1 自家解码/编码双向复读 + L2 与同 stem 用户 XML 的日期元素语义等值（replicate diff=0）；
   不含 L4，日期字段未做游戏/编辑器加载验收。月份/星期基准的独立裁决见
   `DATE_BASE_VERDICT.md`（用户 XML + editor.exe 静态表 + 官方赛历三源）。
3. **规范根布局**：wire 根 = `[self(files 列表)] + [其余根属性按 XML 顺序] + [db_changes 表]`。
   与游戏原版布局（files 前有一段 echo 块）不同但信息等价——游戏把部分根字段在 files 前
   重复写一份（rglr'/lrtc' 单字段 echo + csed/htua/srev/ateb/frev），该布局规则无法从 XML
   单侧推导，如实记录为边界而不是硬凑；语义回环（含 editor_diff 的文档元数据伪记录）已验证无损。
4. **值规范化**：XML `integer→0x01`、`unsigned→0x02`、`large→0x0f`、`string→0x1a`、
   `float/real→0x19`（`%.6f` 回写；id 出现过 real 标签的（cash）解码为 real）、
   `boolean→0x03`、`null→0x00`、`date→0x20`。

## 已知边界（如实记录，未硬凑）

- **转发 vs 接线**：`parse/query/gen/validate/diff/encode/presets --to-spec/pack` 是对既有
  部件的库转发（其中 gen 的校验步骤从 ⑥ 的 subprocess 改为进程内、pack 的输出目录约束
  从 repacked/|generated/ 放宽到工作区）；`presets` 列表浏览与 `replicate` 的 XML↔wire
  编解码器是本文件接线实现。
- **wire 类型规范化**：XML 不携带 wire 类型信息，枚举字符串在游戏容器里是数字字节码
  （0x11/0x12/0x15 等），纯 XML 编码无法恢复其数值。因此 fmedit 的 payload 与游戏原容器
  **结构相等但非字节一致**（世界0.3.2：87,286 个 wire 节点中 60,663 类型一致、26,623 规范化；
  中国入欧洲：12,886 中 5,922 一致）。差异全部集中在枚举/窄整型规范化（示例：fmedit 0x1a
  vs game 0x11、0x01 vs 0x11、0x0f vs 0x15）。需要字节级复刻时使用
  `fmedit encode`（对已解码记录 JSON 已证明 payload_exact=True，中国入欧洲实测通过）。
- **头字与前缀索引**：chcd 头 `root_count_or_version_word` 与 files 前的 u32 前缀索引
  （世界0.3.2=24、中国入欧洲=14）语义未确立；fmedit 写 1（before 属性数）且不写前缀索引，
  解码器（`parse_payload`）不依赖二者。
- **回退码的游戏兼容性**：词表外 id 的回退码保证自洽回环，但与游戏词表未必一致；
  验收两文件经词表补全后 fallback=0（76,768 + 11,112 个字段码全部命中）。
- **时间字节经验式**：`(分钟-345)/15` 仅由 4 个非零开球时间样本（12:15/15:30/16:00/19:30）
  支撑；05:45 前的开球时间会落入未观测区间，遇到即报错不猜测。
- **成员模板依赖**：`replicate` 的 jpg/aom 成员取自 `reports/editor_fmf/decrypted/<stem>/`
  原件；目标文件没有解密模板时 exit 2 如实报错（例如 世界0.3.2-球场修复.xml），不借用
  其他文件的成员硬凑。
- **游戏加载未验证**：产物未加载 FM24/Pre-game Editor 验证（与 ⑥ 件口径一致，报告内
  `game_or_editor_load_tested: false`）；容器合法性由本地 reader/decryptor + 解析器闭环验证。
- **依赖**：`zstandard`（tools/python 内置）、`cryptography`（环境提供）；python 3.12，`python -I` 下已验证。

## 相关文件

- CLI：`scripts/fmedit.py`（1,287 行，唯一新增脚本；未改动 b11/b13 在用的任何脚本本体）
- 词表：`reports/editor_gen/replicate/codec_tables.json`
- 验收产物：`reports/editor_gen/replicate/`（两份 fmf/dbc/xml + 报告 + diff）
- 上游部件：`modding_editor_xml.py`、`modding_read_dbdat.py`、`editor_preset_to_spec.py`、
  `editor_gen.py`、`editor_validate.py`、`editor_diff.py`、`modding_encode_dbc.py`、
  `modding_decode_dbc.py`、`modding_editor_fmf_write.py`、`modding_editor_fmf_crypto.py`、
  `editor_data_common.py`
