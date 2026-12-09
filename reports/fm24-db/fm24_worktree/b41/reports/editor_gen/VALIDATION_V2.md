# Editor-data Validator v2：Database Test 静态镜像结果

## 本次实现

启用方式：

```powershell
python -I scripts/editor_validate.py --tests db
```

v1 默认接口不变；没有 `--tests db` 时不运行这些附加检查。v2 JSON 独立写入 `reports/editor_gen/validation_v2/`，保留 v1 summary/issues，并在 `database_test_mirror` 增加测试目录、静态检查、引用审计和未模拟项。

从 database-test 目录的 10 个 XML 来源整理出 11 个测试目录项（`test.xml` 拆为 harness controls 与 fixture scheduling）：**5 exe_only、6 runtime_only**。另实现 5 组 static-checkable 镜像定义；count/list 模板展开为 6 个可独立计数的配对检查。分类、字段来源、条件与失败级别证据见 `reports/editor_schema/DB_TESTS.md`。

## 8 个用户 XML 重跑

v1/v2 的 ERROR/WARNING 计数完全一致：附加 DB 检查没有给这批文件增加错误；v1 的 538 个 WARNING 仍保留，不被静态镜像掩盖。所有结果均为 `PASS_WITH_WARNINGS`。

| 文件 | XML 字段元素 | v1 ERROR/WARN | v2 ERROR/WARN | v2 静态镜像结果 |
|---|---:|---:|---:|---|
| `_debug_Csti_alias.xml` | 15 | 0 / 1 | 0 / 1 | 0 applicable，10 N/A（没有 files 列表） |
| `_debug_Ssds_exchange_test.xml` | 20 | 0 / 1 | 0 / 1 | 0 applicable，10 N/A |
| `_debug_Ssds_nested_full.xml` | 39 | 0 / 1 | 0 / 1 | 0 applicable，10 N/A |
| `config.xml` | 1 | 0 / 1 | 0 / 1 | 0 applicable，10 N/A |
| `世界0.26.1.xml` | 71,366 | 0 / 118 | 0 / 118 | 3 applicable，7 N/A；静态错误 0 |
| `世界0.3.2.xml` | 73,521 | 0 / 119 | 0 / 119 | 3 applicable，7 N/A；静态错误 0 |
| `世界0.3.2-球场修复.xml` | 73,521 | 0 / 118 | 0 / 118 | 3 applicable，7 N/A；静态错误 0 |
| `中国入欧洲.xml` | 9,597 | 0 / 179 | 0 / 179 | 3 applicable，7 N/A；静态错误 0 |
| **总计** | **228,080** | **0 / 538** | **0 / 538** | **12 applicable，68 N/A；静态错误 0** |

每份 v2 JSON 都包含完整的检查目录和理由；不会因为某个具体快照检查为 N/A 就假称已模拟测试。

## static_checkable 实测

- **顶层身份**：三个世界文件各 13 条 file records，显式 DBID 无重复；中国文件 7 条，3 条显式 DBID 身份通过。中国文件另有 4 条记录无显式 DBID（包括 international record 与 3 条 comp 记录），因此身份结果为 `PASS_WITH_REVIEW`：3 条 comp 的 fallback identity 相同（`comp|uid=1668246896|large=90`、branch 1437），但其 `start_year/file` 分别为 2026/`inter_uefa_nations_league`、2018/`inter_uefa_nations_league_2022`、2024/`inter_uefa_nations_league_2024`。这类 fallback 重复只作人工复核提示，不判 ERROR；现有 schema/文件不足以断定它们是错误副本还是不同年份版本。
- **Stage index 范围**：三个世界文件各检查 23 个 index，中国文件检查 29 个；全部在 schema 声明的 0..30 范围内。
- **条件阶段重号**：中国文件发现 3 个 stages 列表存在重复 index；观察到 index 6 的 Group C Playoff 两个条件分支（一个显示于 group stage、一个隐藏于 group stage）。按已知上下文不将重复/非连续 index 当作错误，也不声称验证了阶段衔接。
- **显式 count/list、nation club bounds**：本批输入没有可唯一识别的 database-test 快照行，6 个 count/list 配对及 `EDdu info/mntm/mxtm` 范围检查均为 N/A。
- **局部引用审计**：世界0.26.1 为 264 个候选引用元素（223 个能在 overlay 中找到目标，41 个未在 overlay 中找到）；世界0.3.2 与球场修复版各 264（221/43）；中国文件 1,400（160/1,240）。合计 2,192 个候选元素、825 个 overlay 命中、1,367 个 overlay 外/不可确认值。该统计可能同时计到引用容器和其中 ID 子节点，不是唯一业务关系数。未命中可能是基础数据库对象；不作为 broken-reference 结论，也不产生 warning/error。

## exe_only / runtime_only：未执行项

- **exe_only**：标准测试选择 `ETts` 引用的 `EdST` 值表未从当前资源/master 中获得；competition/stage rule 比较器、broken-rule 列表生成、imported-team picking 规则的具体谓词与失败级别不在 XML。
- **runtime_only**：完整 fixture scheduling、comp season simulation、stage handoff、升降级平衡、club/nation/continent/stadium 结果需要 editor.exe/运行时数据。`CRSt` 的 Correct/Wrong 是结果状态，`EDer` 是错误文本列表，`ETtc` 是 assert 数；没有每测试 severity 映射。没有用猜测代替运行结果。
- 本轮没有执行 IDA 函数定位；对不可从 schema 判断的条件明确保留为 exe_only/runtime_only。没有启动游戏/editor，没有读取/改写用户源 XML，也未改 `master.json`。

## 结果位置与边界

- v1：`reports/editor_gen/validation/*.json`
- v2：`reports/editor_gen/validation_v2/*.json`
- 测试目录/字段证据：`reports/editor_schema/DB_TESTS.md`
- `PASS_WITH_WARNINGS` 只表示 XML 静态检查无 ERROR；它不代表官方编辑器导入通过。官方导入仍未验证，资源外 UI/运行时约束不在本轮承诺范围内。
