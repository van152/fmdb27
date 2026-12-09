# t157 — FM24 全库统一纯 Python 读写 SDK & CLI

交付脚本：`scripts/t157_fm24_sdk.py`  
产出目录：`scratch/t157/out/`（`sdk_selftest_report.json`、`REPORT.md`、`DONE.md`）

本 SDK **不重写底层二进制解析器**，仅通过 `import` 复用既有子模块并统一成顶层入口：
- `fm24_config`：统一路径/依赖（所有路径由此派生，未硬编码 `D:\` / `Z:\`）
- `t133_fm24_reader_v2` (+ `t112_fm24_reader.Archive`)：世界库 79 表只读解码 + footer 闭合
- `t138_people_pure_py`：人物库 `people_db.dat` 658,011 行纯 Python 解码
- `t143_lang_db`：22 语种语言库 UID 联合与中文译名
- `t152_warehouse_v2`：SQLite 數仓查询（basic_people / clubs / star_players / manager_attributes / lang_zh_cn / career_history_summary）
- `t155_history_roundtrip`：6 个历史库位级双向无损回写
- `t140_fm24_roundtrip`：双向回写（Stage1 SHA-256 位级回环 / Stage2 FMF 重打包 / editor.exe 机器码回读）

只读输入：原始 `.dat` 一律只读；未修改 `reports/`、`scratch/t01/LEDGER.json` 及既有脚本。

---

## 1. Python API

```python
from t157_fm24_sdk import FM24Database

db = FM24Database()  # 所有子系统延迟加载，首次访问才初始化

# --- 延迟子系统句柄 -------------------------------------------------
db.world        # t133 世界库 79 表（records/specs/l3/archive_cls）
db.people       # t138 人物库模块句柄
db.lang         # t143 语言库模块句柄
db.warehouse    # t152 SQLite 數仓只读连接（需先用 t152 --build 构建）
db.history      # t155 历史库模块句柄
db.roundtrip    # t140 双向回写模块句柄

# --- 全库 13 档案健康体检 ------------------------------------------
rep = db.inventory()
# {"status":"complete","archives_total":13,"archives_ok":13,
#  "archives":[{"archive":"server_db.dat","closed":59,"detail":"59/59 表 footer 闭合"}, ...]}

# --- 跨库聚合查询 --------------------------------------------------
# 数字按 uid 精确；文本跨表模糊中/英译名
rep = db.lookup("28049320")   # Harry Kane
rep = db.lookup("Harry Kane")
# 返回 {"query","kind","entities":[{"uid","source","tables","rows","localizations",...}],
#       "subsystems":{...},"elapsed_ms":...}

# --- 全面自检 ------------------------------------------------------
rep = db.selftest()
# {"status":"complete","overall_pass":True,"passed":12,"failed":0,
#  "checks":[{"name":"t133 registry","ok":true,...}, ...]}
db.write_selftest_report(rep)  # 写 scratch/t157/out/sdk_selftest_report.json
```

### 延迟加载说明
`FM24Database.__init__` 只创建目录句柄，不打开任何 `.dat`、不连接 SQLite。首次访问 `.world` / `.people` / `.lang` / `.warehouse` / `.history` / `.roundtrip` 时才加载对应子模块，缺失依赖时抛 `FM24SDKError`（诚实失败，不吞错误）。

---

## 2. CLI

```
py -V:3.12 -B scripts/t157_fm24_sdk.py {inventory|lookup|selftest} [--selftest]
```

| 子命令 | 说明 | 退出码 |
|---|---|---|
| (无参数) / `--help` | 打印帮助 | 2 |
| `inventory` | 全库 13 档案健康体检（JSON） | 0 complete / 1 partial |
| `lookup <uid_or_name>` | 跨库聚合查询：数字=uid，文本=中/英译名 | 0 |
| `selftest` / `--selftest` | 全面自检所有子模块集成，并写 `sdk_selftest_report.json` | 0 pass / 1 fail / 2 usage |

示例：
```
py -V:3.12 -B scripts/t157_fm24_sdk.py --selftest
py -V:3.12 -B scripts/t157_fm24_sdk.py inventory
py -V:3.12 -B scripts/t157_fm24_sdk.py lookup 28049320
py -V:3.12 -B scripts/t157_fm24_sdk.py lookup "Harry Kane"
```

### 退出码语义
- `0`：成功 / 全部通过
- `1`：校验失败（部分子系统未闭合或自检未通过）
- `2`：用法错误或致命错误

---

## 3. 实测摘要（selftest）

- t133 世界库：79/79 表注册，server/8 单表 footer 闭合
- t138 人物库：合成语法回环 5/5 通过；全表 658,011/658,011 行 EOF 闭合
- t143 语言库：合成 UTF-8/NULL/变长控制通过；lookup(8) 命中 7 条本地化
- t152 數仓：integrity_check ok；basic_people 658,011 / clubs 84,259 / lang_zh_cn 152 / manager_attributes 680 行
- t155 历史库：block-level lossless
- t140 双向回写：79/79 表闭合，editor.exe 10/10 + Kane 回读，检查点 69/69

详见 `scratch/t157/out/sdk_selftest_report.json`（`"status":"complete"`）。
