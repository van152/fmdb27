# b57 进度（people_fields）

## 当前子任务
W3（2026-11-17T15:22 +08）：首包+独立对照已交付。继续 basic+38 语义、负值身高体重子群、v4 头部聚类。
PDxx 属性等待独立同版本 1..20 真值表；CUA 已停，不唤醒 Terra。

## 已完成
- 读 AGENTS.md、task.txt、inbox.txt/continue.txt、supervisor.json、旧 PROGRESS、ORACLE_SAMPLES.md。
- 审读 probe1..25 与 b36/b41 报告。
- CLI `scripts/b57_people_fields.py` 全部子命令真实跑通（rc 均 0）：
  - `--help`；`--selftest` 17/17；`--coverage`；`--tests` 13/13（44.7 s）；
  - `--scan` 658,011 行（38.3 s）；`--hist-check` 2000 行（17.6 s）；`--person` 3 个样本。
- 新证据：
  - v1 元组位置 = `7 + 3*flag`，166,064/166,064 全命中，0 失配（推翻旧“flag!=0 未解”）。
  - v5 名字 = `+9 u32 len | +13 UTF-8`，1192/1193（唯一例外是空占位行）。
  - basic+38 是小整数（100/5/8/50/128…），2,000 行 pl_hist 对照 0/2000 属于俱乐部链 → 不是俱乐部引用。
  - pl_hist 对照：basic+14 == 历史最后俱乐部 63.4%，row+30 == 50.1%；不一致时 row+30 必等于 basic+38。
  - v2 `53 FF 00 00 01` marker 存在 30,445 行，其中 1,869 行是负值编码（abs 后合理），保留 unknown。
  - Pcex 只统计可解日期：447,871（null 198,555）；另有 89,062 个签名日期不可解，旧报告计入 hit，本轮不计。

## 下一步
1. basic+38 与国籍槽 +26/+30 联合分布，判断是否枚举。
2. 负值身高体重 1,869 行取样核对。
3. v4 按 +5..+12（FF×8 vs id 对）聚类。
4. PDxx：等独立同版本 1..20 表，否则保持 unknown。

## 阻塞 / 未证
- PDxx 0/40；54 B 窗口仅范围候选。
- 位置 14 槽仅 4 精确锚（Pdmc/Pmce/Pamr/Pace），Pgoa/Pdce 弱，余 8 未定。
- 身高/体重 76,089/658,011（11.56%），v4/v5 为 0。
- CA/PA 槽名、短名 +217、v2 +104..+122、v4 行体、Pcwg/Pmsq/Psnu/Pnti、v1 flag 语义未解。
- L4=0；CUA 已停。

## 真实命令记录（本机 +08:00）
- 14:28 `git status --short` 干净；HEAD bca88d3。
- 14:52 `--selftest` rc=0（当时 14/14，后续扩到 17/17）。
- 14:53/15:12 `--tests` rc=0（13/13，44.7 s）。
- 14:54/15:13 `--scan` rc=0（658,011 行，38.3 s）。
- 15:10 `--hist-check --limit 2000` rc=0（17.6 s）。
- 输入 sha256：people `21686a98…f0f2fbd`，basic `16709b0b…9589d35a5`。
