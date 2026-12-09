# M3 第 2 轮：player_ratings_data / expected_score_data

- DLL SHA-256：`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- JSB SHA-256：`762bcbc8b4dc2fe6464f076d15321cb7317ba36d4a7fc1b270d25ed8c3f677bf`（解码语义 JSON：`fm27game_import\tracks\t01_jsb_core\out\decoded_core\shared__data__simatch.fmf\simatch\player_ratings_data.jsb.json`）
- SQL：`player_ratings_data`、`expected_score_data` 均由 `0x03A99960` 注册；13 个字段槽在 `0x0587F170..0x0587F1D0`。O4 中这批槽的读取/写入引用集中在 `0x0011E100`。

## 可复核的配置语义

- 评分起始值：`6700`；版本字段：`{'version': {'version_major': 6}, 'version_minor': 0, 'version_release': 0, 'version_year': 26}`。该值在评分制中看似千分缩放，但“实际除以 1000”需运行时代码确认。
- Expected-score multiplier（原始整数）：
  - Exceed Significant with Win: 正向 `1200`, 负向 `1000`
  - Exceed Significant with Draw: 正向 `1200`, 负向 `1000`
  - Exceed with Win: 正向 `1100`, 负向 `1000`
  - Exceed with Draw: 正向 `1100`, 负向 `1000`
  - Exceed Same Result: 正向 `1000`, 负向 `1000`
  - Neutral: 正向 `1000`, 负向 `1000`
  - Deceed Significant with Loss: 正向 `1000`, 负向 `1000`
  - Deceed Significant with Draw: 正向 `1000`, 负向 `1000`
  - Deceed with Loss: 正向 `1000`, 负向 `1000`
  - Deceed with Draw: 正向 `1000`, 负向 `1000`
  - Deceed Same Result: 正向 `1000`, 负向 `1000`

- 期待比分 multiplier 以 1000 为中性基准：1200=配置值的 1.2×、1100=1.1×；只有“Exceed Significant”两项正向 1200、“Exceed”两项正向 1100，其余正负均 1000。负向未见加权。此为表值解释，实际运行时的乘法执行路径尚未由反汇编确认。

- 嵌套系数表：30 组，每组 [52] 项；完整逐组 52 项保存于 JSON。事件权重在各组间确有变化：
  - 90min Adjuster: `-1050..-440`（22 个值）
  - Goals: `500..600`（3 个值）
  - Assists: `300..350`（2 个值）
  - Tackles Won: `40..56`（2 个值）
  - Clean Sheet: `25..500`（5 个值）
  - Saves: `0..100`（2 个值）
  - Team Goals For: `50..75`（2 个值）
  - Team Goals Conceded: `-100..-50`（3 个值）

常见事件系数摘录以第 0 组为例（原始整数）：
  - 90min Adjuster: `-720`
  - Goals: `600`
  - Good Goal Adder: `100`
  - Great Goal Adder: `200`
  - Decisive Goal: `350`
  - Decisive Late Goal: `400`
  - Cumulative Goal Bonus: `300`
  - Goals minus xG times 100 (only if negative): `4`
  - Assists: `300`
  - Cumulative Assist Bonus: `200`
  - Shots: `30`
  - Shots On Target: `20`
  - Penalties Scored: `350`
  - Penalties Missed: `-200`
  - Key Passes: `30`
  - Passes Completed: `7`
  - Passes Incomplete: `0`
  - Dribbles: `20`
  - Times Was Fouled: `30`
  - Crosses Completed: `40`
  - Crosses Incompleted: `-8`
  - Chances Created: `0`
  - Open Play xA: `7`
  - Tackles Won: `40`
  - Tackles Lost: `-20`
  - Interceptions: `50`
  - Fouls Committed: `-40`
  - Blocks: `50`
  - Clearances: `0`
  - Mistakes Leading to Goals: `-300`
  - Possession Won: `0`
  - Aerial Duels Won: `20`
  - Aerial Duels Lost: `-20`
  - Clean Sheet: `500`
  - Own Goal: `-300`
  - Saves: `100`
  - Good Saves Adder: `200`
  - Great Saves Adder: `400`
  - Penalties Saved Adder: `450`
  - Penalties Conceded: `0`
  - Keeper less than 5 shot boost: `125`
  - Yellow Card: `-50`
  - Second Yellow Card: `-100`
  - Red Card: `-300`
  - Shootout Scored: `200`
  - Shootout Missed: `-200`
  - Shootout Saved: `300`
  - Shootout Winning Pen: `100`
  - Shootout Saved Pen to Win: `300`
  - Shootout Missed Losing Pen: `-100`
  - Team Goals For: `50`
  - Team Goals Conceded: `-100`

- 位置映射：JSB 明确存有 40 组 `{index, role}` mask；原始映射见 JSON。当前证据未证明 30 个嵌套 coefficient sets 与 role_lookup 的一一对应顺序，因此未强行做位置名/系数表映射。

## 反汇编与调用链

- 字段注册器 `0x03A99960`：没有直接 caller（O4 direct-call 表）；调用 `14` 次通用字段/注册入口，写入上述全局槽。
- `0x0011E100`（大小 `4444` B）：处理字段槽；调用/反向引用明细和完整 disassembly 位于 JSON。其 call-outs 为 loader/runtime utility 候选，未将通用容器/分派函数冒称评分公式。
- 这里可确证“数据表里有哪些基准和事件项”；不能仅凭 JSB 数值和 loader 汇编，断言实时评分会如何迭代事件或具体千分换算。当前未找到含评分算术/位置修正计算的终端评分例程，故行为链标记 held。
