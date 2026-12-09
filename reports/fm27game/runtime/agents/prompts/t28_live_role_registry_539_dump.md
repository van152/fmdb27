# Track T28-07: FM27 实机 539 项战术角色注册表（0x587ED58 / 0x587ED60, 0x58B/条）全量解码与精确属性权重提取

你是 FM27 资深逆向工程师。前序 `t28_tactics_roles_duties_weights_decomp` 已在实机 `fm.exe`（PID 2436）上精准定位了 FM27 **战术角色注册表**：
- **全局边界指针**：`0x587ED58`（begin）与 `0x587ED60`（end）
- **实机条目数**：**539 条 × `0x58` 字节/条**（共 47,432 字节！）
- **二分查找函数**：`0xF38470`（`imul r9, rdx, 0x58`）
- **配套常量**：`generated_tactical_effectiveness_constants.jsb`（`Role Suitability GOOD = 95`）

本任务目标：**只读 dump 实机 `0x587ED58..0x587ED60` 的全部 539 条 `0x58` 字节记录，并结合 `0xF38470` 及其全部调用者（`xref-call 0xf38470`）的反汇编**，彻底解码这 539 条 FM27 战术角色注册表记录的逐字节结构、角色 ID/名称/位置/职责、以及每个角色的关键属性权重向量与核心适配度评分函数！

## 核心任务清单
1. **实机只读全量 dump 539 条 `0x58` 字节记录**：
   - 从 PID 2436 读取 `0x587ED58` 和 `0x587ED60`，校验 `(end - beg) / 0x58 == 539`，把全部 539 条记录导出并解析其中所有指针、整数 ID、位掩码、浮点或字节权重数组。
2. **反汇编 `0xF38470` 的调用者（`xref-call 0xf38470`）与字段消费函数**：
   - 追踪调用 `0xF38470` 取得 `0x58` 字节条目后读取其各偏移（`+0x00..+0x57`）的函数，确认每一个字段的精确语义（如 role_id、position_mask、key_attr_mask/weights、preferable_attr_mask/weights、IP/OOP 标志、duty_id 等）。
   - 如果关键属性权重挂在条目内的子指针/向量中，沿指针只读追出全部权重数值并映射到已知 54 属性名！
3. **提取 `generated_tactical_effectiveness_constants.jsb` 全部常量**：
   - 从 `simatch.fmf` 解析该 `.jsb` 文件中的全部战术有效性阈值常量。
4. **实机只读验证脚本**：
   - 编写 `verify_role_registry_539_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 539 条记录完整性、字段值域、以及抽样 20+ 个经典角色的解析结果，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存。实机仅限只读通道（PID 2436 正在运行）。
2. 所有 539 条字段语义与权重必须来自真实实机 dump 与反汇编指令，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_live_role_registry_539_dump\out\`）
1. `REPORT.md`
2. `role_registry_539_catalog.json`
3. `verify_role_registry_539_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
