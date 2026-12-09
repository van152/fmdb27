# L4 真机验证操作清单 0.3.6（editor hook 路线）

> 依据 [VERIFICATION_ROUTE_20261116.md](VERIFICATION_ROUTE_20261116.md)（用户 22:38 拍板）：验证**只走 editor hook**，验证对象 = editor data 当前档案 `世界0.3.6.fmf` / `世界0.3.6.xml`；旧 5 份自制产物作废（`L4_CHECKLIST_20261116.md` 已标历史存档）。
> 执行体：pi agent gpt-6.1terra（任务书 `prompts/b49_cua_l4_terra.txt`）+ 用户参与。AI 侧只在用户授权后做 attach/hook/只读抓取。
> 本清单是"照着点即可"的用户视角版；agent 视角的完整步骤见 b49 任务书。

## 测前准备（一次性，不需授权）

1. 备份整个 editor data 目录 → `editor data.bak-<日期>`（防呆，不动原件）。
2. 确认工具就绪：Frida 17.26.3（`py -V:3.12 -c "import frida"`）、hook 脚本 `scripts/editor_l4_hook.py`（b49 阶段 0 交付）、`error_va_map.json`。
3. 确认 editor data 目录内容：`世界0.3.6.fmf`（11-16 13:36）+ `世界0.3.6.xml`（11-16 16:14）；如有 `世界0.3.2.fmf` 等旧档先移出到备份目录外。

## 真机流程（需用户授权 + 在场）

| 步 | 谁 | 动作 | 采集 |
|---|---|---|---|
| 1 | 用户/agent | 确认编辑器版本：标题栏或"关于"，**普通版还是 Debug 版** | 记录版本号（Debug 关键：Ssds `debug_only=true`） |
| 2 | agent | 启动 hook（spawn 模式启动 editor，或用户先开 editor 后 attach） | hook 时间线 JSON 开始记录 |
| 3 | 用户 | 在数据更新列表选择 `世界0.3.6.fmf` 并加载 | 文件名以 `世界0.3.6.fmf` 为准 |
| 4 | agent | hook 抓加载阶段门槛（save-first / no-leagues / no-db 字符串命中） | 门槛命中记录 |
| 5 | 用户 | 记录：能否载入、显示变更条数、所有弹窗 | **弹窗全文截图**，注明阶段 |
| 6 | 用户 | 触发 standard tests（UI 点验证/测试） | hook 抓 `sub_140809040` 全部错误文本 |
| 7 | agent | 导出 `standard_test_errors.json` + 错误时间线 | 未命中 VA 记录原文地址 |
| 8 | 双方 | 人肉观察 vs hook 抓取逐条比对 | 一致性结论（CUA 可脚本化的判据） |
| 9 | 用户/agent | 恢复现场：editor data 回原状 | — |

## 采集口径（沿用预判清单 v2 六项）

文件名/SHA256/版本 → 发生阶段与原文截图 → change 细节（table/DBID/property 4cc/id 子字段/lsop/olvl）→ 对象定位 → 时间值域 → 载入结果复核。

## 结果回填

`reports/qa/L4_RESULT_20261117.md`：逐对象 通过/失败 + 证据路径；hook JSON 与截图清单。**L4 结论只有真机实测能写**；一致率达标（≥3 份产物一致）后，验证环节转纯脚本（省 6.1terra）。

## 纪律

- 失败不重试多遍，一次失败即停下记录——失败现象是高价值证据。
- hook 崩溃立即停止；存档/产物先备份；不写安装目录、不改现有 Mod。
- 报错全文截图，不转述。
