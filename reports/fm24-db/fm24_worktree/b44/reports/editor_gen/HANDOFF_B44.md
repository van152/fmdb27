# HANDOFF_B44 — preflight XML 直入口

分支 `work/b44-preflight-xml`（worktree `<work-root>\fm24_worktree\b44`），基线 HEAD 之前为 main `a5047bd`。
任务书：`<work-root>\fm24\prompts\b44_preflight_xml.txt`。详细报告：`reports/editor_gen/PREFLIGHT_XML.md`。

## 一句话交付

`scripts/editor_preflight.py` 现在能直接吃编辑器 XML（按后缀自动 / `--xml` 强制 / 支持混合输入），
9 条规则代码零分叉；对用户自己的 4 份真实档案，**XML 路线与游戏为该 XML 编译出的 DBC 解码结果
逐条 verdict 全等（4/4）**，回归 **13/13 PASS**。

## 验收线兑现表

| 验收线 | 结果 |
|---|---|
| XML 入口可用（自动/`--xml`/混合） | ✅ |
| XML vs DBC verdict 逐条等值（机读） | ✅ 4/4，`reports/editor_gen/preflight_xml/route_equivalence.json` |
| 内联 vs 显式 CLI 链等值（route (a) 原话） | ✅ **3/4 可比且全等**；世界0.3.6 被 CLI 拒绝编码（原因确定，见报告 §3.4） |
| 9 条规则在真实档案上"真的会判" | ✅ DANGLING-REFERENCE 修复后可判 1624/1500/1312/128 个引用且能报出（报告 §4.6） |
| 9 条规则全覆盖（每条 ≥1 正例 1 反例） | ✅ 10 fixture + 9/9 真数据注入矩阵 |
| `--self-test` 含 XML 用例且全过 | ✅ 20/20（7 DBC + 10 XML + 3 防线负向对照；干净基线强制断言 9 条规则正例均被执行） |
| `run_regression.py` 13/13 PASS | ✅ 158.4s |
| ≥3 份真实用户 XML 实跑 | ✅ 4 份 |
| 与 editor_validate 口径交叉对照并解释 | ✅ `validator_cross_check.json` |
| 本文件 | ✅ |

## 怎么验证（每条都可重跑，`python -I`，退出码 0/1/2）

```powershell
cd <work-root>\fm24_worktree\b44
python -I scripts/run_regression.py            # 13/13 PASS（含 preflight_xml 项，约 160s）
python -I scripts/editor_preflight.py --self-test          # 20/20 PASS
python -I scripts/check_preflight_doc_numbers.py           # 报告 112 个数字对机读 JSON
python -I scripts/make_preflight_xml_fixtures.py --check   # fixture 与生成器同步
python -I scripts/preflight_xml_equivalence.py             # 4/4 等值（需 tmp_b44/ 与 junction）
python -I scripts/preflight_xml_rule_matrix.py             # 9/9 真数据注入
python -I scripts/preflight_xml_cli_chain.py               # 内联 vs 显式 CLI 链（3/4 可比，1 被拒）
python -I scripts/preflight_xml_reference_index.py         # DANGLING-REFERENCE 在真实档案上真的会判/会响
```

`preflight_xml` 回归项**只依赖提交进 git 的 fixture**，不碰用户 Documents、不碰 tmp_*，因此任何机器都能 PASS。
另外两条证明脚本需要 `tmp_b44/fixtures/*.xml`（用户 XML 副本，git 忽略）与参考解码 JSON；
缺输入时它们报缺失清单并返回 1，不会假装通过。

## 改动文件所有权（b44 独占）

| 文件 | 改了什么 |
|---|---|
| `scripts/editor_preflight.py` | 路由（`is_xml_path`/`load_input`/`project_xml`/`project_xml_root`）、`make_field_map`（叠别名）、`--xml`/`--cross-check`/`--quiet`/`--aliases`/`--codec-tables`、`verdict_signature`、`rule_candidates_evaluated`、`_run_xml_self_test`、CLI 错误走退出码 2、报告带 `input_route` |
| `scripts/run_regression.py` | 新增 `check_preflight_xml` + 注册 `preflight_xml` 项（12 → 13） |
| `.gitignore` | `reports/qa/fixtures/*` + `!reports/qa/fixtures/preflight_xml/`；`tmp_b44/` 中间产物排除 |

新增（不动任何既有脚本）：

| 文件 | 用途 |
|---|---|
| `scripts/preflight_xml_equivalence.py` | XML vs 游戏自身 DBC 的逐条等值证明 |
| `scripts/preflight_xml_rule_matrix.py` | 把每规则违规行注入真实档案，验证规则真会响 |
| `scripts/make_preflight_xml_fixtures.py` | fixture 生成器（`--check` 防漂移） |
| `reports/editor_gen/xml_field_aliases.json` | 2 条字面 id 别名的证据 |
| `reports/qa/fixtures/preflight_xml/*` | 10 份 XML fixture + `EXPECTED_MATRIX.json` |
| `reports/editor_gen/preflight_xml/*.json` | 4 份机读证据（等值/矩阵×2/交叉对照/实跑） |
| `reports/editor_gen/PREFLIGHT_XML.md` | 完整报告 |

**未改** `scripts/xml2dbc.py`（任务书硬要求），只内联调用其 `FieldMap`/`xml_to_decoded`。

## 关键事实（后续接手必须知道）

1. **路线 (a)**：XML 投影成 dbc_decoded 形状后复用**同一个** `inspect_decoded`。所以等值证明是
   "同一引擎跑两份不同来源的数据"，不是"两个实现互相比对"。
2. 需要 **2 条字面别名**才能投影 世界0.3.6：`pitch_condition→dnoc`（384 次）、`Tldi→idlT`（1 次）。
   证据来自用户自己 `世界0.3.6.fmf` 的解码对齐（384/384 位置+值吻合），不是猜。写在
   `reports/editor_gen/xml_field_aliases.json`，含被拒候选与理由。
3. 世界0.26.1 的 DBC 比 XML **多 5 行**（编辑器保存时补写的时间/内部状态字段），
   等值证明基于 10053 行公共部分，差额在 JSON 里以 `record_count_delta: 5` 明示。
4. 投影保真度：4 份档案 path 差 **0**；残值差仅 compact 有符号/无符号表示差（-1 vs 255 一类），
   这些字段不参与任何规则判定 —— 已用逐条比较确认，不是推断。
5. **两套校验器不许混称**：`editor_validate.py`（schema 结构，世界0.3.6 = 0 error/124 warning）
   与 `editor_preflight.py`（db_changes 行为预检，同档案 1 条 WARNING）不是同一层。
   详见报告 §7 与 `validator_cross_check.json`。
6. **证据等级 L1，L4 = 0**。本轮没有向游戏/编辑器加载任何产物。verdict 相等 ≠ 编辑器会接受这份 XML。
7. 真实档案上两个 `0` 有确定原因（中国入欧洲 无 ADDR/COPY/DELE；世界0.3.x 的 `club.Cafl` 只有
   `lsop=3` 删除载荷，无可排序起止值）。规则本身由注入矩阵证明会响。
8. **等值判据是 3 条不是 1 条**：verdict + 每规则候选数 + skip 统计。两份空违规列表相等
   与“投影把整份档案丢了”无法区分（实测砍到 1 行旧判据仍判等值）。`route_equivalence.json`
   里 4 条配对只有 2 条是“规则真响过”的非空证据，另 2 条是 0==0，已分开标注。
9. **`--cross-check` 只证 encode/decode 往返，不证投影忠实**（上一版报告写错过，已改）：
   它比的是“投影”与“投影的重编码”，截断在两侧一起截断，所以砍掉行的投影照样通过。
   投影忠实性靠 §3.1（对游戏自己写的 DBC）与 §3.4（叶子级 path 全等）。
10. **正例必须被执行，不只是“0 违规”**（曾经错过一次）：初版干净基线的“正例”有两处是空的——
   日期用了不透明 `<date>` 被 skip；外键正例实际只存在于 `olvl` 快照里、候选数为 0。
   现已修正，并加了三重断言（0 违规 + `checks_skipped_or_gated` 为空 + 9 条规则候选数全 >0，
   否则列出 `unevaluated_rules` 判 FAIL）。反向验证过：故意退化 fixture 会 FAIL 并点名缺哪条规则。
   陷阱记在报告 §4.4 —— 「0 违规」可以被「根本没判」伪造。
11. **失败要说人话**：非 UTF-8（GBK 另存）、`.xml` 里其实是 JSON、`--xml` 指向非 XML 文件
   这三类误用，现在会把原因和改法印在错误里（退出码 2）；其余失败不硬凑提示。
   三条都由回归项断言，删掉提示会 FAIL。合法空变更（`<list id="db_changes"/>`）是
   **0 变更 0 违规 退出码 0**，不是错误。详见报告 §5.1。
12. **DANGLING-REFERENCE 曾经从未在真实档案上生效（已修）**：`_change()` 只从 `nwv.valu`
   取新值，而记录级外键编辑把值放在 `DBID` 旁边的目标字段码下（`{id,DBID,Nnat}` 等）。
   结果 1679 个候选的 value 全是 null，"什么都没报"其实是"什么都没判"。修好后
   0.3.6 可解析引用 0→1624，删 1 个索引 ID 能报出 30 条 ERROR。
   **等值证明发现不了这类缺陷**（两条路线同时失效，等值依然成立），
   现在由 `preflight_xml_reference_index.py` 守住：必须判完 + 必须能失败。
13. **内联路线与 CLI 链有一处真实能力差异**（不是 bug，别当 bug 修）：`pitch_condition`
   与 `Tldi` 的别名 code（`dnoc`/`idlT`）不在 `codec_tables.json` 里，内联允许用，
   `xml2dbc.py` 的回读校验会拒绝。所以 世界0.3.6 走 CLI 会失败而内联成功。
   要统一需改 codec 词汇表 + 回读映射（属 `xml2dbc.py` 范畴，本任务按纪律未改）。
14. **报告里的数字由脚本核对，不靠人眼**：`scripts/check_preflight_doc_numbers.py` 把
   `PREFLIGHT_XML.md` 的 112 个数字逐格对机读 JSON，已接入回归。手工表格会漂移，
   而"报告看起来对"不能由报告自身证明。这个检查器初版也犯过同一错误（用数据行字样定位
   表格，抓到了错的表，36 个数字假通过），定位改为按表头匹配才修好 —— 见报告 §4.6。
15. **“验收线有效”本身要负向对照**：把判据字段写死成 True 再跑回归仍会 PASS，
   所以那种退化测试什么也证明不了。现在自检固定带 3 条 negative control，喂的是
   “防线本应拒绝”的输入；回归项要求它们存在且全绿。这条经验对后续任何新证据同样适用。

## 已知遗留 / 下一步建议

- `--known-ids` 未提供完整目标表索引时 DANGLING-REFERENCE 恒为 gated。要真正启用该规则，
  需要一张 `{entity: [db_unique_id...]}` 全量索引（当前工作区还没有这种产物），
  输入路径已留好（`--known-ids`，与测试 fixture 的 `competition: [123, 456]` 一致）。
- 世界0.26.1 的 5 行尾差若要彻底消除，需要确认那 5 个字段的编辑器写入时机；
  当前不影响任何预检结论。
- 若后续要上 L4：需要真机加载产物（编辑器打开 → 保存 → 比对），本轮纪律禁止启动游戏/编辑器，
  所以全部结论止于 L1。
