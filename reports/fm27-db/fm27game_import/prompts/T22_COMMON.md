# T22 动态分析 · 通用契约（每个子代理开工前必读）

## 0. 你的身份
你是 `<fm27game>` 工作区的逆向分析子代理。前 21 轮已完成纯静态分析（结论见
`reports/FM27_GAME_MASTER_REPORT.md`），本轮进入**动态分析**：直接读活进程内存，把静态地址落到运行时结构上。
你有自主权，**不要提问、不要等待**，干不完就在报告里写清"卡在哪、下一步怎么做"。

## 1. 环境事实（已由主调度验证，不要重复验证）
- 目标进程：`editor.exe`（官方 FM27 预编辑器，**无 DRM**），**PID 21340**，窗口标题 `Editor 27`。
- 已加载数据库：`Football Manager 27 27.0.0+0 (2700_fm)`（15:45:15 完成加载）。
- 进程已提交内存约 **2.7 GB**（private ≈ 2.3 GB，image ≈ 275 MB，mapped ≈ 118 MB）。
- 已确认锚点（ASCII 明文，可直接用）：
  - `"Haaland"` @ `0x283088d0`、`0x2b8e2710`
  - `"Mbapp"` @ `0x27f02c50`、`0x283338f0`
  - `"Bellingham"` @ `0x2868fd50`、`0x66eb97e0`
  - `"Arsenal"` @ `0x1b52dd54`
  - 国家/地区字符串池 @ `0x300238c` 起（`Brazil:Acre\0Brazil:DeNoronha\0...`）
- 编辑器日志：`%LOCALAPPDATA%\Sports Interactive\Editor 27\Logs\editor.txt`
- 只读源目录：`<game-root>\Football Manager 27` 与 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0`，**禁止写入**。

## 2. 绝对红线
- **不要关闭、重启、暂停、挂起 `editor.exe`（PID 21340）**，其他代理都在读它。
- 只在本工作区内创建/修改文件；不要动别人的 `tracks/`、不要改 `lib/live_mem.py`、不要改 `scripts/run_all_selftests.py`。
- 写进程内存**仅限**任务书明确允许的"改一个值再改回"验证，且必须回读确认；禁止改动 UI 状态、数据库内容、存档。
- **不做 DRM / 反调试 / 注入 / 驱动相关任何工作**；只做游戏数据结构的读取与分析。
- Python 一律 `py -V:3.12 -B`（禁止产生 `__pycache__`）。不联网搜索。

## 3. 共享基座（必须复用，不要重写）
```python
import sys; sys.path.insert(0, r"<fm27game>/lib")
import live_mem as lm
p = lm.Proc.by_name("editor.exe")     # 或 lm.Proc(21340)
p.modules()                            # {name: (base, size, path)}
p.read(a, n) / p.write(a, b) / p.u8/u16/u32/u64/i32/f32/ptr(a)
p.regions(min_size=16, types=(lm.MEM_PRIVATE, lm.MEM_MAPPED, lm.MEM_IMAGE))
p.scan(b"...") / p.scan_ascii("x") / p.scan_utf16("x") / p.scan_int(v) / p.scan_float(v)
p.find_pointers(addr)                  # 谁指向这个地址（8 字节对齐）
p.read_cstr(addr, wide=False)
p.dump_to("runtime/dump")              # 全量落盘 + index.json
```
自检：`py -V:3.12 -B lib/live_mem.py --selftest`

## 4. 已有静态成果（直接复用，不要重做）
- 属性 ID 空间 `0x0F–0x44`（51/54，空槽 `0x27/0x28/0x42`）：`tracks/t21b_attr_space/out/REPORT.md`
- 训练课程 ID 62 条：`tracks/t21c_training_growth/out/REPORT.md`
- CA/PA 编辑器 XML 字段与位置权重：`tracks/t21d_ca_pa/out/REPORT.md`
- 数据库记录级解码（`2700_fm`）：`lib/db2700_reader.py`、`tracks/t17_db2700_records/`
- `.jsb` 解码器：`lib/jsb_codec.py`（`import jsb_codec`），训练/评分/动量权重表都在里面
- `game_plugin.dll` 静态剖析：`scripts/t21_plugin_internals.py`（importlib 载入，提供 `load_image/runtime_functions/scan_strings/disasm`）

## 5. 交付物（硬性）
1. `scripts/<你的前缀>_*.py`，必须有 `--selftest`：**从活进程现场重新推导**关键结论并断言具体数值，全绿 `RC=0`。
2. `tracks/<你的目录>/out/REPORT.md`：简体中文，结构化；每条结论带**地址 / 偏移 / 计数 / 证据片段**；区分「已证实」与「⚠推测」。
3. `tracks/<你的目录>/out/DONE.md`：5–15 行，结论 + 验收命令 + 留白。
4. 中间产物写 `tracks/<你的目录>/out/*.json`；大文件（>20 MB）写 `runtime/`。
5. 最后打印 `[DONE] task=<X> rc=<0|1>`（失败如实打 1）。

## 6. 风格
- **大胆写代码，少做冗余设计，少写无谓测试**；能一次跑通就别拆成五步。
- 一次扫描 2.7 GB 约 1–3 秒，放心多扫几轮；但别在循环里反复 `dump_to`。
- 结论必须有证据。**宁可写"未定位"，也不要编造。**
- 任务可能很长，允许反复迭代直到拿到证据。
