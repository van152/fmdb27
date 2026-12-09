# b64 具体任务：接手并修好 schema→DAT 对齐引擎

任务号 b64。工作树 `<work-root>\fm24_worktree\b64`。只写本树。

## 背景
b59 已经写了 `<work-root>\fm24_worktree\b59\scripts\b59_schema_layout.py`，
但**自测 rc=1 未通过**，`SCHEMA_LAYOUT_MODEL.json` 未生成。
b59 代理已停止，你需要**接手修复**。

## b59 已定位的真实失败原因（直接采用）
1. **检测器优先级写错**：弱检测器抢占 anchor 位置。
   t21 client 得到 `claimed=20 / unknown=5`，应为 `16 / 9`。
   - `+1` 被误判成 colour
   - `+13` 被误判成 date（该 4B 在 48,413 行是常量 `01006c07`，常量列必须从日期检测器排除）
2. **无 anchor 时退回 schema 顺序分配**，而 schema 顺序**已知不等于**行顺序
   （t2 会把 33B 塞进 30B 区）。
3. **引用字段宽度选择错误**：t2 的 Cnti 被判成 21 而非 10，
   因为 1B 引用被 4B 检测器抢走；缺"按目标行数选最窄宽度"规则。

## b59 已通过的部分（保留）
- 业务区上限 = `stride-13`（`IDENTITY_BYTES` 常量）
- 剩余字节归 unresolved，断言改为 `claimed + unknown == stride-13`
- t23 得 1 字节业务区 ✓
- t56 得 0 字节业务区 ✓
- 行尾 13 字节模型在 48 张固定表成立

## 你的修复方向
1. **anchor 优先锁区间**：先用高置信锚点（常量列、唯一性、已知偏移、外键交集）占据位置，
   检测器只在**剩余未占用区间**工作。不允许检测器覆盖已锁区间。
2. **常量列排除表**：任何在全部行取值恒定的列，不允许被判为 date/enum/colour/reference。
3. **宽度选择规则**：引用字段宽度 = 能表示目标表行数的最小宽度
   （目标 251 行 → 1B；56,293 行 → 4B 但若锚点显示 1B 则尊重锚点）。
4. **禁止 schema 顺序回填**：无锚点的字段一律 unresolved，不要按 schema 顺序塞进业务区。
5. **硬校验**：`claimed + unknown == stride - 13`，且 `unknown` 不导致自测失败。

## 必须通过的校验
- `--selftest` rc=0 全 PASS
- t23 client 业务区 = 1 字节
- t56 client 业务区 = 0 字节
- t21 client：业务区 25 字节，claimed=16 / unknown=9
- t2 client：业务区 30 字节，Cnti 宽度应为 1B（若锚点支持）
- 生成的字段偏移不得与她表冲突（rdui@25 duni@29 等已确认值不可被覆盖）

## 已知锚点（直接用）
- t21 client stride 38：rdui@25 duni@29，Scti@3(4B)、Slat@17(float32)、Slon@21(float32)
- t2 client stride 43：rdui@30 duni@34，Clat/Clon 在业务区前部（需核对）
- t23：业务区 1 字节
- schema：`<work-root>\fm24\reports\editor_schema\master.json`

## 基准参照
可只读参考 `<work-root>\fm24_worktree\b58\reports\b58_database_fields\SERVER_TABLE_BOUNDARIES.json`
（59 表边界，19 confirmed）与 `table56_agreement_oracle_audit.json`（t56 完整证据包）。
也可参考 `<work-root>\fm24\worktree\b59\scripts\b59_schema_layout.py` 的现有实现（只读，不要修改 b59 的树）。

## 交付
- 把自己修好的引擎写在本树 `scripts/b64_schema_layout.py`（不要改 b59 的树）
- `reports/b64_schema_layout/SCHEMA_LAYOUT_MODEL.json`
- `--selftest` 真实 rc=0，并给出每项 PASS 的输出
- `HANDOFF.md` 写清：修了什么、t21 为什么是 16/9、哪些表已 reproduced、哪些仍 predicted

## 拒绝
- 不把 predicted 说成 reproduced
- 不改主树、不改 b59 工作树
- 不为了自测通过而放宽断言（要让断言真的有意义）
