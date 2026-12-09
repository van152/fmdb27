# t151: people_db.dat 通用双向无损回写 + editor.exe 仿真验收

- status: **complete**
- 全量无损重编码: 658011 行, SHA-256 一致, diff=0
- 重编码耗时: 69.98s

## 哈里·凯恩 (球员, ptype=2) 双路回读
- CA (PCAB): wire@6 184->190, pure_readback=190 ok=True
- PA (PPAB): wire@8 185->195, pure_readback=195 ok=True
- Finishing (PDfn): wire@46 19->20, pure_readback=20 ok=True
- Pace (PDpc): wire@82 14->17, pure_readback=17 ok=True
- Unicorn CA: C++ mem @0x300000200 obj_off=-120 value=190 target=190 ok=True
- Unicorn PA: C++ mem @0x300000202 obj_off=-118 value=195 target=195 ok=True
- Unicorn Finishing: C++ mem @0x300000219 obj_off=-95 value=20 target=20 ok=True
- Unicorn Pace: C++ mem @0x30000023d obj_off=-59 value=17 target=17 ok=True

## 瓜迪奥拉 (非球员/名帅, ptype=1) 双路回读 (Ncha, obj_off=-190)
- resolved wire off=23 190->191
- pure_readback=191 ok=True
- Unicorn ok=True value=191

## 修改后 .dat 纯 Python 回读
- Kane: PCAB=190 (target 190), PPAB=195 (target 195), PDfn=20 (target 20), PDpc=17 (target 17)
- Pep: wire@23 = 191 (target 191)

- 总耗时: 243.92s  all_ok=True
