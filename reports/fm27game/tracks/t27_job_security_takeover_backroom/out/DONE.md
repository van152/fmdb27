# T27-09 交付完成汇总（DONE）

## 交付物（全部落盘 `<fm27game>\tracks\t27_job_security_takeover_backroom\out\`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 原始逻辑逆向报告：三大单件锚点、真实反汇编证据、已验证/PENDING 清单、重现命令 |
| `takeover_job_backroom_catalog.json` | ✅ | 结构化目录：3 个单件（全局 RVA、实机指针、vtable、RTTI、vfunc、FFP 字符串 RVA）、逻辑状态、重现命令 |
| `verify_takeover_job_backroom_live.py` | ✅ | 只读实机验证脚本（基于 `t25_live_broker.py`，无调试器/断点/写内存/全量 dump） |
| `verify_result.json` | ✅ | 实机验证结果：`overall_pass = true`，`anchors_confirmed = 3/3` |
| `DONE.md` | ✅ | 本文件 |

## 实机验证结果（`verify_result.json`，PID 2436，只读）

阶段 B（PID 2436 实时只读重读）全部 **PASS**：
- `live_vtable_BOARD_TAKEOVER_MANAGER`：ptr `0xb0aef9b140` → vtable RVA `0x5091d68` ✓
- `live_vtable_JOB_CENTRE_MANAGER`：ptr `0xb0d27a53c0` → vtable RVA `0x4e254d8` ✓
- `live_vtable_BACKROOM_ADVICE_MANAGER`：ptr `0xb0d28ddd20` → vtable RVA `0x4e32ea8` ✓
- `live_ffp_string_*`（`embargo`、`1_year`、`6_months`、`FFP_BOARD_TAKEOVER`、`FFP_EMBARGO`）：全部读到期望字符串 ✓
- `live_object_header_*`（3 个对象头可读） ✓

阶段 A（与已落盘真实实机捕获 `live_singletons.json` 交叉核验）：3/3 PASS。  
阶段 C（DLL 静态字符串，需 `t25_re_toolkit` RVA→偏移映射）：标记 SKIP 并给出 `read-f32` 重现命令，不计入失败。

**`overall_pass = true`，实机验证通过。**

## 已确认的真实证据（不编造）

- 三大单件全局 RVA / 实机指针 / 主 & 附属 vtable / RTTI / 唯一虚函数入口，双源一致（`live_singletons.json` + `finance_board_catalog.json` `verified: true` + 实时重读）。
- 三大单件唯一虚函数的完整真实反汇编（均为析构/引用计数托管，共释放例 `0x04997CF0`、`0x52CDD40`/`0x52CEC68`，释放大小分别 `0x48`/`0x30`/`0x80`；`BOARD_TAKEOVER_MANAGER` 与 `JOB_CENTRE_MANAGER` 共享全局 `0x586B5B8` 及对象字节标志 `+0x34`/`+0x48`/`+0x61`、u32 字段 `+0x78`）。
- FFP/收购字符串 RVA：`embargo 0x4ef5e59`、`1_year 0x4ef5ea3`、`6_months 0x4ef5f6d`、`FFP_BOARD_TAKEOVER 0x4f86d69`、`FFP_EMBARGO 0x4f86fbe` 等，实机读取字节匹配。
- `MEMORY_POOL` 布局（总长 `0x50`，`+0x58` 步长）及 242 个活跃对象池（来自 t25）。

## 仍需进一步反汇编的业务逻辑（PENDING，未编造）

以下未在真实反汇编与实机中交叉验证，**本交付不给出臆造值**，均附精确入口与重现命令：
- 老板状态枚举、收购方类型枚举（Tycoon / Sugar Daddy / Consortium / Local Businessman / Supporters Trust）取值与触发条件。
- 转会禁令时长常量、新注资/换帅概率常量。
- `JOB_CENTRE_MANAGER` AI 主帅评分权重表与下课/临时主帅阈值（入口 `0x1014440` 为析构，业务逻辑需找非虚函数调用者）。
- `BACKROOM_ADVICE_MANAGER` 建议类别注册表（入口 `0x10db340` 为微型析构）。
- 三大单件对象业务状态字段精确偏移与语义；`0x586B5B8` 全局语义。

建议后续入口命令：
```bash
cd <fm27game>
python scripts/t25_re_toolkit.py disasm 0x3715610 --max 600
python scripts/t25_re_toolkit.py disasm 0x1014440 --max 800
python scripts/t25_re_toolkit.py disasm 0x10db340 --max 400
python scripts/t25_live_broker.py read-va 0xb0aef9b140 0x100   ; BOARD_TAKEOVER 对象头
python scripts/t25_live_broker.py read-va 0xb0d27a53c0 0x100   ; JOB_CENTRE 对象头
python scripts/t25_live_broker.py read-va 0xb0d28ddd20 0x100   ; BACKROOM 对象头
python tracks/t27_job_security_takeover_backroom/out/verify_takeover_job_backroom_live.py --pid 2436
```

## 安全红线合规

全程只读 `OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)`，经全局 FileLock 串行化，RAM 6 GB 看门狗；**无调试器、无断点、无线程挂起、无写内存、无 GB 级全量 dump**。所有公式、枚举、常量、RVA、字段偏移均标注来源，未交叉验证者一律标记 PENDING，未编造。
