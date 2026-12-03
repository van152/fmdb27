# T21B：训练成长数值链（课程 → 属性增长 → 写回）

## 1. 范围与结论状态

本报告来自 DLL / JSB 的离线静态读取，不启动游戏、不调试进程、不修改外部游戏文件。
- **已证实**：`0x0172F5E0` 序列化字段布局；DLL 的 62 个训练课程名称→ID；JSB 顶层训练项的名称、分类与 DLL ID 对齐。
- **未定位**：按课程 ID 索引的成长权重浮点表及 `coaching quality / player potential / age factor` 乘算公式。没有据此推测公式。

## 2. B1 — 训练记录序列化字段与调用链

入口函数 `0x0172F5E0`，范围 `0x172f5e0–0x172fbd6`。该函数组装字段名/值并送入通用序列化接口；以下偏移均相对记录对象基址 `RBX`：

| 字段 | 偏移 / 地址表达式 | 读取类型 | 反汇编证据（RVA） |
|---|---|---|---|
| `player_id` | `[object + sign_extend(*(int32*)(*(ptr*)(object+0x8)+0x4)) + 0x14]` | 32-bit integer / dword read | `0x0172F66B` `mov r14d,[rbx+rax+14h]`; `0x0172F667` `movsxd rax,[rax+4]` |
| `club_training_intensity` | `object+0x1F3` | signed int8 | `0x0172F8A9` `movsx r14d,byte ptr [rbx+1F3h]` |
| `national_training_intensity` | `object+0x1FD` | signed int8 | `0x0172F96A` `movsx ebx,byte ptr [rbx+1FDh]` |
| `individual_focus` | `object+0x198 -> pointed record+0x6` | signed int8 | `0x0172F600` `mov rax,[rcx+198h]`; `0x0172F60C` `movsx r12d,byte ptr [rax+6]` |

`player_id` 的位移不是在此函数内写死：`[object+8]` 指向字段描述，`movsxd` 从描述的 `+4` 读取有符号位移，最终 dword 读取在 `object + displacement + 0x14`。`individual_focus` 经过 `object+0x198` 指针后取偏移 `+6`；另两种训练强度分别从 `+0x1F3` / `+0x1FD` 符号扩展一个字节。

### 调用图（最多向上 3 层；q.py 预建调用交叉引用）

```text
状态写回：
  0x0171B140 ─┐  0x0171B2B0 ─┐  0x0171C470 ─┐
  0x0172FD30 ─┼─> 0x0172F5E0（字段序列化/存取点） <─ 0x03F32720
              │
              └─ setters / 群体更新路径；典型上行：0x016CE030 → 0x016DB2A0 → 0x0171B140 → 0x0172F5E0

课程 ID 消费：
  0x00E9E420 → 0x016EB5F0 → 0x016EF880 → 0x016F25A0（模板课程名→ID）
  0x00E9E420 / 0x016C3E80 → 0x016EC590 → 0x016EF880 → 0x016F25A0
  0x016C3500 / 0x016C4770 → 0x016ECDE0 → 0x016F25A0（训练会话记录解析）
```

已核实的写回调用点：`0x0171B140:0x0171B273`、`0x0171B2B0:0x0171B3E6`、`0x0171C470:0x0171C5CF`、`0x0172FD30:0x0172FDC9`、`0x03F32720:0x03F3284B` 均调用 `0x0172F5E0`。`0x016EF880` 是日程模板读取器：它调用 `0x016F25A0`，把返回的 `AX` 写入模板记录槽（反汇编可见 `[rsi+rcx*8+2/+4/+6]` 一类存储）；`0x016ECDE0` 解析 `TRAINING_SESSION` 数据并调用同一名称→ID 映射函数。

**调用图解释边界：**这些证据确认了记录字段的序列化/变更路径与模板课程 ID 的解析/消费路径；没有静态证据证明这两条路径共同实现了属性成长公式。

## 3. B2 — 课程 ID → 成长权重表

`0x016F25A0` 现场恢复 62 项名称→ID 映射；其调用者为 `0x016ECDE0`、`0x016EF880`。在这两个解析调用者以及目标 `0x016F25A0`、`0x0174A5A0`、`0x0170FE50` 的定向检查中，未发现按课程 ID 索引的 `movss/movsd` 浮点数组访问。`0x016EF880` 命中的是把课程 ID 写入模板的 16-bit 槽，不是浮点权重查表。

**结论：未定位。**本轮没有足够证据把任何数组认定为“课程 ID→成长权重”，因此不报告数组地址、上界或浮点样本。此结论是对上述 ID 解析/训练管理关联函数的定向分析，不等价于穷尽反汇编 DLL 全部函数或 `.tls$` 全部内容。

## 4. B3 — JSB 数据侧对齐与分类统计

解码文件 `tracks/t01_jsb_core/samples/data__game_simulation__training.fmf/training/training_sessions.jsb`，SHA-256 `9f99d3db032fb12b0dfc6f50cbb389e3ce6e449f4344e317a576c611ac3f7c6c`，18878 bytes。顶层 `data_array` 数量字段位于 JSB 字节偏移 `0xc`，计数为 **59**；扁平 `to_plain_json` 记录数为 **1215**。因此输入标注的 1,215 是扁平语义字段记录数，不是顶层课程对象数。按名称匹配：58/59 个 JSB 名称（98.31%），占 DLL 62 个 ID 的 58/62（93.55%）。

| category | JSB 课程条数 | 已匹配 ID | ID 段分布（数量） | 类内 ID 顺序 |
|---|---:|---:|---|---|
| Tactical Understanding | 8 | 7 | 1-10:7 | 升序 |
| Match Preparation | 9 | 9 | 100-109:9 | 升序 |
| Footballing Development | 29 | 29 | 200-203:4, 220-244:25 | 升序 |
| Physical & Recovery | 9 | 9 | 300-304:5, 320-322:3, 600:1 | 升序 |
| Extra-Curricular | 3 | 3 | 400-402:3 | 升序 |
| Match | 1 | 1 | 500:1 | 升序 |

类内规律：所有分类的已匹配 ID 均按 JSB 数组顺序非降序排列；分类内使用的 ID 段分别是 Tactical Understanding `1–7`、Match Preparation `100–108`、Footballing Development `200–203/220–244`、Physical & Recovery `300–304/320–322/600`、Extra-Curricular `400–402`、Match `500`。DLL 中另有未出现在该 JSB 的 ID `8,9,10,109`；JSB 的 `Passing Style` 名称在 DLL 62 项表中无匹配。

## 5. B4 — 成长公式常数

**未定位。**由于 B2 未定位按 ID 索引的权重表，当前证据不能确认哪个权重会乘上教练质量、球员潜力或年龄因子；不将解析器中的通用浮点边界常量误报为成长常数。

## 6. 验收与留白

- 验收：`py -V:3.12 -B scripts/t21b_training_growth.py --selftest`。
- 可复现数据：脚本从 DLL 的 `0x0172F5E0`、`0x016F25A0` 现场重新提取字段与 ID，并现场解码 JSB；不依赖本报告 JSON 作为断言输入。
- 留白：需要继续检查非训练模块中的成长/模拟代码、`.tls$` 全区及候选数据数组交叉引用，才能确定是否有权重表与乘算公式。
