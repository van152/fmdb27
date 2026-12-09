# M4 训练系统配置—代码数据流图谱（Round 4）

## 证据范围与二进制身份

纯离线只读：读取已解码 FMF/JSB JSON 与静态反汇编结论；未启动游戏/编辑器、未附加进程、未访问运行时内存、未写入外部游戏目录（L3 静态，L4=0）。
当前 DLL：`<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`；398,661,632 B；SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`；ImageBase `0x180000000`。

## 配置数据核验

确认输入对象数：训练 session **59**、类别 **6**、标准 schedule template **99**、FMC template **56**、generated constants **13**。计数按 JSB JSON `data_array` 内容重建（模板日程各 7 天）；各源文件 SHA-256 记录于 `training_round4_dataflow.json`。

Session 类别计数：Extra-Curricular: 3, Footballing Development: 29, Match: 1, Match Preparation: 9, Physical & Recovery: 9, Tactical Understanding: 8.

Session 配置字段包含 category、attributes、condition、fatigue、happiness、injuries、sharpness、ignores_category_limits、max_sessions_per_week。模板包含七日 `session1/session2/extra`；FMC 还含 `day_type`。常量的完整名称和值保存在 JSON `input_config.constants`。

模板到 session 名称引用未闭合项：Match Preparation, Tactical Understanding, Tactical Understanding IP, Tactical Understanding OOP。该差异仅说明模板字符串未能与 59 个 session 名完全匹配，不自行解释为错误。

## 配置→代码映射

- `0x01702100`：M4 Round 2 精确字符串引用包含训练属性/负荷与 schedule 模式字段名，支持字段注册/配置消费层对应；不证明其完成数值更新。
- `0x01407A80`：Round 3 numeric lead，存在课程选择器样式读取、attribute-code switch 及年龄/浮点分支；训练成长归属与写回链仍 **held**。
- Round 1-3 未找到可证明的 daily/weekly settlement、课程→属性成长权重、condition/fatigue/injury/sharpness/happiness 更新公式或 CA/PA 预算限制。详见 JSON `formula_status`。

### 旧成长脚本不可迁移

`T21/T22C` 旧报告所指镜像为 406,938,072 B，当前目标为 398,661,632 B。其旧 RVA（含所谓课程效应表/年龄因子/训练循环）不纳入本次当前 DLL 结论；相同符号或常数不构成迁移证据。旧 T21 中 62 个 session ID 映射也未在当前 DLL 独立复核。

## 数据流分层图

```text
FMF/JSB: 59 sessions + 6 categories + 99 standard templates + 56 FMC templates + 13 constants
  ├─ session metadata / category caps / seven-day schedule definitions (config-confirmed)
  └─ named field strings ──> 0x01702100 (schema/config handling; formula unproven)
                                  │
                                  └── ?──> per-player daily/weekly settlement/writeback (unknown)
                                               ├─ condition/fatigue/injuries/sharpness/happiness (unknown)
                                               └─ attributes / CA-PA growth (unknown)
0x01407A80 numeric candidate ── held: no closed link from schedule/session inputs to player writeback
```

## 自检

验证状态：**PASS**。命令：`py -V:3.12 -B scripts/m4_training_round4_config_map.py --selftest`。

证据分级：配置数量/字段为数据侧直接证据；RVA 关联为当前 DLL 的 M4 静态反汇编与字符串 xref（L3）；没有 L4 运行时证据。
