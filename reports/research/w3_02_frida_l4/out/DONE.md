# W3-02 / EXT-4 结论：`L4 = BLOCKED`（A/B PASS，C BLOCKED）

## 已达成

- **真机加载改写库成功（L4-load = PASS）**：`editor.exe` 在本任务进程内、对 `<BYOG_PATH> 零写入的前提下，通过 Frida Hook `CreateFileW` 把 `2700_fm\server_db.dat` 透明重定向到 `scratch/w3_02_frida_l4/mutated_db/server_db.dat`（DBID 680 写入哨兵 `FM27_L4_VERIFIED_CLUB`）。`
- **铁证 A（命中重定向）PASS**：3 次打开全部改写成功，句柄有效，句柄真实大小 `68,837,316` 与副本完全一致；累计 2,673 次 `ReadFile`、155,673,350 字节，读缓冲为 `03 01 tad.` + `28 b5 2f fd`（zstd）。
- **铁证 B（零致命解析错误）PASS**：`load_database` 返回 true（21.9 s）；CLUB 工厂建出 **100,432** 个非空对象（与原盘行数一致）；`corrupt` / `invalid database` / `failed to load` 类致命错误 **0 条**；窗口 `Editor 27` 正常。
- **反证成立**：把副本截断到 1 MB 后，CLUB 对象数变 0、加载停摆 —— 证明编辑器确实在解析我们的文件，而非回退原盘。

## 未达成

- **铁证 C（进程内回读哨兵）BLOCKED**：全内存 ASCII/UTF-16 扫描、短子串扫描、`0x1405F0670` 逐次比对、CLUB 680 对象 0x170 字节转储与两层指针遍历、加载期 0.5 s 轮询 —— 全部 0 命中。
- 原因不是重定向失效：**原盘对照**下，`table_3` 里同样真实存在的小俱乐部名 `Albpetrol` 在内存中同样 0 命中；`Manchester United` 的命中全部来自 `editor.exe` 内静态示例文本与堆副本。该编辑器运行时**不保留数据库字符串明文**（对象只为每行保存结构体指针与数值字段，名字走 ID/按需解压的字符串池）。
- `slot[2]` getter（`0x1408ED8B0`）第三参数是多态访问器（`**a3 + 8/64/96/176/184` 虚调用），无法用裸缓冲区直接调用；人工构造访问器或 UI 触发是剩余的可行路径。

## 关键修正（相对上一轮）

- 哨兵载体从 `table_3` 第 0 行（DBID 57）改为 **DBID 680（Manchester United，行 464）**；前者原盘运行时也不进入内存，不适合作为回读目标。
- `slot[17]`（`0x1406E5374`）在本构建只服务 table 0，CLUB 走工厂 `0x1406FCAB0` + 行读取器，上一轮脚本对 C 的技术路线判断有误。
- 旧样本原样保留在 `mutated_db_legacy_w302/`，未删除。

## 验收命令

```
py -V:3.12 -B scripts/w3_02_frida_probe.py --selftest                     # exit 0
py -V:3.12 -B scripts/w3_02_frida_probe.py --run --redirect --timeout 90  # exit 0，status=OBSERVED
py -V:3.12 -B scripts/w3_02_l4_roundtrip.py --selftest                    # exit 0
py -V:3.12 -B scripts/w3_02_l4_roundtrip.py --run --timeout 90            # exit 1（C 未过，A/B 通过）
```

证据：`out/frida_dynamic_capture.json`、`out/l4_roundtrip_proof.json`、`out/REPORT.md`。
`<BYOG_PATH> 未写入任何字节；每次启动的进程均被 kill-on-close Job 清理（`process_cleaned_up=true`）。`
