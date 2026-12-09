# 数据库全解析 — 本轮成果索引（2026-11-17）

本目录是协调者实测基线与各通道产物的入口。**所有结论标注证据等级，
结构/字段名/语义/运行行为分开统计，未证的一律保留 unknown。**

## 一、结构性突破（本轮新增，L2/L1 结构级）

| 文档 | 内容 | 强度 |
|---|---|---|
| `ALL_TABLE_TEMPLATE_VERIFIED.md` | **52 张固定 stride 表统一行模板，全表逐行验证 0 失败** | 最强 |
| `CLIENT_ROW_TEMPLATE.md` | client 行模板细则：业务区 = stride-13 | 强 |
| `TABLE_FAMILY_STRUCTURE.md` | `table_extra_N` 是扩展列区、`for_old_save_N` 是旧档副本 | 强 |
| `TABLE_STRIDE_BASELINE.md` | 全表 stride 实测（server 41 固定 / 23 变长；client 13 / 11） | 强 |

### 通用行模板（核心）

```text
+0 .. S-14       实体业务字段区（长度 = stride - 13，可为 0）
+S-13 .. S-10    u32 rdui  == 0-based 行号
+S-9  .. S-6     u32 duni  唯一身份
+S-5  .. S-2     u32 duni 副本（相等）
+S-1             u8  flag 恒 0
```

已在 **client 13 张 + server 39 张** 上逐行验证，`rdui`/`duni`/`flag` 全部 100% 成立。

## 二、实体绑定

| 文档 | 内容 |
|---|---|
| `TABLE_ENTITY_BINDING.md` | 官方 XML `database_table_type` + 字段码投票的绑定方法与结果 |
| `LANG_LAYER_ENTITY_MAP.md` | 语言层内容识别：15 张表 → 实体 |

**已绑定 15 张表**：

| 表 | 实体 | 证据 |
|---:|---|---|
| 0 | award | XML(AWci) + 语言层(World Golden Ball) |
| 1 | **person** | XML 9943 条 (Pcti/Pfna/Pdob…) |
| 2 | city | XML + 语言层 + 坐标 |
| 3 | club | XML + 语言层 + 84,259 行 |
| 5 | continent | 语言层(Africa) |
| 6 | injury | 语言层(cold/flu) |
| 7 | media_source | 语言层(Daily Mirror) |
| 9 | nation | 语言层(Algeria) |
| 10 | nation | XML(Nntp/Ntxr) |
| 18 | city 次级 | 语言层(Merseyside) |
| 21 | stadium | XML + 语言层 + slot 映射 |
| 23 | stage_name | 语言层(Replay/First Leg) |
| 25 | competition | XML + 语言层 + slot 映射 |
| 47 | local_region | 语言层 + 等间距验证 |
| 56 | agreement | XML + DAT 身份字节 + 语言层 |

`t55` 非实体表（全局 ADDR 配置）。

## 三、字段布局

| 文档 | 内容 |
|---|---|
| `TABLE_23_LAYOUT.md` | **t23 完整解出**（首个全字段表，278/278 行验证） |
| `SMALL_TABLE_FIELDS.md` | t31/t61/t64/t51 业务区直接切分 |

t23 模板：`u8 pad + u32 rdui + u32 duni + u32 duni副本 + u8 pad = 14B`

## 四、各通道产物

| 通道 | 产物 | 状态 |
|---|---|---|
| b57 人员 | `scripts/b57_people_fields.py` + FIELD_COVERAGE(22 proven)/SCAN_FULL(658,011 行)/TEST_REPORT(13/13) | 已交付 |
| b58 表边界 | `scripts/b58_server_tables.py`（自测 15/15）+ SERVER_TABLE_BOUNDARIES.json（59 表：19 confirmed） | 已交付 |
| b59 schema 对齐 | `scripts/b59_schema_layout.py`（自测待修：缺 13 字节尾区模型） | 进行中 |
| b60 验证器 hook | 观测器 + 26 项离线自测 | **Frida 原生 abort 阻塞** |
| b61 保存 hook | 51 项自测 + 容器不兼容报告（4 处结构性差异） | **Frida 阻塞，已转离线分析** |
| b56 Terra CUA | 官方 3/3 验证 + FMF 重开 XML 字节一致 | **已完成，额度已停** |

## 五、剩余缺口

1. **62 张表无实体绑定** —— 多为关系表/元数据表，不必都有实体。
2. **23 张变长表** 未按行语法解析（t3/t9/t10/t24/t45/t12/t59 等）。
3. **字段级切分** 仅 t23 完整；其余表只到"业务区长度"。
4. **两个 hook 零真实命中**（Frida 在 Win10.0.28000 原生 abort）。
5. **无 L4 游戏验证**；用户此前"赛事出现"仍是用户反馈。

## 六、纪律

- 主树 `<work-root>\fm24` 未改动（git status 与初始快照一致）。
- 所有新增在独立工作树与 `scratch/dispatch_20261117/`。
- 不提交、不推送、不改共享 codec_tables/master.json/README。
- 未证内容一律标 candidate/unknown，不以分布相关命名。
