# T22F DONE

结论：未取得真实断点命中，降级交付 rc=1。

原因：
1. 单实例互斥：第二个 editor.exe 启动后立即退出，进程表中仅主进程 PID 21340 存活；按红线禁止 attach/暂停/关闭 21340，故无可下断点的第二实例。
2. 日志未出现新实例的 `Loaded database` 行。
3. 静态端：定位到 "Crossing"/"Determination"/"Concentration" 三字符串（.udata），但 editor.exe 内未找到直接代码 xref（.sdata/.text1 扫描无果），xrefs=[]。

落盘文件：out/anchors.json、out/hits.json（[]）、out/REPORT.md、out/DONE.md、out/bp.rz（模板）、scripts/t22f_x64dbg.py（--selftest）。

验收：`py -V:3.12 -B scripts/t22f_x64dbg.py --selftest` 应全绿；末台打印 `[DONE] task=T22F rc=1`。

留白：如后续可启第二实例，可用 bp.rz 的 `db <base+0x1D412F5>` 等模板改为真实指令地址再下断命中。
