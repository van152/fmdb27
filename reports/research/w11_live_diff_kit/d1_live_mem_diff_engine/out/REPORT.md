# FM27 Live Diff 离线测试与上手手册

## 当前状态

- 工具：`fm27_live_diff.py`
- 自动化测试：`test_fm27_live_diff.py`
- 测试结果：**4/4 PASS**（2026-12-02）
- 测试范围：使用真实 O1 SQLite 中 10 个不同 UID 的 69B 指纹、真实 M5/M8 SQLite 的 `.?AVACTUAL_PLAYER@db@@` vtable RVA；以合成私有内存缓冲模拟进程，验证 FM 与 Editor 的 locate/vtable、快照、单快照 diff、10 人 multi-snap/multi-diff、watch-step 及 UID 校验。没有启动游戏、Editor 或调试器。

## 离线测试（不启动游戏）

从项目根目录运行：

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\test_fm27_live_diff.py
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py --selftest
```

第一条会读取 O1/M5/M8 数据库，并在测试脚本所在目录创建、清理临时合成快照。预期输出 `Ran 4 tests ... OK`。第二条只测试离线原语。

## 明天实机操作流程

以下假设从项目根目录执行；先在 FM 中载入存档，并找到准备跟踪的球员。`UID` 必须是 O1/数据库中的整数 UID。

### 1. 开始前检查

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py --help
```

确保目标程序已运行。只运行一个同名目标进程，以免工具按进程名选到非预期实例。工具不会启动或附加调试器；进程句柄仅申请 `PROCESS_QUERY_INFORMATION | PROCESS_VM_READ`，不含写权限。

### 2. 单球员定位

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py locate --proc fm.exe --uid 123456
```

Editor 改用 `--proc editor.exe`。检查 `match_count`、`fingerprint`、地址和 `vftables_preceding_0x400`。没有唯一精确 69B 命中，或没有 vtable 结果时，不要把候选地址当成已验证的 C++ 对象起始地址。

### 3. 单球员前后快照与差分

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py snap --proc fm.exe --uid 123456 --label before --window 65536 --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\player_before.json
```

在游戏中执行待观察操作（例如推进训练时间），再保存后快照：

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py snap --proc fm.exe --uid 123456 --label after --window 65536 --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\player_after.json
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py diff scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\player_before.json scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\player_after.json
```

每个 JSON 旁边有同名 `.bin`，包含时间戳、基址、大小和 SHA-256。快照范围是锚点地址前后各 `--window` 字节（默认 64 KiB）。

### 4. 一次跟踪 10–50 名球员

UID 支持空格分隔或逗号分隔。下面给出 10 人示例；换成要跟踪的 UID：

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py multi-snap --proc fm.exe --uids 101 102 103 104 105 106 107 108 109 110 --label before --window 65536 --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\team_before
```

推进训练时间后，使用相同 UID、不同目录和标签拍第二次：

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py multi-snap --proc fm.exe --uids 101 102 103 104 105 106 107 108 109 110 --label after --window 65536 --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\team_after
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py multi-diff scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\team_before\manifest_before.json scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\team_after\manifest_after.json --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\team_week1
```

结果为 `team_week1.json` 和 UTF-8-BOM 的 `team_week1.csv`，每个变化字节有 UID、绝对/相对偏移、旧新字节及对齐的数值视图。若 UID 指纹不唯一，multi-snap 会拒绝生成整批快照；若前后快照地址范围变化，multi-diff 会拒绝错误对齐。

### 5. 连续观察或反查父对象

```bat
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py watch --proc fm.exe --uid 123456 --interval 0.5 --window 65536
py -V:3.12 -B scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py parents --proc fm.exe --address 0x12345678 --depth 2 --output scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\parents.json
```

`watch` 用 Ctrl+C 停止。`parents` 的地址用十六进制；`--depth` 范围 1–5，默认 2。

## 结果解释与限制

- 69B 指纹命中是数据库字节序列锚点；它本身不证明就是对象首地址。vtable 搜索和父对象搜索是附近指针/类名候选，应结合反汇编、重复观察和其他证据确认。
- 多人快照要求各 UID 的精确指纹在目标私有可读堆中恰好唯一。相同指纹、未加载对象或区域不可读时会失败，而不是猜测。
- multi-diff 比较绝对地址一致的内存窗口。对象重分配、进程重启或内存布局变化时应重新定位；工具会拒绝不一致的基址。
- i16/u16/i32/u32/f32/f64 是同一变化位置上的候选解释，不等同于字段语义。已知 15 位置/54 属性标签只相对 69B 锚点标注；CA/PA 内存偏移仍未知，不作伪标注。
- `parents` 是对私有可读内存中精确指针值的反查，只能找到完整地址指针，可能漏掉带偏移指针；类名通过父指针字段前 0x400 字节内已知模块 vtable 的候选匹配推断，并非完整对象图证明。
- 若打开权限被拒绝，不要提升权限去绕过安全策略；先确认目标程序与当前用户完整性级别，并遵守本机授权边界。
