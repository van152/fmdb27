# 逆向工具柜（2026-11-15 装备）

全部工具限定用于本工作区的静态/隔离分析。**注意：下载安装 ≠ 挂真机授权**——x64dbg/Frida/Procmon 对游戏或编辑器进程的动态分析，仍需用户明确批准（现行纪律：不启动游戏）。

## 已安装

| 工具 | 版本 | 位置 | 状态 |
|---|---|---|---|
| IDA Professional | 9.4（已有） | `<ida-root> Professional 9.4` | 主力；idalib 无头模式，入口 `scripts/ida_focus.py`（b23 已扩 `--db/--pe`） |
| Unicorn | 2.1.4 | pip（系统 Python 3.12） | ✅ 冒烟通过：模拟 AFE LCG 步进（0x5851F42D4C957F2D），模拟值=纯算值 |
| Frida | 17.26.3 + frida-tools 14.13.1 | pip | 已装未用；挂真机待授权 |
| x64dbg | 2026.05.27 snapshot | `<work-root>\tools\x64dbg\` | 已装未用；挂真机待授权 |
| Procmon | Sysinternals | `<work-root>\tools\procmon\` | 已装未用；文件 IO 观测待授权 |
| Ghidra | 12.2 PUBLIC | `<work-root>\tools\ghidra\ghidra_12.2_PUBLIC\` | 已装未用；Hex-Rays 交叉验证/备胎 |
| Temurin JDK | 21.0.13+9 | `<work-root>\tools\jdk21\jdk-21.0.13+9\` | ✅ `java -version` 通过；Ghidra 依赖（`JAVA_HOME` 指向此目录） |
| capstone | 5.0.7 | pip | 静态反汇编（112 条 .edt 命令表即其战果） |
| pefile | 2024.8.26 | pip | PE 结构解析 |
| zstandard | 0.25.0 | `<work-root>\tools\python\`（工作区专用） | DBC/存档/历史库全在用 |

## 用法速记

```powershell
# Unicorn（模拟执行，不启动游戏）—— 已验证的最小模式见本文件底部示例
python -I <脚本>   # 从 exe 抠函数：pefile 定位 VA→读文件节→unicorn 映射→喂参数→读返回

# Ghidra headless（Java 用工作区 JDK）
$env:JAVA_HOME='<work-root>\tools\jdk21\jdk-21.0.13+9'
& <work-root>\tools\ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat <项目目录> <项目名> -import <exe> -postScript <脚本>

# 动态（待授权）
<work-root>\tools\x64dbg\release\x64dbg.exe  # 只读挂调试器；存档先备份
python -I -m frida_tools.ps --help       # Frida attach
<work-root>\tools\procmon\Procmon64.exe      # 文件 IO 观测
```

## Unicorn 冒烟示例（已验证）

模拟 AFE 写侧 LCG 一步：`state = state * 0x5851F42D4C957F2D + 1`（AFE_FORMAT.md 记录的乘数），
机器码 `movabs rax,imm64; imul rax,rsi; add rax,1; mov rdi,rax`，输入 12345 → 输出 578673459679314182，与纯算一致。

## 磁盘

`tools/_staging/` 里的安装 zip（ghidra 570MB + jdk 205MB + x64dbg 31MB + procmon 3MB）解压完成后可删，可回收约 810MB。

## 安装已知问题

- pip 提示 `cua-sandbox` 需要 protobuf==6.33.6 而本次装了 5.29.6（frida 依赖）——与本工作区无关，未处理。
- `ida/editor.i64` 持续 rc=4 无法打开（多轮确认）；editor 侧一律用 `ida_focus.py --pe input/editor.exe` 临时加载路线。
