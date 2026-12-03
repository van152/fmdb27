# DONE · T22G 独立复现

- 模块基址：`editor.exe` base=`0x140000000` size=`0x32df000`（已证实）。
- 属性名池：中心 `0x141d412f5`，窗口 160 条可打印串；属性子块 `0x141d41269`(Agility)…`0x141d415a3`。
- 三球员名命中：Haaland `0x283088d0`(52)、Mbapp `0x27f02c50`(80)、Bellingham `0x2868fd50`(31)。
- 关键独立结论：`find_pointers` 对三人锚串均 = 0（全 52 命中多目标扫描亦 0）→ 本 build 不用 64 位指针引用姓名。
- 54 个候选 run 全部 plausible=0，为姓名库结构化填充，非 1–20 属性数组（⚠未定位到真正属性数组）。
- 验收：`py -V:3.12 -B scripts/t22g_independent.py --selftest` → rc=0。
- 留白：球员属性数组改从记录 ID / CA-PA 结构入手；交叉核对其它组「指针→属性数组」说法。