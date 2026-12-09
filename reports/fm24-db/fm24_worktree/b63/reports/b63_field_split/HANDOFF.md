# b63 固定表业务区字段切分 — HANDOFF

完成记录（shell 时间）：2026-11-17 18:37:46 +0800

## 交付物

- `scripts/b63_field_split.py` — 只读 client 表 CLI；`--help/--source-root/--out/--table/--entity/--selftest/--limit`。
- `reports/b63_field_split/FIELD_LAYOUTS.json` — 12 张目标表布局、schema 字段、已证锚点及 unresolved spans。
- `scratch/b63/PROGRESS.md` — 进度与检查点。

SHA-256：

- 脚本：`4aa6d7d80712d2f5e57484ebeb43cf58e3850ffa688f724062e671fe73d6d661`
- 布局 JSON：`07a1ad5487fe71d97ba2e2381fbbb6fb3d81bfe94d2bbf56a31d360891d53e35`
- 使用的工作树 `master.json` 与主树 schema SHA-256 均为 `7d57477e144d5359ccde64bb24b3ba7c640ef41738ed196eba8a38e792776eda`；未修改 schema。

## 可复现命令与真实退出码

以下命令均在本 worktree 执行；返回码来自实际 shell 记录：

```powershell
py -V:3.12 -I scripts/b63_field_split.py --help
# rc=0

py -V:3.12 -I scripts/b63_field_split.py --selftest
# rc=0：t23=1B、t56/t22=0B、t21=25B；合成身份尾区检查及 worktree 越界拒绝通过

py -V:3.12 -I scripts/b63_field_split.py --source-root "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm" --out reports/b63_field_split/FIELD_LAYOUTS.json
# rc=0：12 张目标表；semantic_business_fields_complete=2，byte_accounting_complete=4

py -V:3.12 -I scripts/b63_field_split.py --source-root "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm" --table 5 --limit 3 --out scratch/b63/limit3.json
# rc=0

py -V:3.12 -I scripts/b63_field_split.py --source-root "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm" --table 25 --entity competition --limit 32 --out scratch/b63/competition_limit32.json
# rc=0

py -V:3.12 -I -m py_compile scripts/b63_field_split.py
# rc=0

py -V:3.12 -I -c "import json,pathlib;d=json.loads(pathlib.Path('reports/b63_field_split/FIELD_LAYOUTS.json').read_text(encoding='utf8'));r={'field','offset','width','type','evidence_class','confidence','value_samples'};bad=[(k,f.get('field')) for k,t in d['tables'].items() for f in t['fields'] if not r<=f.keys()];print('missing_required_keys',bad);raise SystemExit(bool(bad))"
# rc=0；missing_required_keys=[]

py -V:3.12 -I scripts/b63_field_split.py --table 23 --out ../b63_escape_probe.json
# rc=2；错误为 --out 必须解析到当前 worktree 内
# 随后的 `test ! -e ../b63_escape_probe.json` rc=0（未创建越界文件）
```

JSON 必需键审计 (`field/offset/width/type/evidence_class/confidence/value_samples`) 对所有输出字段 rc=0。曾有一次早期默认运行 rc=2：master 用 `comp.xml`，脚本当时未支持 `competition` 别名；已修复，以上最终默认命令及显式 `--entity competition` 均 rc=0。

## 已证结果

### 结构与字段锚点

- 默认 2430 `client_db.dat` 全量扫描：12 张目标表；适用统一行模板的固定表逐行检查 `rdui == ordinal`、重复 duni、flag=0，并检查 DUNI 唯一。标准固定表均通过。未把 table_47 的纯尺寸整除视为行边界。
- t23：业务区 1B，offset 0 是全行恒 0 的 padding；schema 语言字段不在该行内；统一身份尾区逐行检查通过。
- t56：业务区 0B；身份尾区逐行检查通过。Schema 的 `Anti` 列只据“固定行无业务字节”标注不在该固定行区内；其是否在 auxiliary/其他层序列化未知。
- t22：业务区 0B、身份尾区结构通过；实体/schema 绑定仍 unknown，不据此宣称实体语义已解。
- t35：业务区 2B，两列均全表恒 0；只确认常量列，不命名语义。
- t2：`Clat@+1`、`Clon@+5`（绝对行偏移）分别通过全表 float/range 检查。`Cnti@+10` 按 nation 目标行数用最窄 1B 表示，保留 candidate（沿用 b47 的四个城市/国家锚点，未升级 confirmed）。
- t21：已知锚点复核通过：`Scti@+3` 4B、`Slat@+17` 4B、`Slon@+21` 4B；city 引用范围、经纬度范围全表无失败。
- t25：competition 外键按目标表规模采用最窄可行宽度：`ccti@+52` 1B、`cnti@+56` 1B、`cpcm@+64` 2B；依据 b47 命名锚点和目标表行数，全表有效值/NULL 检查均 0 invalid。其余业务字节仍 unresolved。
- t47：保存负证据。候选式 `25 + 2488×44 + 8` 成立，但最佳 `rdui` lane 仅 **4/2488**，最佳重复-u32 lane **625/2488**（仅 1722 个 distinct pairs）；拒绝该边界，31B 业务区仍仅为候选相对值。

### 覆盖数字（不要混淆）

- **固定 client 行业务区 schema 映射闭合：2 张**（t23、t56；t56 的 Anti 只确认不在固定行字节区，其他层的存储未知）。
- **固定行业务区字节完整记账：4 张**（t22、t23、t35、t56）；t22 没有实体绑定，t35 是常量但语义未知，所以此数不是“字段语义解出数”。
- 已命名非身份业务字段：8 个 confirmed 锚点（t2=2、t21=3、t25=3）；t2 `Cnti` 另有 1 个 candidate。
- unresolved：t5 21B、t6 3B、t19 32B、t0 64B、t21 剩余 13B、t25 剩余 110B、t2 未确认区域；t47 行界未证。

## 明确未完成 / 证据边界

**本轮没有满足“至少 3 张表的全部业务字段语义解出”验收线。** 只有 t23 与 t56 达到 schema/固定行语义完整；不能将空业务区表、未知实体 t22 或 t35 的恒零列伪报成已解字段。t5/t6/t0/t19 缺少足以命名业务槽的独立锚点；t47 缺可靠行身份验证。未知 span 均原样按偏移记录。

使用的 b47 已有外部/语义锚点按其既定证据等级复用；本脚本的全表字节检查属于结构验证，不是 Editor/游戏 L4。未启动游戏/Editor、未写安装库或其他 worktree、未提交/推送/合并。`scripts/README.md` 按任务硬约束未改，未运行会写该共享目录的 inventory 更新。

`--limit` 限制行检查与样本数；共享读取器仍将选中的压缩成员解到内存。扫描逐行进行、不构造整表 rows 列表；本次最大目标 table_2 解压 payload 为 2,420,621B。