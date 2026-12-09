# 5 份产物 · 真机加载操作清单（照着点即可）

> **⚠️ 历史存档（2026-11-17）**：本清单基于已作废的 5 份旧自制产物（0.26.2/0.3.2）。验证路线已由用户 22:38 拍板改为 **editor hook + 世界0.3.6**，见 [VERIFICATION_ROUTE_20261116.md](VERIFICATION_ROUTE_20261116.md) 与新清单 [L4_CHECKLIST_20261117.md](L4_CHECKLIST_20261117.md)。本文仅供考古，勿照此执行。

> 配套规划：`PLAN_L4_REALMACHINE_20261116.md`。执行人：用户。AI 不启动编辑器、不写 Documents。
> 全程只需要 Pre-Game Editor（赛前编辑器），不需要启动游戏本体。每份产物测完记录结果再进下一份。

## 测前准备（一次性）

1. 备份 editor data 目录：`<home>\Documents\Sports Interactive\Football Manager 2024\editor data\`
   → 整个目录复制一份到别处（如 `...\editor data.bak-20261116`）。这是防呆，不动原目录内容。
2. 记下编辑器版本：Pre-Game Editor 标题栏或"关于"，普通版还是 Debug 版。**Debug 版很关键**——看台 Ssds 字段标了 `debug_only=true`，普通版可能拒绝应用，这点静态证据无法判定，正是要实测的。
3. 每次只测一份：测 A 时把同系列其他 fmf 移出 editor data 目录，避免多档叠加干扰。本清单每步都写明要移出谁。

## 通用采集（每份产物都要记）

复制到共享表 `L4_RESULT_20261116.md`，每份填一行：

| 字段 | 填什么 |
|---|---|
| 产物文件名 | 实际放进 editor data 的文件名 |
| SHA-256 | `Get-FileHash <文件> -Algorithm SHA256` |
| 编辑器版本 | 普通 / Debug + 版本号 |
| 同目录文件清单 | 加载时 editor data 里都有哪些 fmf/xml |
| 发生阶段 | 选择文件 / 载入 / 保存 / 手动标准测试 / 进入球场页 |
| 错误原文 | 弹窗或日志**全文截图**，不要只写"加载失败" |
| 变更条数 | 编辑器显示的 db_change 总数 |
| 通过与否 | 通过 / 拒绝 / 载入但表现异常 |

## 产物 1：世界0.26.2-repacked.fmf —— sanity check

预期：与原件逐字节相同，**必过**。这份是校验你测试环境本身的。

1. 移出 editor data 里所有其他 `.fmf`（移到步骤 1 的备份目录之外的临时处）。
2. 复制 `reports/editor_fmf/repacked/世界0.26.2-repacked.fmf` 进 editor data。
3. 打开 Pre-Game Editor，在数据更新列表选它。
4. 记录：能否载入、显示的变更条数、有无报错。
5. 若这份都失败 → **环境问题**（放错目录/版本不对/文件损坏），先排查环境，不要继续测后面的。
6. 测完把它移出，恢复原状。

## 产物 2：世界0.26.2-records-roundtrip.fmf —— 端到端回环

1. editor data 只留这一份。
2. 复制 `reports/editor_fmf/generated/世界0.26.2-records-roundtrip.fmf`。
3. 选它、载入，记录变更条数（应与产物 1 接近）、报错原文。
4. 若能载入：随便改一处再保存一次，看保存是否成功（回环件的写回路径）。
5. 测完移出。

## 产物 3：世界0.3.2-replicated.fmf —— 语义 0 差异复刻件

1. editor data 只留这一份。
2. 复制 `reports/editor_gen/replicate/世界0.3.2-replicated.fmf`。
3. 选它、载入，记录变更条数、报错。
4. 重点看：是否能正常打开进入，行为是否像正常的"世界0.3.2"档案。
5. 测完移出。

## 产物 4：大庆-边角看台-proto.fmf —— 单球场原型（P1）

1. editor data 只留这一份，且**移出原 `世界0.3.2.fmf`**。
2. 复制 `reports/editor_fmf/generated/大庆-边角看台-proto.fmf`。
3. 选它、载入，记录报错原文。
4. 进入球场页面，找大庆球场（DBID `23318212`），看 indx 1/3/5/7 四条边：
   - 存在、有坐席（seat=true）、容量=对应 capc（原值见 `实测说明.md` 表格）。
   - indx 0/2/4/6 应保持原样（空）。
5. 测完移出。

## 产物 5：批量-世界0.3.2-边角看台.fmf —— 32 球场 384 条（P0，最重要）

这份是原始需求的最终产品，最值得测。**详细步骤见 `reports/editor_gen/batch_corner_stands/实测说明.md`，此处摘要**：

1. editor data 只留这一份，**务必移出原 `世界0.3.2.fmf`**（本包内部复用 details.aom，显示名仍叫「世界0.3.2」，别搞混——以文件名 `批量-世界0.3.2-边角看台.fmf` 为准）。
2. 复制 `reports/editor_gen/batch_corner_stands/批量-世界0.3.2-边角看台.fmf`。
3. 打开编辑器选它，看两处：
   - **变更条数应为 384**（全是 Ssds"更新现有条目"形状，无"插入新条目"）。
   - 任选 ≥2 个球场（如大庆 `23318212`、131143），进看台页面核对 indx 1/3/5/7 四槽 capc/exis/seat。
4. 若可行，导出/保存一次 XML 留档（便于和 DBC 384 条对照）。
5. 若被拒或异常，按 `预判清单_v2.md` 六项采集，**尤其记录**：
   - 是载入阶段还是保存/标准测试阶段？
   - 若有 change 错误：table、DBID、property 4cc、id 子字段、lsop、olvl 情况。
   - 编辑器版本（普通/Debug）——debug_only 字段是关键嫌疑。
   - 球场 DBID + indx 1/3/5/7 四槽的 capc/exis/seat/iuse。

## 测后

把结果汇总到 `L4_RESULT_20261116.md`（我会根据你填的内容整理），然后决定下一步：
- 有产物通过 → L4 闭合，进入 Frida 脚本化阶段（省 CUA）。
- 全部失败 → 按采集信息逐条分析，这是高价值负结果，能定位真实加载路径与静态预判的差距。

## 备注：本清单的静态依据

- 加载步骤来源：`reports/editor_gen/batch_corner_stands/实测说明.md`
- 失败采集来源：`reports/editor_gen/batch_corner_stands/预判清单_v2.md`（按 editor.exe 规则排序的 6 项）
- 全程静态预判；**任何"预期"都未被真机证实**，实测结果以编辑器为准。
