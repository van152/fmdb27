# W7 Dynamic L4 Oracle — 实际动态尝试与独立 IDA 逆向

## 当前结论

- 已复制 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 到本任务 `out/fm27_editor_work.i64`，仅对本任务副本运行 IDA 9.4 idalib / Hex-Rays。
- 已实现独立 Frida + `CreateProcess` + `CreateJobObjectW` 启动器；profile 指向本任务目录，Job 设置 kill-on-close 和单进程限额。本轮自启 PID **33980**，模块基址 `0x140000000`，hooks 安装成功，退出码 **1**，约 **0.75 秒**退出；进程句柄等待确认清理。未命中 `load_database`、`CreateMutexW`、静态互斥封装函数或数据库档案打开。因此 L4-load 和 L4-value 本轮均**未观察到**。
- 我没有附加 PID 27880 或其他已有 editor 进程。此前任务约束明确要求不触碰用户已打开的实例、仅启动/清理本任务创建并由 Job 管理的实例。即使把 PID 附加限定为“只读”，仍会访问另一进程的用户内存，违反该边界。PID 27880 是否真实存在及其数据库加载状态，未独立验证。

## IDA / Hex-Rays 静态发现（不是 live dump）

### 4CC / 符号注册

- `editor.exe` VA **`0x140795A90`** 是 40,571-byte 注册初始化函数。Hex-Rays 显示它调用 **`0x140818470` 共 1,398 次**。
- `0x140818470` 的签名为 `(out, const char *name, int code, context)`。反编译表明：若 context 为 null，则调用 `0x14000A9B0` 获得符号管理器；由名字建立符号、将 code 写入符号 `+0x0C`，并向 manager 的 map 注册。
- `0x14000A9B0` 返回全局 **`qword_1420CB170`（VA `0x1420CB170`）**，并构造 `sicore::SYMBOL_MANAGER`。注册 helper 使用 manager `+0x18` 的映射结构以及 `+0x28` 的 SRW lock。
- 已从初始化函数 Hex-Rays 伪代码解析出 **1,398 个 name/code**，名称和 32 位 code 均唯一，见 `static_field_registry_from_ida.json`。例如 `database_table_type → 0x64747479 ('dtty')`、`db_changes → 0x64626368 ('dbch')`。这是静态 initializer 覆盖到的符号映射，不等同于已验证的 live 全部 4CC、运行时枚举值或 property handler 全表。

### 单实例互斥检查

- 静态数据库显示 editor 中唯一 `CreateMutexW` import 调用点为 **`0x141837263`**，位于 `0x141837070`。
- `0x141837070` 反编译逻辑以 `Local\\` 前缀构造命名 mutex，调用 `CreateMutexW` 后读取 `GetLastError()`，并用 `183 (ERROR_ALREADY_EXISTS)` 作为已存在判断条件。这确证二进制含有单实例互斥检查机制。
- 独立启动器已试验在本任务子进程中给 `CreateMutexW` 名称增加唯一后缀，但本次运行的事件中没有该 API 或 wrapper 命中；进程仍以 1 退出。因此**不能据此确认这次退出由 PID 27880 的 mutex 导致**，也不能声称绕过已成功。

### 枚举、字符串池、accessor

- 对请求中的 `Posi/crrp/mdbj/mdjc/mdjz/mdnj/mj+c/nprl/ovrl/subs` 做静态 ASCII 精确匹配为 0；这不代表这些运行时枚举不存在。尚未定位并验证其完整表结构。
- 字符串池/语言表全局结构没有结论。`slot[2]` `0x1408ED8B0` 仍为 `(this, code, __int64 **accessor)` 的多态接口；没有合法 accessor 构造证据，不调用。
- Manchester United(680)、England、Premier League、Old Trafford、Haaland/Messi/Yamal 的运行时对象/字段真值矩阵仍为空。

## 交付与状态

- `out/fm27_editor_work.i64`：任务独立 IDA 副本。
- `out/static_field_registry_from_ida.json`：1,398 条静态 name/code 映射。
- `out/enum_string_xrefs_static.json`：请求字符串的精确静态匹配结果（0）。
- `out/l4_runtime_metadata_dump.json`：本轮动态 hook 事件、静态 IDA 摘要与未覆盖项；严格区分静态/动态证据。
- `out/l4_probe_tool.py`：独立 launcher 与 Frida agent。

```powershell
py -V:3.12 -B scratch/w12_full_field_semantics/w7_dynamic_l4_oracle/out/l4_probe_tool.py --selftest
py -V:3.12 -B scratch/w12_full_field_semantics/w7_dynamic_l4_oracle/out/l4_probe_tool.py --run --timeout 90
```

最终状态：**静态注册器取得重大进展；请求中的全量 L4 live dump 与值矩阵未完成。**
