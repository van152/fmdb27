# 球场边角看台批量脚本原型

## 范围与运行

`scripts/batch_corner_stands.py` 是第一个管线集成产品：从 DBID 查询原始 `server_db.dat/table_21` 的 8 个 Ssds 槽位，按 SI 官方 `lsop=1` 单字段更新形状生成 records JSON，再运行 DBC encoder、AFE writer、解密/重解码、validator v3 和 `editor_diff.py`。

```powershell
python -I scripts\batch_corner_stands.py --config reports/editor_gen/corner_stands_config.json
```

配置文件可列出多个 `stadiums`，也可用 `--dbids` 或 `--dbids-file` 指定 ID。`defaults` 支持 `slots`、`capc` 以及 `exis/iuse/seat/roof/rofs/tunn/tclo/reno` 布尔值；单个 stadium 可覆盖这些值、名称和输出 stem。默认槽位是 `indx=4..7`。当前脚本只读数据库文件，所有报告、DBC、FMF 和 staging 文件写在工作区 `reports/editor_gen/`、`reports/editor_fmf/generated/`。

## 原型：大庆球场 DBID 23318212

- `lookup()` 在 `server_db.dat` 的 table 21 命中 row/rdui `18795`；坐标交叉验证为 `Slat=46.4594841`、`Slon=125.1864014`。
- DBID 按 repeated-u32 规则扩展：`23318212 | (23318212 << 32) = 100150957964512964 = 0x0163CEC40163CEC4`；小端字节为 `c4 ce 63 01 c4 ce 63 01`。这与官方 DBC 的 `duni` 相等。
- 服务器表行偏移 `3,401,909`，Ssds 槽区为 row 内偏移 `64`。8 个槽位均为空：`capc=0, exis=false, iuse=false, seat=false`；原 flags `0x14` 表示 `roof=true`，其余侧标志为 false。
- 原型配置启用 `indx=4..7`，每槽目标 `capc=3000, exis=true, iuse=true, seat=true, roof=false`。五个值均与原值不同，因此生成 **20 条记录**（每槽每字段一条），而非插入 4 个新 list item。
- 每条均为 table type 21、property `1400071283`（`Ssds`）、`lsop=1`，`new_value/id` 指定一个 item 字段，`new_value/olvl` 使用该槽位查询到的**原始 12 字段快照**。`srev=3569` 取自该目标字段在官方参考中的众数；`iudr` 使用确定性 hash 派生以保持可重复，`db_random_id` 的生成/唯一性语义仍未完全确认。
- `capc=3000` 是本原型的试验值（在观测到的 DBC uint16 表示范围内），不代表已验证的推荐容量。

## 官方形状自检

参考 `reports/editor_fmf/dbc_decoded/Stadium improvements.json`：16,024 条总记录中有 **15,319 条 Ssds**；这些记录全部使用相同形状：

- 外层 raw 字段顺序：`yttd/inud/ytrp/lvwn/srev/iudr`
- `new_value` 顺序：`  di/ulav/posl/lvlo`（逻辑字段 `id/valu/lsop/olvl`）
- `olvl` 固定 12 字段顺序：`indx,capc,cond,sage,exis,iuse,tclo,seat,roof,rofs,tunn,reno`

生成后经 encoder 输出 DBC、解密并重新 decode，20/20 记录的上述序列及 12 字段快照均通过一致性断言。直方图和每槽修改清单见：

- `reports/editor_gen/batch_corner_stands/大庆球场-23318212/shape_audit.json`
- `reports/editor_gen/batch_corner_stands/大庆球场-23318212/change_audit.json`

## 产物与验证结果

- records JSON（可直接交给 encoder）：`reports/editor_gen/batch_corner_stands/大庆球场-23318212/大庆-边角看台-proto.json`
- canonical DBC：`reports/editor_fmf/generated/batch_corner_stands/大庆-边角看台-proto/encoded/大庆-边角看台-proto.dbc`
- FMF：`reports/editor_fmf/generated/大庆-边角看台-proto.fmf`（720 bytes，1 个 DBC 成员）
- writer round-trip：`reports/editor_fmf/generated/大庆-边角看台-proto.fmf.verification.json`；本地解析 archive 并解密后，成员内容与编码出的 DBC 逐字节一致。
- DBC 从 FMF 解密再 decode 后消费完整 payload，record tree 与 records JSON 相同；详情见 `pipeline_report.json`。
- v3：`validation_v3.json` 为 **PASS_WITH_WARNINGS，0 ERROR**；20/20 行被分类为 `update_item_field`。唯一 WARNING 是已知的 `Ssds debug_only=true`，实际编辑可能要求 Debug editor 会话。`editor_data_common.META_FIELD_IDS` 同步补入 DBC envelope 字段 `olvl`，避免把它误报为未知业务字段。
- 回归：`reports/qa/fixtures/ssds_corner_add.xml` 仍为 **FAIL，1 ERROR**：`db_change_add_to_no_add_list`（`insert_new_item` 形状）；报告 `reports/editor_gen/batch_corner_stands/regression_ssds_corner_add_v3.json`。
- `editor_diff.py` 语义差异：`semantic_diff.md/json` 对 lookup 的槽位快照与请求目标状态作对照，1 个 stadium record、**20 个 changed fields**。这两个 XML 是从 DB 查询和配置生成的状态投影，`editor_diff` 不会直接解析 `.dbc/.fmf`。
- 汇总：`reports/editor_gen/batch_corner_stands/batch_report.json`。

v3 校验输入 `validator_projection.xml` 是从**解密后重新 decode 的 DBC 记录**投影出的 XML，只用于现有 XML validator 的 db_changes/schema 审计；不是游戏导出的实际 XML，也不代替二进制 round-trip 验证。`editor_diff` 同样使用 table_21 原状态与目标状态的 XML 投影。

## 未验证事项与限制

- 未启动 FM24/Pre-Game Editor；FMF 是否能被实际加载、保存及应用，**留给用户实测**。
- `Ssds` 被 schema 标记为 `debug_only`；v3 的无 ERROR 不等于普通模式一定允许编辑。
- `capc=3000`、模态 `srev` 和确定性 `iudr` 是有来源的原型决策；对引擎端容量上限、版本字段及 random ID 语义尚无运行时验证。
- table_21 原始槽位解码依赖已验证的 server row layout 与 flags 位定义；本脚本遇到 lookup 缺失、槽位不完整、旧值超出 DBC 表示范围或官方参考形状变化时会停止，而不猜测编码。
- 没有写入游戏目录或用户 Documents；新 FMF 及所有中间产物仅在 `reports/` 工作区。
