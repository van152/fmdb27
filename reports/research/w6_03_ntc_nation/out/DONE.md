# W6-03 验收记录

以下命令在 FM27 工作区对最终脚本实跑：

| 命令 | 退出码 | 结果 |
|---|---:|---|
| `py -V:3.12 -B scripts/w6_03_ntc_nation_closure.py --help` | 0 | 正常显示用法 |
| `py -V:3.12 -B scripts/w6_03_ntc_nation_closure.py --build` | 0 | PASS build |
| `py -V:3.12 -B scripts/w6_03_ntc_nation_closure.py --selftest` | 0 | PASS selftest；重读底库并逐字节比较重新生成的 JSON 和报告 |

W5 的 368 个 held 路径全部入账：99 个新增具名、8 个内部持久化标记、261 个仍 held。四个 archive 成员逐行闭合，footer 差均为 0；L4 = 0。未启动或附加游戏/编辑器进程。

| 文件 | SHA-256 |
|---|---|
| `ntc_nation_l3_delta.json` | `2284e995bdc0ea512ef3bdba9f6bd988df7ff47a736142e23dc841632b17b067` |
| `REPORT.md` | `4550bf575d345506ab1b11e562000f793e3f265cc56554c06c5e5ccc9282ccea` |
