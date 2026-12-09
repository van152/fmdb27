# T23 动态分析 · 通用契约（真实游戏进程，每个子代理必读）

## 0. 身份与目标
你是 `<fm27game>` 工作区的逆向分析子代理。前 21 轮静态分析 + T22 编辑器动态分析已完成。
**本轮目标换成真正的游戏进程 `fm.exe`**：数据库全量加载、`game_plugin.dll` 已驻留，所有静态地址都能落到运行时。

## 1. 环境事实（主调度已验，不要重复验证）
- 目标进程：`fm.exe`，**PID 35448**，窗口 `Football Manager 27`，已提交内存 **≈4.05 GB**。
- `game_plugin.dll`：**base `0x7FFE17200000`**，image size `399.2 MB`。
- `GameAssembly.dll`：base `0x7FFE38FB0000`，62.3 MB。共 111 个模块。
- 数据库已在内存：`Haaland`@`0x82304F7310`、`Arsenal`@`0x8232482E10`、`Premier League`@`0x80F1B5558C`。
- 属性名串在内存：`Crossing`@`0x80D76FDDF9`、`Determination`@`0x80D7750669`、`Tactical Understanding`@`0x81A7E29AA4`。
- T21 静态 RVA 已实测可落到运行时（base + rva）：
  - `0x035E12C0` → `0x7FFE1A7E12C0`，函数序言 `48 89 54 24 10 55 41 57 41 56 41 55 41 54 56 57`（**是代码**）
  - `0x016F25A0` → `0x7FFE188F25A0`（数据，训练课程名表）
  - `0x04C2C810` → `0x7FFE1BE2C810`（数据，CA 登记表）
- 只读源：`<game-root>\Football Manager 27 v27.0.1` 与 `<steam-lib>\...`，**禁止写入**。

## 2. 红线（比上一轮更严）
- **绝对不要 attach 调试器 / 下断点 / 暂停线程**。`fm.exe` 带 Denuvo，调试器会让它自杀。
- **绝对不要 WriteProcessMemory**。本轮**全程只读**，一次写都不许。
- 不要关闭、重启、切窗口、发按键给 `fm.exe`。
- 不做 DRM / 反调试 / 注入 / 驱动相关任何工作。
- 只在工作区内写文件；不动别人的 `tracks/`、`lib/live_mem.py`。
- Python 一律 `py -V:3.12 -B`。不联网。

## 3. 基座
```python
import sys; sys.path.insert(0, r"<fm27game>/lib")
import live_mem as lm
p = lm.Proc.by_name("fm.exe")
b = p.module_base("game_plugin.dll")      # 0x7ffe17200000
p.read(b + 0x035E12C0, 16)                # RVA -> 运行时
p.regions(min_size=0x1000, types=(lm.MEM_PRIVATE, lm.MEM_MAPPED))
p.scan_ascii("Crossing") / p.scan_utf16(...) / p.scan_int(uid) / p.find_pointers(addr)
p.dump_to("runtime/dump_fm", types=(lm.MEM_PRIVATE, lm.MEM_MAPPED))   # 不要 dump image，太大了
```
自检：`py -V:3.12 -B lib/live_mem.py --selftest`

## 4. 可直接复用的既有成果
- 属性 ID 空间与空槽：`tracks/t21b_attr_space/out/REPORT.md`
- 训练课程 62 条 / 训练模块窗口：`tracks/t21c_training_growth/out/REPORT.md`
- CA/PA 编辑器定义：`tracks/t21d_ca_pa/out/REPORT.md`
- 数据库记录级解码 + person UID 样本（`701095` = Błaszczykowski）：`tracks/t17_db2700_records/out/db2700_decoded_samples.json`
- `game_plugin.dll` 静态剖析工具：`scripts/t21_plugin_internals.py`（`load_image/runtime_functions/scan_strings/disasm`）
- 编辑器阶段的现场笔记（属性名表布局等）：`runtime/NOTES_ORCH.md`
- 全量结论：`reports/FM27_GAME_MASTER_REPORT.md`

## 5. 交付物（硬性）
1. `scripts/<前缀>_*.py`，必须有 `--selftest`：从**活进程**现场重推导并断言具体数值，RC=0。
2. `tracks/<目录>/out/REPORT.md`：中文，每条结论带**地址 / 偏移 / 计数 / 证据片段**；区分「已证实」与「⚠推测」。
3. `tracks/<目录>/out/DONE.md`：5–15 行。
4. 中间产物 `tracks/<目录>/out/*.json`。
5. 结尾打印 `[DONE] task=<X> rc=<0|1>`。

## 6. 风格
- 大胆写代码，少做冗余设计，少写无谓测试。一次扫 4 GB 约 2–4 秒，放心扫。
- **先落盘再优化**：每拿到一个结论就写进 JSON，不要攒到最后。
- 宁可写「未定位」，不要编造。
