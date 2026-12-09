# O2 — Held 列与 opaque 区块证据闭合报告

## 结论与本次实际执行边界

本次没有完成用户要求的新增 getter/setter 全路径逆向，也没有新增 L3 具名字段；此前的 `fm27_o2_held_closure.json` 是 W6 证据聚合，不应视为完成新的深度逆向。此报告更正该边界。没有把值域相似、枚举名相似或相邻内存偏移当作语义证据；held 字段继续保持 held，`L4=0`。

本轮实际执行了只读 PE 探针 `scripts/o2_native_reader_probe.py --selftest`：对目标 `editor.exe` 的完整映像扫描 `summary_db.dat`、`server_extra_db.dat`、`client_extra_db.dat`、`summary.dat`、`table_extra_3`、`table_extra_9` 精确 ASCII 字节串，均无命中。该阴性结果**不能定位或排除**使用哈希名、间接名或通用容器的 reader；没有据此编造 reader VA。输出见 `native_reader_probe.json`。

并尝试执行三个既有 closure 脚本：W6-01 自检成功；W6-02 与 W6-03 在初始化阶段失败，均缺少配置所指向的 `<work-root>\\fm27\\fm27main\\reports\\fm27_schema_index.json`。因此它们不能在当前环境重新产生独立的新分析结果。尽管已有静态导出与 delta，复用旧 delta 不等于本次新追踪。

六张目标 server 表 held 数为 CLUB 91、NTC 192、NATION 54、STADIUM 7、TEAM 45、COMP 113，合计 **502**。题目所说的 562 包含相应 client 表另有 **60** 个 held 项（CLUB 9、NTC 3、NATION 12、STADIUM 3、COMP 33；TEAM 无对应 client 表计入），与 W6 汇总相符。数字是 W6 coverage 中的完整字段状态数；W6 delta JSON 本身仅存差量及证据记录，不是完整 inventory。

## 方法与证据边界

- 汇入 `scratch/w6_01_club_stadium/out/club_stadium_l3_delta.json`、`w6_02_comp_team/out/comp_team_l3_delta.json`、`w6_03_ntc_nation/out/ntc_nation_l3_delta.json` 的 700 条逐字段证据记录；保存原始状态、样本与 VA，不伪装成完整 562 项清单。
- 用三个 W6 delta 的权威 coverage 验证 server 侧 held 数，并与 `reports/w6_master_summary.md` 核对 client 侧余数。六表总列统计应按覆盖率表理解，不能把 sparse delta 条目数当总字段数。
- 汇入全库字典中的 `server/client` extra 成员指纹，以及 summary 32 个 body 的结构 inventory。summary body 的 typed/opaque 字节数、偏移、长度及既有 W2 字节重组结论均原样保留；此 inventory 提供结构证据，不足以命名 opaque payload 的业务语义。
- 106 XML、IL2CPP schema/枚举及实库分布不能单独证明某个 held wire slot 与某个属性的绑定。只有已有精确 reader/handler 链与独立实证的 W6 结论可以命名。

## Extra / summary

`server_extra` / `client_extra` 现有 W2 解析已记录 `simple_vars`、`table_extra_3`、`table_extra_9` 的大小与 SHA-256，部分结构有解析但未命名值继续 opaque。summary 为 32 bodies，合计 **5,204,977 opaque bytes**；W2 已报告全体重组 SHA-256 恒等、`diff=0`。该零差异证明字节闭合，不证明内容语义。本次尚未以 editor.exe 的反汇编 call graph 还原 native reader，也未将 opaque 字节升级为命名字段。

## 产物与复现

- `fm27_o2_held_closure.json`：逐项继承的 W6 字段证据、extra 指纹与 summary body inventory。
- `o2_validation.json`：held coverage、opaque 计数、产物 SHA-256。
- `scripts/o2_held_closure.py`：执行聚合与一致性闸门；支持 `--help`、`--selftest`、`--build`。本次 `--selftest` 返回 0。
- 目标 `editor.exe` SHA-256：`20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`。没有启动 editor/game，也没有修改任何外部只读目录。
