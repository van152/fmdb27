# 收尾任务简报（T21 终段 · 4 个并行子代理）

## 0. 你的身份与目标
你是 `<fm27game>` 工作区的逆向分析子代理。本次只有一轮机会，请**自主、彻底地干完**，
不要提问、不要等待。干不完的部分要在 REPORT 里写清楚"卡在哪、下一步怎么做"。

## 1. 硬性红线（违反即报废）
- 工作区根：`<fm27game>`。**所有创建/修改的文件必须在此内**。
- 只读源：`<steam-lib>\steamapps\common\Football Manager 27` **100% 只读**。
- ~~纯离线静态分析：绝不启动 `fm.exe` / `editor.exe`，绝不附加调试器~~
  **→ 已被 `runtime/t38/AUTHORIZATION.md` 解除**：现在允许附加运行中进程、下断点、
  读写内存、Frida 插桩、远程调用内部函数。工具见 `scripts/t38_*.py`，
  用法见 `runtime/t38/README.md`。**优先用动态手段，不要再纯静态硬啃。**
- Python 一律 `py -V:3.12 -B`（禁止产生 `__pycache__`）。
- 不要联网搜索。不要 dump >50 MB 的文件。

## 2. 目标文件
```
<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll   (406,938,072 B)
<steam-lib>\steamapps\common\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll
```
（两份内容一致，脚本里用 `CANDIDATES` 顺序探测即可。）

## 3. 已经做完的事（**不要重做，直接复用**）
`scripts/t21_plugin_internals.py` 已提供全部底层能力，用 importlib 载入即可：

```python
import sys, importlib.util
sys.path.insert(0, r"<work-root>/tools/python")          # iced_x86 / lief / pefile / numpy
spec = importlib.util.spec_from_file_location("m", r"<fm27game>/scripts/t21_plugin_internals.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

img    = m.load_image()                # dict: data(bytes) / secs / dirs / image_base / size ...
funcs,_= m.runtime_functions(img)      # 144,876 个 (begin_rva, end_rva)，已排序
strs   = m.scan_strings(img)           # bytes -> [rva]   (1,086,003 条，≥4 字符)
rows, bounds = m.disasm(img, funcs, 0x035E12C0)   # [(rva, iced_instr, text, rip_target)]
pairs  = m.name_value_pairs(rows, rva2str)        # 名称->ID 配对（已处理 -1 哨兵）
m.off2rva(img, off); m.rva2off(img, rva)
```
注意：`load_image()` 会把 407 MB 读进内存（约 1 秒），**每个进程只调一次**，别循环调用。
`m.disasm(..., begin)` 需要 `begin` 是 `funcs` 里存在的函数起始 RVA；任意 RVA 会按 +0x4000 兜底。

另有一个成品交叉引用库（**别自己重建**）：
- `tracks/t21_plugin_blackbox/out/string_xref.json` — `{functions_with_strings, refs_total, refs_to_strings, by_func: {"0x03EFDC00": ["str1","str2",...]}}`
- `work/q.py` CLI：`grep <正则>` / `strings <fn>` / `funcs <正则>` / `dump <fn> [行数]` / `callers <fn>` / `callees <fn>`
  （`callers` 依赖 `work/t21/xref.pkl`，已存在）

### 已知事实（可直接引用，不必再验证）
- 该 DLL **未加密**：13 节熵 6.31–7.24；`.xcode` 是异常目录本体（144,876 × `RUNTIME_FUNCTION`）。
- 属性 ID 空间（来自 `0x035E12C0`，`out/attr_name_to_id.json`）：
  位置 `0x00–0x0E`；属性 `0x0F–0x44`（51/54）：
  `0x0F Crossing, 0x10 Dribbling, 0x11 Finishing, 0x12 Heading, 0x13 Long Shots, 0x14 Marking,
   0x15 Movement, 0x16 Passing, 0x17 Penalty Taking, 0x18 Tackling, 0x19 Vision, 0x1A Handling,
   0x1B Aerial Reach, 0x1C Command Of Area, 0x1D Communication, 0x1E Kicking, 0x1F Throwing,
   0x20 Anticipation, 0x21 Decisions, 0x22 One On Ones, 0x23 Positioning, 0x24 Reflexes,
   0x25 First Touch, 0x26 Technique, 0x29 Flair, 0x2A Corners, 0x2B Team Work, 0x2C Work Rate,
   0x2D Long Throws, 0x2E GK Eccentricity, 0x2F Rushing Out, 0x30 Tendency To Punch,
   0x31 Acceleration, 0x32 Free Kicks, 0x33 Strength, 0x34 Stamina, 0x35 Pace,
   0x36 Jumping Reach, 0x37 Leadership, 0x38 Dirtiness, 0x39 Balance, 0x3A Bravery,
   0x3B Consistency, 0x3C Aggression, 0x3D Agility, 0x3E Important Matches,
   0x3F Injury Proneness, 0x40 Versatility, 0x41 Natural Fitness, 0x43 Composure, 0x44 Concentration`
  **空槽：`0x27 / 0x28 / 0x42`**（名称解析链里没有映射）。
- 训练课程 ID（来自 `0x016F25A0`，`out/training_session_ids.json`，62 条）：
  `1–10` 战术理解族、`100–109` 战术单元、`200–203` 个人/球感、`220–244` 团队单元、
  `300–304` 恢复体能、`320–322` 赛程内恢复、`400–402` 团队活动、`500 Match`、`600 Not Available`。
- 训练模块窗口 `0x016D0000–0x017A0000`：75 个带字符串函数（`out/training_module_map.json`）。
  关键：`0x016EF880`(日程模板 71 串) `0x016F25A0`(课程名 62 串) `0x016F3770`(训练大类)
  `0x016F39E0`/`0x01768CA0`(属性名→ID 另两实例) `0x0172F5E0`(训练记录存取)
  `0x0174A5A0`(8 条 `TRAINING_MANAGER_*` 存档补丁派发) `0x0170FE50`(INDIVIDUAL_OOP_TRAINING)
- 其它锚点：CA 入口 `0x04C2C810`；`PLAYER_ATTRIBUTE_SNAPSHOT` 族 `0x030F06E0/0x030F0D90/0x030F1660`；
  随机人属性 `0x03187800`（`REGENERATION_MANAGER_fix_future_regen_wrong_attributes_fm27`）。
- 属性掩码开关字符串：`allow_player_attribute_masking`→`0x00C27D50`、
  `disable_attribute_masking`→`0x005F34B0`、`last_enable_attribute_masking`→`0x00E98050`。
- 数据侧：`fm_Data/` 下 `.jsb` 已全部解码（T01），`training_sessions.jsb` 1,215 条含
  `condition/fatigue/happiness/injuries/sharpness/max_sessions_per_week/category`；
  解码器 `lib/jsb_codec.py`（`import jsb_codec`）。可用它做交叉验证。

## 4. 交付物规格（每个任务都一样）
1. 脚本：`scripts/<你的前缀>_*.py`，**必须有 `--selftest`**，全绿 `RC=0`。
   selftest 必须**从 DLL 现场重新推导**关键结论（不能只读自己写出的 JSON），并断言具体数值。
2. `tracks/<你的目标目录>/out/REPORT.md`：简体中文，结构化，**每条结论都要有地址/偏移/计数/反汇编片段**。
   区分"已证实"与"推测"，推测必须显式标注 `⚠推测`。
3. `tracks/<你的目标目录>/out/DONE.md`：5–15 行，写清结论 + 验收命令 + 留白。
4. 最后在日志里打印 `[DONE] task=<X> rc=0`（rc 非 0 时如实打印）。

## 5. 纪律
- 只写自己任务的目录，不要动别人的 `tracks/`、不要动 `scripts/run_all_selftests.py`（由收尾任务统一处理）、
  不要动 `lib/`。
- 反汇编分析建议节奏：`q.py grep` 找候选 → `q.py dump` 看函数 → 需要看 callee 时再 `disasm`。
  不要一上来就对 144,876 个函数全量反汇编（已有 `string_xref.json` 覆盖）。
- 结论必须有证据。**宁可写"未定位"，也不要编造。**