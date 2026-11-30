# W3-12 — `people_db.dat`（701,095 行 / 445 MB）与 `basic_people_db.dat` 位级无损重编码 + 球员属性修改回写验证

> **目标**：接力刚刚 100% 验收提交的 `EXT-1`（`scripts/ext1_people_pure_py.py` 与 `scripts/ext1_basic_people.py` 已实现 701,095 行 `diff == 0` 零误差解码），补齐 **FM27 人物库位级无损回写闭环**：
> 1. **Stage 1**：`people_db.dat` 全部 701,095 行（445,113,621 B + 28B footer）与 `basic_people_db.dat` 全部 701,095 行（58,444,216 B）解码后逐字段重编码，**解压明文 SHA-256 逐字节相等（`diff == 0`）**，并完成 `.dat` 容器 Zstd 重打包与独立回读验证；
> 2. **Stage 2**：实改 3 名代表人物（如顶级现役球员的 `PDxx` 54 项核心属性与 CA/PA、1 名女足球星、1 名主教练的非球员属性），重编码后通过 **纯 Python 解码器 + FM27 `editor.exe` Unicorn `slot[17]` 机器码双路独立回读验证**！

## 0. 严格纪律与路径边界

1. **外部只读目录绝对零写入**：严禁修改 `<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>/fm27main`。
2. **禁止启动 `editor.exe` / `fm.exe`**（仅离线解码/编码 + Unicorn 仿真验证，L4=0）。
3. **禁止修改其他任务的文件**（不要改动 `scripts/ext1_*.py`！只读导入复用它们，所有新代码写入 `scripts/w3_12_people_roundtrip.py`，所有输出写入 `scratch/w3_12_people_roundtrip/`）。
4. **复用已提交的稳定模块**：
   - `scripts/fm27_config.py`
   - `scripts/ext1_people_pure_py.py`（701,095 行 `people_db.dat` `diff==0` 解码器）
   - `scripts/ext1_basic_people.py`（701,095 行 `basic_people_db.dat` `diff==0` 解码与重建器）
   - `scripts/ext1_people_attributes_l3.py` & `reports/ext1_people_l3_schema.json`（54 项 `PDxx` 偏移与 37 项 `NDxx` 偏移）
   - `scripts/ext1_people_unicorn.py`（FM27 `editor.exe` Unicorn `slot[17]` 原生机器码读表校验器）

---

## 1. 核心技术要求

### 1.1 Stage 1 — 全量 701,095 行位级无损重编码（`diff == 0`）
- 核查 `scripts/ext1_people_pure_py.py` 对每种 `person_type`（1, 2, 3, 4, 5）的字段解析逻辑，实现对应的**精确逐字段二进制编码器 `encode_person_row(row)`** 与整库重建器（注意性能与内存：流式/分块写 `bytearray` 或流式计算 `hashlib.sha256()`，不要一次性把 701,095 个大 Python dict 全塞进内存导致 OOM！）。
- 验证：
  - `people_db.dat` 解压明文（445,113,621 B）：全量 701,095 行 + 28B footer 逐行解码再重编码，**SHA-256 与原解压流 100% 逐字节一致（`diff == 0`）**；
  - `basic_people_db.dat` 解压明文（58,444,216 B）：全量 701,095 行 + footer 重编码 **SHA-256 逐字节一致（`diff == 0`）**；
  - 探测原盘 `people_db.dat` / `basic_people_db.dat` 12B `tad.` 容器头 + Zstd 帧参数，验证 `.dat` 容器重打包后可被完整解压且解压明文 SHA-256 100% 一致（若压缩参数可复现原 `.dat` 文件逐字节一致则同时记录 `container_byte_exact=True`，否则诚实记录 `payload_byte_exact=True` 与体积对比）。

### 1.2 Stage 2 — 真实人物属性实改 + 双路独立回读（含 Unicorn `slot[17]`）
- 在 `scratch/w3_12_people_roundtrip/out/patched/` 写出修改后的 `people_db_patched.dat` 与 `basic_people_db_patched.dat`，至少实施 3 处真实字段修改：
  1. 某顶级现役球员（type=2，如前 5,000 行内知名球星）：修改 69B 属性块中的至少 2 项核心属性（例如射门/速度等 `PDxx` 字节）与 CA/PA；
  2. 某女足球星或兼任人物（type=2 或 3）：修改属性或标量字段；
  3. 某非球员/主教练（type=1）：修改至少 1 项核心教练属性（`NDxx` 字节）。
- **双路独立回读验证**：
  - 路径 1：纯 Python 解码器全量独立回读修改后的 `.dat` 档案，断言 `701,095` 行 `diff == 0`，仅被修改的目标行/目标字节发生变化，其余 701,092+ 行与原始字节 100% 逐字节一致；
  - 路径 2：复用 `ext1_people_unicorn.py` 喂入修改后的 `people_db` 流（覆盖包含目标修改行的前 N 行），确认 **FM27 `editor.exe` 真实机器码 `slot[17]` 无崩溃、零边界偏移读回修改后的记录**！

---

## 2. 交付物与验收标准

1. 主脚本：`scripts/w3_12_people_roundtrip.py`
   - 支持 `--help`、`--build`、`--selftest`（全部路径经 `fm27_config` 派生，严禁硬编码绝对路径）。
   - 提供干净可导入 API：
     - `encode_person_row(row)`
     - `verify_people_roundtrip(...)`
     - `patch_people_db(...)`
2. 产物目录：`scratch/w3_12_people_roundtrip/out/`
   - `people_roundtrip_summary.json`（含 Stage 1 全量 701,095 行原始/重编码 SHA-256、耗时、各 type 计数、Stage 2 修改前后对照与 Unicorn 回读结果）
   - `REPORT.md`（中文详细报告，附 3 名实改人物修改前后对照表与内存/耗时实测）
   - `DONE.md`（机器可读总结：`DONE type=w3_12_people_roundtrip`、`status=complete`、全量指标）
3. 验收命令：
   ```powershell
   py -V:3.12 -B scripts/w3_12_people_roundtrip.py --build
   py -V:3.12 -B scripts/w3_12_people_roundtrip.py --selftest
   ```
