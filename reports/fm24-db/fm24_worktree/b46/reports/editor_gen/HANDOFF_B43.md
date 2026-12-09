# b43 交接报告

## 执行范围与总结果

- 工作分支：`work/b43-crrp-merge`；起点 `a5047bdf478551b7dfb63e9677356f4a90114dea`；所有阶段提交仅在本分支，没有切分支、merge 或 push。
- 任务 A 已达到枚举验收；任务 B 给出“当前静态证据未判定”的边界结论；任务 C 绘出已知 handler/update 和 AFE writer 形状，但物理 row erase/save 连接未闭合。
- **L4=0。** 没有启动或 attach 游戏/编辑器，也没有把静态、离线回环结果描述为真机验证。
- 只读 `input/editor.exe` 与既有官方/用户数据。新产物只写在当前 worktree；临时分析文件在 `tmp_b43/` 忽略，`tmp_b43/PROGRESS.md` 保持跟踪。

## A — crrp 枚举终攻

**交付**

- 结论：20 桶全量恢复，enum_id 0..19 → `1–10` 至 `191–200`，每桶由 `lo=10c+1`、`hi=10c+10` 生成；区间连续、无缝、不重叠。
- 静态构建器 `0x141cf5f10–0x141cf616e`；循环比较 `0x141cf5fde` 是自增前值，循环体 20 次；显示模板位于 `0x141926a52`。证据等级 L3。
- b43 Unicorn 隔离模拟实际 PE 字节 `0x141cf6055–0x141cf606d`，对 counter 0..19 得到 **20/20** 算术匹配。输入哈希 `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`；片段哈希 `a6f53087234d84a85cbba3c5c0453290465d82faf696102ed491745d92f96d9f`。仅为 L3 字节一致性验证，不是完整函数或 L4。
- 主要文件：`reports/editor_schema/CRRP_ATTACK.md`、`reports/editor_schema/enum_crrp_static.json`、`reports/editor_schema/enum_crrp_unicorn.json`、`scripts/b43_crrp_unicorn.py`。

**未解边界**：原始 `repu` 字段数值是 enum id、桶下界还是桶内值尚未钉死；已有样本只到 14–19。优先补一份 `repu >= 21` 的独立样本，或追 schema 到具体 DBC 序列化路径。Ghidra 12.2 需要 JDK 25+，本机只有 JDK21，本轮排除该交叉路线；动态路线被任务约束禁止。

## B — 多档案合并视图

**交付**

- `reports/editor_gen/MULTI_FILE_MERGE_VERDICT.md`：在当前静态证据范围内，不能选择覆盖/叠加/拒绝；没有声称整个 exe 理论上不可静态分析。
- `scripts/b43_official_user_merge_probe.py` 与 `reports/editor_gen/b43_official_user_merge_probe.json`：对官方 Stadium improvements（16,024 DBC 行、1,768 个外层键）和 12 份用户档案做有序语义序列比较。
- 0.25/0.25a/0.26 及中国入欧洲、英格兰入欧+无劳工证+12-5、工农杯共 6 档与官方无共同外层键。0.26.1、0.26.2-test、0.26.2、0.3、0.3.1、0.3.2 各有 **2 个共同 Ssds 重复键**；官方行数 19/17，用户各 4，序列均不同；singleton/singleton 冲突为 0。该比较是离线语料 L2，不是 editor policy 证据；官方文件是 game-data 档案，不是用户编辑器档案。
- Editor 静态链可到目录枚举 `sub_1415FF460`、容器判别 `sub_1407C5A20`、资源 `.fmf` 消费/注册及 Database Changes 对象/元数据；没有闭合“用户档案 → DBC merge → UI verdict”。
- 纠正 exe 归属：`0x1419841B0` / `0x141983F80 → 0x151469FD0` 有序树属于 `fm.exe`，不能用作 Editor 档案加载顺序证据。

**未解边界**：解析函数表/虚表目标，并连接 DBC reader、状态折叠和 UI 数据源；在这些间接边界未解前，`merge_state.py` 的离线回测仍只是 L1 候选模型。动态路线本轮禁用。

## C — DELE 物理提交

**交付**

- `reports/editor_gen/DELE_COMMIT_CHAIN.md` 给出 `sub_140FE3F20` 的 DELE 比较/分支、3 个直接 caller、间接虚表更新和 writer 对照。
- 新脚本 `scripts/b43_pe_callers.py` 扫描 PE 的 50,141 个 unwind 函数范围、23,571,467 字节，仅统计 direct CALL immediate；不覆盖 indirect/vtable。
- `0x140fe403a` 的 DELE case 跳至 `0x140fe43b5`，构造 bool false 值并通过 vtable `+0x10` 更新间接对象。未观察到从该分支到外层 row erase 或 AFE save 的闭链。
- 重要纠正：`0x141758a00` 是 `VCRUNTIME140.dll!memmove` IAT thunk（slot `0x1419486d0`），不是业务 erase handler。lsop 2/3 的 `memmove + vector length -= 8` 证明 typed value list 的内存移除，不证明 DBC 外层 row 或档案文件物理提交；lsop executor 唯一直接 caller 是 `sub_144331700` 的 `0x1443318b4`，与 DELE 分支未连通。
- `sub_14408E3B0` 写每成员 16+16 长度/key/IV 后使用加密流；与 `scripts/modding_editor_fmf_write.py::build_archive` 的 `<II(16,16)+key+iv`、AES-128-CTR 形状相符。该 writer 的 direct E8 callers 为 0（可能经间接接口）。Python 自检为 L1，不是编辑器加载测试。
- `reports/editor_gen/LSOP_EXECUTOR_V2.md` 已补充 IAT/memmove 说明，避免把 import thunk 误称作业务删除函数。

**未解边界**：DELE 返回状态/虚表更新到 DB row collection、序列化及 AFE save 的具体间接链未恢复。只能说“未观察到”，不能声称不存在。

## 重放命令

```powershell
py -V:3.12 -I scripts/b38_crrp_probe.py --json tmp_b43/crrp_rerun.json
py -V:3.12 -I scripts/b43_crrp_unicorn.py --json reports/editor_schema/enum_crrp_unicorn.json
py -V:3.12 -I scripts/b43_official_user_merge_probe.py
py -V:3.12 -I scripts/b43_pe_callers.py 0x140fe3f20 0x141430ce0 0x14408e3b0 0x144331700
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x140fe3f20 0x141430ce0 0x144331700 0x14408e3b0
py -V:3.12 -I scripts/editor_pe_disasm.py iat VCRUNTIME140.dll:memmove
```

每份结论报告都附有对应 VA→重放命令。`editor_pe_disasm.py` 与 `b43_pe_callers.py` 只读 PE；caller census 不覆盖间接调用。

## 验证与提交

- 验证：`py -V:3.12 -I scripts/run_regression.py` → **12 PASS / 0 FAIL / 0 SKIP**，总耗时 187.6 秒。运行期间产生的回归基线/编码产物抖动已按项目约定恢复；最终不提交这些回归产物。
- 阶段提交：
  - `6ed3846a241d437bdfe1aaa36fa1925342462c38` `docs(editor_schema): 补强 crrp 枚举静态复核`
  - `32d89995c013a3dfade9ec04b7fa7ed15a7563f9` `docs(editor_gen): 记录多档案合并静态边界`
  - `d41f0e4f9b3eb3cabf866d0021901c03069221bc` `docs(editor_gen): 定界 DELE 物理提交链`
- 本交接报告与最终进度作为收尾提交；完整提交号以分支日志为准。
