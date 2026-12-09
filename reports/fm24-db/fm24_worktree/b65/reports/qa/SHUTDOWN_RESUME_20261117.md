# 停机恢复记录（2026-11-17 11:10 用户关机）

> 用户指令：让几个 AI 先停下来，需要关机。
> 状态：**keeper 已停（TERM）、3 个 pi 会话已停、无残留进程、全部 worktree 干净**。

## 1. 停机前状态快照

| 项 | 值 |
|---|---|
| keeper pid | `21698`（01:29 启动，11:05 TERM 停止） |
| keeper 状态目录 | `<work-root>\fm24_worktree\.keeper\`（round/pid/model/done 全保留） |
| keeper 脚本 | `<home>\.zcode\workspace\draft-4bdf19d1-b12c-4f4e-8644-09bca889546b\keeper_v2.sh` |
| 日志 | `<work-root>\fm24\logs\keeper_20261117.log` |

### 停机时的三个在跑通道

| 通道 | 轮次 | 引擎 | 停机动作 |
|---|---:|---|---|
| b52 | round 11 | luna | TERM（51356/51360），**round-11 成果已提交 `5b55c4c`** |
| b44 | round 16 | logfare/deepseek | TERM（53954/53958），**未提交成果已提交 `e31c3fd`** |
| b45 | round 21 | CH-G | 已是 `upstream_saturated` 失败页（1278/89 B），无成果 |

## 2. 落盘核实（每棵树 `git status --short` = 0）

| worktree | 分支 | HEAD |
|---|---|---|
| b52 | `work/b52-vtable-predicates` | `5b55c4c` vtable method×error-helper 交叉 + batch0 |
| b44 | `work/b44-preflight-xml` | `e31c3fd` 枚举候选 4380→6004 归因 + 表截断检测 |
| b45 | `work/b45-lsop-corpus` | `0a46363` 128 KiB 截断判据固化 |
| b53 | `work/b53-engineering` | `fbc1c2f`（从 main 建，**阵地已就绪，未启动过**） |
| b41/b46/b47/b50/b51 | 已合并 | 干净 |

其它两仓：`fm27main` 干净（`9d7e932`，tag `f5-20261117`）；`fm27game_main` 干净（`839a71d`）。
FM24 主树 main `8dee756`，剩 5 个运行时改动（`index.json`/`codec_tables.json`/`SELFTEST_*`/`REGRESSION_BASELINE.json`）+ 未跟踪日志，属正常回归产物，未提交。

## 3. 重启后如何恢复（顺序照做）

### 3.1 恢复 keeper（会按 .keeper 状态自动续跑 b44/b45/b52，b53 门控等 b45）

```bash
cd /c/Users/oak/.zcode/workspace/draft-4bdf19d1-b12c-4f4e-8644-09bca889546b
nohup bash keeper_v2.sh > /dev/null 2>&1 &
```

注意事项：

1. **deadline 写死在脚本里**：`DEADLINE=$(date -d "2026-11-17 22:00:00" +%s)`。如果重启已过 22:00，keeper 会立刻退出不新起任何进程。**需要先改这一行**改成新的 deadline。
2. `GATE_b44`/`GATE_b45` 是 2026-11-17 08:00，早已过，不会再挡。
3. `.keeper/*.pi_pid` 里留着停机时的旧 pid，keeper 启动后 `proc_alive` 判失败会自动清掉并续跑，无需手工清理。
4. 轮次计数已消耗：b44 round 16 / b45 round 21（上限 30）、b52 round 11（上限 15）。**b52 只剩 4 轮，b45 只剩 9 轮**，恢复前应确认是否要抬高 `CH_CAP`。

### 3.2 b52 务必先读勘误

`prompts/b52_resume.txt` 已改写，开头就是勘误：`vtable+640` 是 **byte offset 0x280 = slot 80**，不是 640 个谓词。`≥300/640` 验收线作废，改为「3,711 张 vftable slot-80 全量结论」。**b52 在停机前仍在按旧口径找那张不存在的表**（round 11 做的是 RTTI×error-helper 交叉，得到 627 occ/125 owner，声明"不计入验收"）——恢复后第一件事是让它按新口径收口。

### 3.3 三条线的续跑优先级建议

| 优先级 | 通道 | 理由 |
|---|---|---|
| 高 | b52 收口 | 只剩 4 轮，且已 90% 达成（12 个 stage 类已定性、#14 已闭环、两条 ranking 规则 L3 已映射）；只差按新口径出 HANDOFF |
| 高 | b44 / b45 | deepseek 边际产出低（32 轮 0 交付），建议恢复后设"最多各再 3 轮，不成即按负结果验收" |
| 中 | b53 | 阵地已备，等 b45 HANDOFF 或直接人工发起（工程收官不依赖 b45 的具体结论） |
| 待授权 | b49 / FM27 F5 | 两份 CUA 任务书齐备，**L4=0**，等用户授权 6.1terra |

## 4. 未完成/待决策

1. **L4 仍为 0**：FM24 b49（`prompts/b49_cua_l4_terra.txt`，世界0.3.6 / editor hook 口径）与 FM27 F5（`fm27main/reports/FM27_CUA_TASKBOOK_DRAFT.md`，READY-PENDING-AUTHORIZATION）都只等授权。
2. **FM27 G 线后续**：G0-G6 已收官，G6 交接给了三档（A 继续深挖六槽虚谓词 / B 归档 / C 转 F1 接口为主），用户未定。
3. **b44 的已知能力差异**（本轮最有信息量的发现）：世界0.3.6 上内联能跑（10,997/1 违规）但 CLI 链拒绝编码，因为 `pitch_condition→dnoc` 与 `Tldi→idlT` 两个 code 不在 `codec_tables.json`。按纪律未改 `xml2dbc.py`，记为已知差异。
4. **b45 的清单缺陷**：`scripts/` 实际 105 个脚本（原清单只覆盖 61），4 个脚本仍写旧路径 `D:\tmp\fm24`，进包脚本有 1 个漏标依赖。
