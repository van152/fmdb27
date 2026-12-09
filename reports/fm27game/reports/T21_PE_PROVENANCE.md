# T21 PE 来源与版本核对（只读）

## 范围与方法

仅对当前两份 `game_plugin.dll` 读取 SHA-256、PE 头、节表与 PE 数据目录（导出、导入、异常）；未加载或执行文件，未分析保护层。另核对 T16 留存报告/JSON 中的旧样本记录。当前 DLL 路径均只读。

## 当前文件身份

| 路径 | 大小 | SHA-256 |
|---|---:|---|
| `<steam-lib>\steamapps\common\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` | 406,938,072 B | `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee` |
| `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` | 406,938,072 B | `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee` |

两份文件 SHA-256 相同，故可确认其字节内容相同。两者 PE 头一致：`e_lfanew=0x80`、`Machine=0x8664`、PE32+ (`0x20B`)、13 节、`ImageBase=0x180000000`、`SizeOfImage=0x1849A000`、入口 RVA `0x0FA8EF00`。

## 目录与节表交叉核对

当前两份文件的数据目录值相同：

| 目录 | RVA | 大小 | 静态结构核对 |
|---|---:|---:|---|
| Export | `0x18171040` | `0x4A88` | `NumberOfFunctions=284`、`NumberOfNames=284` |
| Import | `0x1816E870` | `0x3C0` | 47 个 DLL 导入描述符；前列含 `MSVCP140.dll`、`KERNEL32.dll`、`WINMM.dll`、`steam_api64.dll`、`ADVAPI32.dll`、`ntdll.dll` |
| Exception | `0x18176000` | `0x1A8710` | 大小可被 12 整除，得到 144,876 个 12-byte 记录 |

当前节表包含 `.xtext`（RVA `0x1000`，raw size 79,908,864）、`.text`（RVA `0x04C36000`，12,263,424）、`.tls$`（RVA `0x05AEB000`，308,760,064）及 `.xcode`（RVA `0x18176000`，1,738,752）。异常目录 RVA 与 `.xcode` 起始 RVA 相同；这里只记录 PE 目录与节表的结构对应，不据此推断保护机制。

## 与 T16 留存旧样本的区别

T16 报告 `tracks/t16_game_plugin_pe/out/REPORT.md` 与 `pe_survey.json` 记录的对象路径是 `<game-root>\Football Manager 27 v27.0.1\...\game_plugin.dll`：文件大小 **398,661,632 B**、PE 时间戳 `1793635748`（报告记为 2026-11-02 UTC）、13 节、`SizeOfImage=0x17CB9000`。T16 当时另存了 `facade_rva1D0000_1F4000.bin`（147,456 B）等派生数据；未发现/未读取那份旧完整 DLL，因此本报告**没有旧 DLL 的 SHA-256**，也没有对 T16 旧文件重新解析其目录。

因此，T16 与本次当前文件的体积、时间戳、节布局和导出记录属于不同的 PE 版本记录；不能把 T16 的 282 个导出名或 `.ecode` 节信息直接当作当前版本特征。当前两份同名文件之间的相同 SHA-256 是强字节同一性证据；旧样本的差异目前由 T16 既有报告/JSON 支持，而非本次旧文件复验。

## 熵证据的边界

T16 旧版报告列出旧样本 `.ecode` 熵约 6.67，且旧报告曾据节权限、熵和序言密度作其版本的判读。T21 当前版本的 `tracks/t21_plugin_blackbox/out/REPORT.md` 记录 `.xcode` 的熵为 7.2334（13 节中最高），并核对该节起始处为异常目录。熵只描述字节分布，不单独证明加密、未加密、可执行语义或保护状态；不同 PE 版本的节名/布局不能混用。当前版本的结构性结论应以当前文件的 PE 头、节/目录与 T21 静态解码证据为准，不从熵值单独外推保护层结论。

## 复核与边界

当前 SHA-256、头字段、目录 RVA/大小、导出计数及异常记录数由对两份当前文件的只读字节读取计算；T16 旧版数值引用其已存档报告/JSON，旧完整 DLL 不存在于本次可核对样本中。未分析保护逻辑，也未运行游戏或加载 DLL。

可在 PowerShell 独立复核样本身份：

```powershell
$roots = '<steam-lib>\steamapps\common\Football Manager 27', '<game-root>\Football Manager 27'
$roots | ForEach-Object { Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $_ 'fm_Data\Plugins\x86_64\game_plugin.dll') }
```