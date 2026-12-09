# T22E 运行时加载链报告（editor.exe PID 21340）

## 1. 扫描概述（第 1 步，活进程内存 ASCII 路径串）
- 目标进程：editor.exe PID 21340，已加载 `Football Manager 27 27.0.0+0 (2700_fm)`
- 扫描 needles：.dat, .fmf, 2700_fm, shared/data/database, Sports Interactive, Editor 27
- 去重后完整路径串数：57
- 磁盘上确实存在的路径数：43
- 其中以 .dat/.fmf 结尾且存在的数：23

### 按 referenced_by 分布
- private: 50
- combase.dll: 2
- ntdll.dll: 2
- clbcatq.dll: 1
- CRYPT32.dll: 1
- KERNELBASE.dll: 1

## 2. 第 2 步 Process Monitor 复核（未执行）
procmon (<work-root>\tools\procmon\Procmon64.exe) 需管理员权限；本环境未取得管理员，已跳过。改以第 1 步活进程内存扫描结果作为加载链证据，未卡死。

## 3. 第 3 步“另存为”落盘样本（未执行）
未执行“另存为”UI 自动化：(1) 红线禁止扰动 PID 21340 UI 状态，未发送任何按键；(2) 启动第二个 editor 实例可能触发 EOSSDK 联网/登录，任务书要求不触发；(3) 容器内无可交互前台桌面，SendInput/PostMessage 不可靠。 只读枚举确认主窗口存在（类 sigueapp、标题 Editor 27、PID 21340），未对其发送任何消息。

## 4. 第 4 步 `.fm` 存档格式
内存/日志中未发现编辑器产出 `.fm` 玩家存档的写路径或扩展名注册。 结论：编辑器不产出 .fm 玩家存档，需要游戏进程（当前因加载器问题无法启动）。

## 5. 磁盘差分结论
- 未产出落盘样本，故无逐字节差分；见第 3 步说明。

## 6. 部分样本（存在于磁盘的 .dat/.fmf，前 30 条）
- C:\ProgramData\SogouInput\ShiplyUpdate\large_model_autorun_1\1.0.0.1\configs.dat  (addr=0x3a988508, ref=private, size=152, needle=.dat)
- C:\ProgramData\SogouInput\rarecc\rarecc.dat  (addr=0x9e0467c0, ref=private, size=80, needle=.dat)
- <home>\AppData\LocalLow\SogouPY.users\00000001\user.dat  (addr=0x385b4388, ref=private, size=736, needle=.dat)
- <home>\AppData\LocalLow\SogouPY.users\acc.dat  (addr=0x385b4170, ref=private, size=224, needle=.dat)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/basic comps.fmf  (addr=0x20589050, ref=private, size=96615, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/configs.fmf  (addr=0x20585f90, ref=private, size=292, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/format.fmf  (addr=0x20585ff0, ref=private, size=373106, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/menus.fmf  (addr=0x207cd9a0, ref=private, size=799, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/panels.fmf  (addr=0x20589170, ref=private, size=33548, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/settings.fmf  (addr=0x3109970, ref=private, size=1195, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/shortcuts.fmf  (addr=0x205890b0, ref=private, size=1312, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/data/skins.fmf  (addr=0x2712ff0, ref=private, size=6745, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/database/db/2700/2700_fm/lang_db.dat  (addr=0x81f41174, ref=private, size=90962133, needle=.dat)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/database/resources.fmf  (addr=0x31d7860, ref=private, size=4607, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/editor.fmf  (addr=0x3109670, ref=private, size=204864, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/fmgameextras.fmf  (addr=0x3109910, ref=private, size=6045, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/shared/fonts.fmf  (addr=0x205892f0, ref=private, size=57878896, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/shared/languages.fmf  (addr=0x31debe0, ref=private, size=25479088, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/shared/tables.fmf  (addr=0x3109850, ref=private, size=1040, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/sigraphics-pc.fmf  (addr=0x31095b0, ref=private, size=7699632, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/sigraphics.fmf  (addr=0x3109550, ref=private, size=1082518, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/simatchshared.fmf  (addr=0x3109730, ref=private, size=12044, needle=.fmf)
- <game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/sitoolkit.fmf  (addr=0x31093d0, ref=private, size=10688786, needle=.fmf)

> 已证实：来自活进程内存的路径串；⚠推测：referenced_by 仅按命中地址所在模块/区域归类。