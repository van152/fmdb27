# W2-05 — FM27 summary.dat 字段级 L3 解码 + game_plugin.dll ≡ editor.exe 同源证明

- 脚本：`scripts/w2_05_summary_and_equiv.py`（`--build` / `--selftest`，退出码 0/1/2）
- summary.dat：<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\summary.dat（SHA-256 `b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841`，36 B 头 + 32 个 body + 尾块）
- 证据等级：L1 字节级闭合 + L2 结构参照 + L3 静态二进制分析（精确 VA）；L4 = 0。

## Part A：summary.dat 字段级重建（diff == 0）

- 重组字节数：5,717,172 vs 原文件 5,717,172； SHA-256 匹配：True；diff：0 B
- 文件头：magic `03 01 74 61 64 2e`，version=3，id_count=6，id_list=['0xffffffff', '0x102', '0x2007d00', '0xff000000', '0x7ffffff', '0x1f143']
- body 间分隔符：`ff ff ff ff 03`；body 内部 segment 分隔符：`ff ff ff ff`
- body 数：32；尾块：32,765 B，前缀 u32×4 = [922746880, 134217728, 33554432, 1375731712]
- body 间分隔符：`ff ff ff ff 03`；body 内部 segment 分隔符：`ff ff ff ff`
- 覆盖：总 5,717,172 B，有类型字段 481,597 B，held/unknown opaque 5,235,575 B（原样保留，重组恒等）

### Body 家族与样本（前 10 个）
- offset=36 len=1,931 family=table typed=0/1,931 addr_ref=0 ustring=0 markers=[]
- offset=1,972 len=145,640 family=table typed=18,992/145,640 addr_ref=65 ustring=0 markers=[0, 2, 5]
  指针样本：['0xb7bd73', '0x51311c8', '0x773ddefa', '0x773b058b', '0x773b2712']
- offset=147,617 len=193,677 family=table typed=17,547/193,677 addr_ref=74 ustring=0 markers=[0]
  指针样本：['0x773b1f21', '0xc9956f', '0x7735d07d', '0x773bece3', '0x773b1f23']
- offset=341,299 len=193,422 family=chain typed=20,732/193,422 addr_ref=72 ustring=0 markers=[0, 4]
  指针样本：['0xfd182', '0x1605c0f', '0x77388a6b', '0x1d6e4', '0x1605c0e']
- offset=534,726 len=188,149 family=table typed=19,533/188,149 addr_ref=103 ustring=0 markers=[0]
  指针样本：['0x3d12896', '0x1628a31', '0x162813d', '0x162813c', '0x19324']
- offset=722,880 len=159,426 family=chain typed=19,736/159,426 addr_ref=218 ustring=0 markers=[0, 2]
  指针样本：['0x55dd15', '0x16152f9', '0x1615319', '0x1615318', '0x1615317']
- offset=882,311 len=51 family=chain typed=22/51 addr_ref=4 ustring=0 markers=[0]
  指针样本：['0x1c5c0', '0x773c27bf', '0x4c52971', '0x522b8f']
- offset=882,367 len=23 family=chain typed=11/23 addr_ref=2 ustring=0 markers=[2]
  指针样本：['0x522b8c', '0x522b92']
- offset=882,395 len=23,742 family=chain typed=3,478/23,742 addr_ref=128 ustring=0 markers=[0]
  指针样本：['0x522b95', '0x4c4ce4a', '0x4c4b97a', '0x773c299a', '0x4c4b655']
- offset=906,142 len=289 family=chain typed=123/289 addr_ref=21 ustring=0 markers=[0, 2]
  指针样本：['0x4e427d3', '0x4e427c2', '0x512d89c', '0x7735a3aa', '0x4e476df']
- … 共 32 个 body（详见 summary_l3_schema.json）

### 尾块字符串样本

### 未覆盖字段处理
- 所有段按 `empty / marker(0,2,4,5) / addr_ref(01+u32) / record_ref(09+u32) / ustring(u32+utf8) / opaque` 分类；
- opaque 段原样十六进制记录并按原样重组，不做语义猜测；这正是 diff == 0 的前提。

## Part B：game_plugin.dll ≡ editor.exe 数据库层同源

- editor.exe RTTI 总计 2530，其中 `@db` 命名空间 501；game_plugin.dll RTTI 总计 6352，其中 `@db` 715。
- `DATABASE_TABLE@V<表名>@db@@` 工厂类：editor 61 张，plugin 61 张；完全一致：61 张
  editor_only：[]
  plugin_only：[]
- `DATABASE_SUMMARY` 自动单例 RTTI：editor=True, plugin=True

### 字符串与版本门控
- `summary.dat` 完整字面量：editor=False, plugin=False；两侧均无 `summary.dat` 完整字面量；文件名在运行时由组件拼接（editor 可见 `summary` 拼接片段；两侧均有 `.dbc .dbs .dat` 扩展名表）
- 版本门控常量立即数出现次数：editor 0x0FA0=87, 0x0EA9=8；plugin 0x0FA0=530, 0x0EA9=44
  示例（VA: 前6B opcode 上下文）：editor 0x0FA0=0x1406dbdbe:85 fc 00 00 00 3d, 0x1406f7a43:64 0f b7 45 e4 3d, 0x140705ab3:be 20 07 00 00 3d, 0x14070a7a6:77 0f b7 45 d4 3d; plugin 0x0FA0=0x180029a8e:00 00 c7 44 24 30, 0x180029aa2:4c b5 ef 04 41 b8, 0x180029d61:00 00 c7 44 24 30, 0x180029d75:79 b2 ef 04 41 b8; editor 0x0EA9=0x1409a2325:40 1c 01 75 e3 e9, 0x140b16d93:04 00 00 00 0f 8f, 0x14140df29:00 48 85 c0 0f 84, 0x141551624:01 00 00 00 0f 84; plugin 0x0EA9=0x180016bf8:ad 4c 39 d6 0f 84, 0x1804e5c41:57 63 48 75 0f 8f, 0x180568bb6:3c 01 0f 94 c2 e9, 0x1805ac1ec:03 48 39 cb 0f 83

### 代码交叉引用（L3 精确 VA 样本）
- editor.exe 0x140c8fc2e → str:fm_db_summary
- game_plugin.dll 0x18148b93e → str:fm_db_summary

### slot[17] 读取路径
- editor.exe：W1 L3 证据：editor.exe 0x140F74F30（RVA 0xF74F30）为表记录槽读取器，通过 vtable[0x28] 依次读 +8/+12/+16 处 4B 槽（sub_140F74F30，见 w2_01 反编译产物）
- game_plugin.dll：held（未在 game_plugin.dll 定位同名符号；vtable 调用习语计数见上文，精确等价需进一步机器码比对）

### 结论
- L3 部分同源：DATABASE_TABLE RTTI 表集合完全一致; DATABASE_SUMMARY 单例 RTTI 两侧均存在。

## 验收
- `py -V:3.12 -B scripts/w2_05_summary_and_equiv.py --build`：退出码 0
- `py -V:3.12 -B scripts/w2_05_summary_and_equiv.py --selftest`：退出码 0
- summary.dat 重组 SHA-256 与原文件恒等（diff == 0）。
