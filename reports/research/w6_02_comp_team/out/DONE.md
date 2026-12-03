# W6-02 验收

- `py -V:3.12 -B scripts/w6_02_comp_team_closure.py --build`：退出码 0，生成 `comp_team_l3_delta.json` 和 `REPORT.md`。
- `py -V:3.12 -B scripts/w6_02_comp_team_closure.py --selftest`：退出码 0，静态指令/4CC 与真实载荷交叉验证通过；JSON 与报告从输入重算后逐字节一致。
- 未启动游戏或编辑器，未重新导出函数；L4 = 0。
