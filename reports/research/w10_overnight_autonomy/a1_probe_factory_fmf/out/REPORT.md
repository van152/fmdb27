# FM27 受控变量探针工厂：操作指南与验收报告

## 结论和可交付状态

**当前状态：HELD / 部分脚手架完成，不可将本目录当作可直接导入 Editor Data 的探针包。**

统一 CLI 已运行可执行自检，并验证现有 TAC 参考样本的无损往返。但标准 Editor Data XML 更新格式与 FM27 用户 `.fmf` 编解码/导入 roundtrip 尚未闭合，不能通过或声称通过 XML 合法性与 FMF 验收。故没有生成 3 套合法 Editor Data XML 或 `.fmf` 探针包；明天不要把该目录复制进 Editor Data 后当成可直接实测的数据。

`--build-all` 会建立预检记录、分析模板和官方 TAC 对照副本；遇到未闭合的 XML/FMF 格式时明确标记 held，不造合法性假象。`--selftest` 的 PASS 只代表当前自检/已知数据闭合通过，不代表 Editor 导入验收。

## 一键命令

在仓库根目录运行：

```powershell
py -V:3.12 -B scripts\fm27_probe_factory.py --selftest
py -V:3.12 -B scripts\fm27_probe_factory.py --build-all
```

输出限定于 `scratch/w10_overnight_autonomy/a1_probe_factory_fmf/out/`。首条验证四个组件脚本和 TAC 样本；第二条刷新报告/计划/参考 TAC。若命令返回 1，含义是目标生成被明确阻断，不是生成了可导入包；参数或致命错误返回 2。

## 三套探针的当前状态

| 探针 | 计划 | 当前可交付 | 阻断 |
|---|---|---|---|
| A：CA/RCA | 基准球员、54 项单属性梯度、14 位置梯度、左右脚 1..20 | 预检报告 | 无已证实的 Editor Data 更新 XML / FM27 用户 FMF 闭环；请求的 `w4_06_xml_validator.py` 不存在；`w4_08_add_people.py` 不是这些更新字段的格式证据 |
| B：训练/成长 | 80 名同基线克隆、8 项隐藏人格梯度、16..34 岁、基准组 | 预检报告；另有快照 JSON 差分器和合成自测 | 隐藏人格 property、年龄/DOB 更新记录与合法 FMF 尚未确证 |
| C：比赛 Meta | 基准组 + Pace/Acceleration/Jumping/Finishing/Passing 单属性高值组；相同 IP/OOP 战术；赛后对比 | 6 份相同官方 TAC、roundtrip 通过；JSON 分析框架和 CSV 模板 | 测试球队 Editor Data XML/FMF 未生成；属性上限 20 需按实际游戏尺度核验；没有实际比赛数据 |

## 验收结果（本次运行）

- 组件自测：
- `probe_ca_rca.py --generate`: 1
- `probe_training_growth.py --generate`: 1
- `analyze_training_diff.py --selftest`: 0
- `probe_match_meta.py --generate`: 0
- TAC 样本：6 份；wire 与 semantic codec roundtrip diff=0；所有副本同 SHA-256：`True`。
- XML 合法性 / Editor Data validator：**未验收**（请求的 `scripts/w4_06_xml_validator.py` 不存在）。
- FMF 编解码与 FM27 Editor 导入 roundtrip：**未验收**。现有 `w4_03_user_fmf_xml.py` 明确标记标准 XML/user FMF held；`w4_04_user_fmf_codec.py` 的 `.fmf` 构建要求观察到的 AFE 模板且不声称 FM27 兼容；`w4_01_fmf_codec.resource_fmf()` 明确是资源 FMF，不是 Editor Data 存档格式。
- L4：未启动/挂载游戏或编辑器；不包含引擎接受结论。

## 目录说明

- `probe_ca_rca_preflight.json`、`REPORT.md`、`DONE.md`：A 探针预检（本综合报告覆盖根目录 `REPORT.md`）。
- `probe_training_growth_preflight.json`、`probe_training_growth_REPORT.md`：B 探针预检。
- `match_meta/`：C 的 TAC 同一性参考、赛后分析 JSON 框架、CSV 观察模板和局部报告。
- `factory_status.json`：最近一次统一自检/构建状态。
- 当前没有任何可导入的探针 XML/FMF；目录里的 `.tac` 是五个条件共用的只读官方战术复制件，不是球员属性数据或修改后战术。

## 取得真正可导入探针前的操作步骤

1. 找到并确认 `w4_06_xml_validator.py` 的真实文件路径、参数和验证范围；不得把 headless rule tester 当作 XML 语法验证器。
2. 用已有且确实由 FM27 Pre-Game Editor 保存的 Editor Data XML/FMF 作为格式样本，静态解析并确认 player 更新记录字段、property ID、XML node 类型、身份/版本/随机 ID 和文件打包规范。保持源样本只读。
3. 在正式生成前，针对单个低风险测试字段完成 XML schema 校验、标准 XML→FMF→解包/XML 的独立 roundtrip；随后按授权另行安排 Editor 导入验证。任何未知节点/字段都应 held，不跳过。
4. 将字段与值域、年龄/DOB 规则、测试球员分配计划记录为可复核清单；A/B/C 各保留匹配对照，只改变指定的一个变量（C 的五个属性应分别作为五个 arm，而不是一次同时拉满）。
5. 对最终测试队检查数据库回读值确实等于设定值，再复制到用户 Editor Data 目录做实际比赛。每个 arm 固定阵型、IP/OOP 战术、对手、主客场、球员状态和比赛版本；交换主客场并重复多场。
6. 保存原始赛后观测到 `match_meta/post_match_observations_template.csv` 对应 schema；按相同 fixture 做配对差值，计数项按 90 分钟标准化，百分比以总数/分母重算，并报告样本数、离散度和所有缺失/偏差。

## 安全边界与证据

所有本轮写入均在任务 `out/` 下；官方 `simatch.fmf` 只读。没有启动 `editor.exe` / `fm.exe`，没有改写安装目录。TAC codec roundtrip 是字节级验证，不等于战术改动语义验证；XML/FMF/L4 均未通过。综合状态：**held_partial_scaffold**。
