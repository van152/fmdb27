# coordinator（编排层）现场笔记 · T22 动态阶段

> 这些是coordinator亲自在 `editor.exe`（PID 21340）里验证过的锚点，可直接引用，不必重验。
> 若与你的扫描结果冲突，以你的现场结果为准，并在报告里注明差异。

## 1. 模块
- `editor.exe` base = `0x140000000`，size = `0x32DF000`（≈50 MB）。
- **`game_plugin.dll` 未被加载**，T21 的 RVA（`0x035E12C0` / `0x016F25A0` / `0x04C2C810`）在 editor 里不存在。

## 2. 属性名表（在 editor.exe 镜像内，静态字符串）
- 区间：`0x141D4125C` ~ `0x141D415A2`，共 **51** 条，**按字母序**排列，不是 ID 序。
- 内容（去掉下划线重复项后）：
  Acceleration, Agility, Balance, Injury Proneness, Jumping Reach, Natural Fitness, Pace, Stamina,
  Strength, Corners, Crossing, Dribbling, Finishing, First Touch, Free Kicks, Heading, Long Shots,
  Long Throws, Marking, Passing, Penalty Taking, Tackling, Technique, Versatility, Aggression,
  Anticipation, Bravery, Composure, Concentration, Consistency, Decisions, Dirtiness, Flair,
  Important Matches, Leadership, Movement, Positioning, Team Work, Vision, Work Rate, Aerial Reach,
  Command Of Area, Communication, GK Eccentricity, Handling, Kicking, One On Ones, Reflexes,
  Rushing Out, Tendency To Punch, Throwing
- **这张表里没有 `Determination`，也没有 `Off The Ball`** —— 但 `Determination` 在另一处池子里：
  `0x141D4D92A`（附近还有一批字符串，值得整段 dump）。
- 结论方向：`0x27 / 0x28` 极可能就是 Determination / Off The Ball，但它们在**另一个枚举/另一张表**里，
  所以属性 ID 空间和这张显示名表不是一一对应。需要找 ID→名称的查表结构来定案。

## 3. 国家/地区池
- `0x300238C` 起：`Tasmania\0Australia:Victoria\0...\0Brazil:Acre\0Brazil:DeNoronha\0...`（连续 ASCII 块）。

## 4. 球员名字的存储方式（重要）
- 名字是 **MSVC `std::string` SSO 内联**：字符直接写在结构里，**没有堆指针指向它**。
  所以 `find_pointers(name_addr)` 返回空是正常的，不要在这上面浪费轮次。
- 实测布局：每个条目 **0x20 字节**：
  ```
  +0x00  char name[16]     // "Haaland\0..."
  +0x10  u64               // 观测值 14/15/16/18 —— 不是容量，含义待定
  +0x18  u32, u32          // 观测值 (8,6)/(7,7)/(6,7)/(42,5) —— 疑似两个索引/ID
  ```
- 连续块示例：`0x28308630` ~ `0x28308D30`，56 条（Tendayi / Darikwa / Wickens / … / Haaland(idx 21) / Ayyoub / Bouaddi）。
  这更像"某个球员列表的名字缓存"，不一定是全局名字库。
- 另一个 `"Haaland-Nilsen"` @ `0x2B8E2710`（不同的人，不同池）。

## 5. 找 person 记录的建议路线
1. 先在**同一 0x20 结构块**里找"名字 + 后续 51 字节属性"的关系：记录可能就紧跟在这类名字条目之后，
   或者条目里的 `(u32,u32)` 是索引，指向真正的 person 记录数组。
2. 用"同一块里 56 个名字"作为样本：如果条目后面 0x20 处开始出现 1–20 的字节串，那就是属性数组。
3. 也可反向：全内存找 `>=40` 个连续落在 1–20 的字节（属性数组），再往前 0x100 内找 16 字节可打印串（名字），
   两者同属一个 4 KB 页的候选优先。
4. 校验：Haaland 的 Finishing/Pace/Strength 等应与现实量级一致（不用精确，但门将的 Handling 必须显著高于中卫）。

## 6. 内存快照
- `runtime/dump/` 已由 T22A 落盘 2.6 GB，`runtime/dump/index.json` 有完整区域索引。
  离线分析可直接读这个快照，比反复扫活进程快得多（活进程每次全扫 1–3 秒）。

## 7. coordinator补充：UID 路线与 0x30 步长索引表（16:20 追加）
- `u32 701095`（Błaszczykowski 的 person_uid）在活进程命中 6 处：
  `0x4a4e679c 0x829a7ca8 0x8ee1a65c 0x8ee1a660 0x90df3f98 0x7fff5dcc5d65`
- `0x8ee1a61c` 起是一张**步长 0x30（48 B）的索引表**，条目布局（实测）：
  ```
  +0x00 u32 flags   (0x101 / 0x1001 / 0x1003 …)
  +0x04 u32 0x41D4BC98（疑似日期/时间戳，全表相同）
  +0x08 u32 序号    (5322, 5323, 5324 … 连续递增)
  +0x0C u32 UID     (= 701095)
  +0x10 u32 UID     (重复一次)
  +0x14 u32 0
  +0x18 u32 / +0x1C u32 / +0x20 u32 / +0x24 u32 / +0x28 u32 0xFFFFFFFF
  ```
- 该表**不含属性数组**（整条只有 48 B）。它是"UID → 某物"的索引，真正的 person 记录要顺着
  `+0x18/+0x1C` 这类字段（疑似偏移/子键）再跳一层。
- coordinator在 6 个 UID 命中点 ±0x4000 范围内找"≥40 字节连续 1–20"，最长只有 8 字节 —— 
  **属性数组不在 UID 附近**，要么在别的大结构里，要么按 person 序号单独成数组（u8[51] 或 u16）。
- 因此建议：先确定"person 序号/UID 与属性数组的映射方式"，再谈偏移。别在名字或 UID 附近硬找。
