# b56 CUA 交接

## 基线（2026-11-17 13:42 +08:00）

CUA 实际连接成功，窗口 724506：Editor 2024，PID 7652，程序 `<steam-lib>\steamapps\common\Football Manager 2024 Editor\editor.exe`，文件版本 24.4.1+2064704。画面为 Database / Agreements，6 records found；当前载入文件与未保存状态未知，尚未执行任何改变会话的操作。CUA 返回截图供现场观察；工具未提供截图落盘接口，当前没有声称截图已存盘。按进程名 editor/fm/fm24 查询未看到游戏进程，不排除其他进程名。

只读检查：File → Details 中描述、作者、数据库版本均空，DATABASE CHANGES 无行；Rules 菜单 Test Rules / Remove Rules 灰色；File 菜单 Save Editor Data 灰色、Save Editor Data As 可用。以上提示内容可能为空，但没有可靠的未保存状态指示，不能排除其他工作。故不关闭、不重置、不点放弃、不导入；已在总线请求协调者确认会话归属。CUA 图像仅内联返回，本工具没有截图落盘接口；未伪称留存截图。

只读 SHA-256 核对成功：候选 `<work-root>\fm24\reports\editor_gen\invitation_v2\世界0.3.6-invitation-v2.xml` 为 `9307732f92efd50db26cc600fa3ec81dddc9c26e9ed9c5a8d49b62365232f17d`；审计源 `<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.6-fixed.xml` 为 `638e0eae8029375f30609973ab6c6a69b235694b1ce45f5849206308dad18490`，均与审计一致，未导入。Editor exe SHA-256 `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`。

## 13:48 保全当前会话

依据协调指令，CUA File → Save Editor Data As，逐级导航到 `<work-root>\fm24_worktree\b56\scratch\b56_cua`，标题 `b56-preexisting-20261117-1346`，仅本地保存；官方弹窗原文 `Editor data saved`。产物 `scratch/b56_cua/b56-preexisting-20261117-1346.fmf`，15137 bytes，SHA-256 `672bcf42fa99c439b36ad8a553111c2f7e97f8cf8de929448e3ecc29a5226765`。这是保全当时编辑器状态，不证明内容非空或赛事可用。截图由 CUA 内联返回，协调者表示会话 JSONL 可提取。

## 13:49–13:52 空白基线

先用官方 Export 输出 375 字节 `scratch/b56_cua/b56-baseline-official-1349.xml`（SHA-256 `1926c94bbf83636b0364d72f989253b3dd9e1d119c84093c1042cbd95d63860e`；空 db_changes、无赛事规则），再 Import 该 XML：无报错弹窗，Details 显示版本 2430/2430。Save As 得 `scratch/b56_cua/b56-baseline-import-1350.fmf`，SHA-256 `0a55c5a2fda5c03138105c400f225758882e65e421fa79d6112e82bdd4bc3e5d`，弹窗 `Editor data saved`。随后通过 Load Editor Data 重新选择该 FMF（没有另行关闭文件或应用），无错误弹窗；再 Export 到 `scratch/b56_cua/b56-baseline-import-1350.xml`，SHA-256 `c9faaf62a36ebf345fab5ab47430684718e6e9e500d5396420c9d5389d8ef01d`，弹窗 `Editor data saved`。`diff -u` 退出 1：XSvC 1→2，新增空 files、description、author、EDvb=1、EDfb；db_changes 仍空。这只验证无规则空档的界面链，不能证明非空档案/游戏有效；没有独立关闭后重新打开的证据。

## 13:53–13:57 国际邀请 v2，官方 Editor（非游戏）

候选复制 `scratch/b56_cua/b56-invitation-v2-input-1352.xml`，SHA-256 `9307732f92efd50db26cc600fa3ec81dddc9c26e9ed9c5a8d49b62365232f17d`，与原件一致。Import 后显示 Database Changes (10997)、Advanced Rules 14 items、China PR、右上角 Not Verified，无导入报错。Save As 得 `scratch/b56_cua/b56-invitation-v2-official-1353.fmf`，119829 bytes，SHA-256 `4f8f9a0cbf252a13405acc38ffaaf640a8f301df050ae0b7ffd2f8f80f9bbf2c`。官方弹窗全文：`Editor data saved`；`No division levels have been verified in these rules - test the rules before saving to allow the use of these rules in the game`。

Rules → Test Rules → All，进度显示 Running Competitions，13:55:53 结束时右上角 `3/3 Division Levels Verified`，无错误弹窗；这是此次官方编辑器对三个联赛级别的验证结果，不等于国际邀请赛事已在游戏中生成赛程。无 hook。之后 Save As 全新文件 `scratch/b56_cua/b56-invitation-v2-verified-1356.fmf`，119856 bytes，SHA-256 `31f0b61269ea7d08b63adac8425d7f56941dbb6641450876ddd9bfcaa4b3dad9`，弹窗 `Editor data saved`，无先前未验证警告；随后 Export `scratch/b56_cua/b56-invitation-v2-verified-1356.xml`，SHA-256 `a0f78794683ff3e2a6f0a88a06c61816c88e82de5d0844fec383676722d2bacb`。该导出是在保存后、尚未重载 FMF 时完成；重载仍待验证。

13:58 尝试重新载入：当前规则加载时 File → Load Editor Data 灰色；File → Load Database 弹窗全文 `Are you sure you wish to load the database again and lose all unsaved changes?`。尽管刚另存并导出，遵照不得选择放弃的指令点 No，没有重置。已向协调者询问不触发丢弃的独立重载办法。游戏测试无安全新档入口，未执行；用户此前游戏出现赛事的反馈不属于本轮亲测。

## 14:00–14:04 已保存副本独立重载

13:59 协调者确认当前为已另存、无后续新改动的 scratch 测试会话，可对通用重载提示选择 Yes；不适用于未知用户工作。14:01 选择 Yes，选择官方 `24.3.0 Update` 数据库（版本 24.3.0，Sports Interactive），数据库加载后，File → Load Editor Data 载入 `b56-invitation-v2-verified-1356.fmf`（重载前后 SHA-256 均 `31f0b61269ea7d08b63adac8425d7f56941dbb6641450876ddd9bfcaa4b3dad9`）。重新载入后显示 `3/3 Division Levels Verified`、Database Changes (10997)、14 items。Export 到新文件 `scratch/b56_cua/b56-invitation-v2-reopened-1403.xml`，弹窗 `Editor data saved`，SHA-256 `a0f78794683ff3e2a6f0a88a06c61816c88e82de5d0844fec383676722d2bacb`；与重载前导出 `b56-invitation-v2-verified-1356.xml` 按 `cmp -s` 字节相同，退出码 0。限于编辑器当前数据库及文件，不证明游戏中的赛事或赛程。

## 14:06–14:08 单变量官方 oracle

重新加载官方 24.3.0 Update 数据库，Database → Agreements → European Union（GUI Unique ID 1），GUI 原 Short Name `EU`，仅将 Short Name 改为 `B56EU` 并 Tab；GUI 显示 `Database Changes (1)` 和 `1 Unsaved Change`。Save As `scratch/b56_cua/b56-oracle-eu-shortname-1407.fmf`，SHA-256 `f843cc7c6e59c8bf1d5925ca32f7fad699868fabf59a36b02100945b90977f5a`，GUI `Editor data saved`；Export `scratch/b56_cua/b56-oracle-eu-shortname-1407.xml`，SHA-256 `f9705c57b1fb857bf06fc5146be1e2614f3cc39c0d43772c3db76a4fd7ae72d0`。XML 一个 db_changes record：database_table_type=56、db_unique_id=4294967297、property=1095201646、odvl=`EU`、new_value=`B56EU`，is_client_field=true、is_language_field=true。此样本仅研究序列化、并非用户 mod，未测试游戏；已通知 b58。14:10–14:12 保存后再次加载 24.3.0 数据库，再载入该独立 FMF，GUI 仍显示 Database Changes (1)，打开 European Union 后 Short Name 仍为 `B56EU`，无错误弹窗；这验证了该单字段在该次 Editor 重载后保留。

## 14:23–14:26 b60 hook 准备与输出路径阻塞

协调者确认 b60 READY；先保留已保存的 EU oracle 会话、重载官方 24.3.0 数据库，再载入 `b56-invitation-v2-verified-1356.fmf`，界面 10997 变更、3/3 Verified。b60 CLI `--help` 退出 0；`--check` 显示 PASS、退出 0。共享锁不存在。按约定写本通道 grant `<work-root>\fm24\scratch\dispatch_20261117\b56\grants\b56-grant-b60-1426.json`，PID 7652，仅单次 Test Rules All；启动现成 CLI，指定输出本树新目录 `scratch/b56_cua/b60_run_1426`。

CLI 实际 stderr：`error: --out must stay inside the b60 worktree: <work-root>\fm24_worktree\b56\scratch\b56_cua\b60_run_1426`。没有输出目录、锁或 ready，未点 Test Rules，未观测到附加；后台启动器退出码未捕获。14:27 协调者提出由 b56 启动工具写 b60 树的例外，但当前用户直接续令仍明确“不写主树或其他工作树”；因此不由本通道启动会写 b60 树的 CLI。14:29 已请求协调者让 b60 所属通道在新 grant 下执行，或将工具输出和 release 改为 b56 自有路径。14:31 用户续令明确允许所需现成工具写所属目录；实际发现协调者已启动 b60 `run_001`，不重复启动。共享锁 owner 为 b60、目标 PID 7652、observer PID 16924、acquired 14:30:37；`observer.log` 仅有 `attaching pid=7652`，`events.jsonl` 零字节，尚无 ready/summary/release。14:32 `Get-Process -Id 7652,16924` 仅返回 Editor，Editor Responding=True；进程命令行查询未见 b60 观测器。无法确认是否附加及清理完成，未点规则测试、未手动移锁。已发 `b56/requests/20261117-b60-attach-no-ready.json` 请协调者诊断并安全 release；b61 v2/v3 READY 均须等待 b60 release、锁消失，不得抢占。14:31 协调者报告此次 b60 原生进程 abort、退出码 127，错误 `Unable to locate the ntdll loader TLS routines`；这属于协调者记录的工具失败，不是 b56 自行捕获的退出码。14:32:22 总线 `b60/release.json` 标记 released=true、detached=null、hook_was_ready=false、native_abort=true；14:34 已确认锁不在。14:34 CUA 只读截图确认 Editor 仍显示已保存的 `b56-invitation-v2-verified-1356`、10997 变更及 3/3 Verified。协调者指令明确暂不重试 b60、也不启动 b61 Frida attach；没有 hook 捕获或新规则测试。游戏测试仍无安全入口。
