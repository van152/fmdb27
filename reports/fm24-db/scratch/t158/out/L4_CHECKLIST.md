# L4_CHECKLIST — FM24 真机加载验证预备包（L4=0 预备态）

> **状态声明**：当前为 **L4=0 预备态**。本脚本未启动游戏/编辑器进程，亦未在真机上加载过
> 任何补丁文件。L4 真机加载验收需用户按下列步骤在 FM24 真机 / FM24 Editor 上执行完毕、
> 并附加证据（照片/视频/日志）后方可标记 L4=1。

生成时间：2026-11-24T18:19:55  |  产出目录：`<fm24-db>\scratch\t158\out`  |  暂存目录：`<fm24-db>\scratch\t158\out\l4_staging`

## 1. 产物清单（均位于 `l4_staging/，**未** 改动原游戏目录或 scratch/data）

| 文件 | 大小(B) | SHA-256 | 来源 |
|---|---:|---|---|
| `server_db.dat` | 57,726,522 | `ca45190aded65f59...` | t140 build_patched |
| `client_db.dat` | 13,233,246 | `a8b627732f1d6574...` | t140 build_patched |
| `pl_hist_index.dat` | 3,081,975 | `e73770ff8cde6e1a...` | t155 apply_surgery (pl archive dt modified; index/id verbatim) |
| `pl_hist_id.dat` | 4,124,656 | `54eb80c37a704dc1...` | t155 apply_surgery (pl archive dt modified; index/id verbatim) |
| `pl_hist_dt.dat` | 65,321,277 | `8aedffe5769f81be...` | t155 apply_surgery (pl archive dt modified; index/id verbatim) |

## 2. UI 核对锚点对照表（原值 -> 改后值，肉眼可辨）

| 锚点 | 定位 | 字段 | 原值 | 改后值 | UI 核对点 |
|---|---|---|---|---|---|
| A1 | server_db.dat / table 3 CLUB row 0 | club long name (CLUB_HEAD first UTF-8 string) | `Klubi i Futbollit Albpetrol Patos` | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | 俱乐部档案 / 编辑器俱乐部记录：显示长名称尾缀 [T140-PATCHED] |
| A2 | server_db.dat / table 21 STADIUM row 0 | Scas 体育场容量级 (u32) | `11464` | `22464` | 体育场容量显示：11464 -> 22464 |
| A3 | pl_hist_dt.dat / Lionel Messi uid 7458500 2011-12 | goals (dt 字节偏移 +6) | `50` | `99` | 球员生涯历史：2011-12 赛季进球 50 -> 99 |
| A4 | server_db.dat / table 45 STARTING_RECORD row 0 | record name (u32 namelen + UTF-8) | `Markelian Xhai` | `M. Xhai` | 初始纪录数据库：Markelian Xhai -> M. Xhai |
| A5 | non_pl_hist_dt.dat / Pep Guardiola uid 1120 Barca 2008 | flag_a (dt 字节偏移 +18) | `0` | `1` | 非球员/教练履历标志位：0 -> 1 |

## 3. L3 预检结论（可在产出目录的 l4_prep_manifest.json 中完整复核）

- 容器校验 server_db.dat：通过
- 容器校验 client_db.dat：通过
- 容器校验 pl_hist_*：通过
- 纯 Python 全表无损回读（原盘）：79/79 表 SHA-256 一致
- SHA-256 差异清单：仅预期的 3 处文件变更（server/client_db.dat、pl_hist_dt.dat；pl_hist_index/id 逐字节拷贝）
- 字节偏移对照：变长改名导致后续成员偏移平移（server +15 B，client +15 B；STARTING_RECORD -7 B），其余成员不动
- L3 预检总体：全部通过

## 4. 真机启动与加载测试步骤（用户手动执行）

### 前提
1. 已安装 FM24 真机与 FM24 Editor；游戏目录（Z:\ 示例）可读。
2. **在测试前手动备份** 将被替换的文件：`server_db.dat`、`client_db.dat`、`pl_hist_index.dat`、`pl_hist_id.dat`、`pl_hist_dt.dat`（游戏目录 `data/database/db/2430/2430_fm/` 与历史档案目录；路径视安装而定）。
3. 本脚本 **只写 `scratch/t158/out`**，不会启动游戏，也不会修改 `Z:\`、`scratch/data`、`reports/`。

### 执行步骤
1. 将 `l4_staging/` 下的 5 个文件拷贝到 FM24 游戏目录对应位置，覆盖原文件（或放入独立测试库）。
2. 启动 FM24 真机，新建或载入一个存档。
3. 进入俱乐部档案，找到锚点 A1 的俱乐部：长名称应显示尾缀 `[T140-PATCHED]`。
4. 进入体育场信息，锚点 A2：容量应显示 22464（原 11464）。
5. 进入初始纪录数据库，锚点 A4：记录名应显示 `M. Xhai`（原 `Markelian Xhai`）。
6. 打开球员生涯历史，锚点 A3：梅西 (uid 7458500) 2011-12 赛季进球应显示 99（原 50）。
7. 启动 FM24 Editor，加载数据库，核对非球员履历标志 A5：瓜迪奥拉 (uid 1120) Barca 2008 执教 spell 的 flag_a 应为 1（原 0）。

### 核对打勾表（逐项填写）

| 锚点 | 预期值 | 真机观察值 | 编辑器观察值 | 通过(Y/N) | 备注 |
|---|---|---|---|---|---|
| A1 | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | | | | |
| A2 | `22464` | | | | |
| A3 | `99` | | | | |
| A4 | `M. Xhai` | | | | |
| A5 | `1` | | | | |

## 5. 一键回滚方案

1. 退出 FM24 / FM24 Editor（确保进程已结束，文件未被占用）。
2. 以第 4 条“前提”中的备份恢复 `server_db.dat`、`client_db.dat`、`pl_hist_index.dat`、`pl_hist_id.dat`、`pl_hist_dt.dat` 到原位置。
3. 如无备份，可从 `scratch/data`（旧证据快照/原始输入，只读）重新拷贝原文件覆盖。
4. 再次启动游戏/编辑器，确认锚点恢复为原值（A1 无尾缀、A2 11464、A3 50、A4 `Markelian Xhai`、A5 0），即回滚成功。

## 6. 签字与 L4 状态

- 本次预备包：`L4 = 0`（预备态，未真机验证）。
- 真机测试完成并附证据后，方可在项目台账中标记 `L4 = 1`。
- 测试人员：________________  日期：________________  结果：________________

---
相关报告：`REPORT.md`（本次构建叙事）、`l4_prep_manifest.json`（机读清单与预检结果）。

