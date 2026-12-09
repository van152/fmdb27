# 工具目录

通用工具实际存放在 **`<work-root>\tools`**（与 `fm24` 同级，供本目录下各项目共用）；
本仓库 `tools/` 下的六个子目录（`python/ pip-cache/ ghidra/ jdk21/ x64dbg/ procmon/`）
是指向该处的 Windows junction，因此脚本里的 `tools/python` 等相对路径照常可用。
完整清单与位置见 [TOOLS_INVENTORY.md](TOOLS_INVENTORY.md)，路径登记与哈希见 `../reports/manifest.json`。

## 分层

- **本机现有**：IDA Professional 9.4（IDALIB + Hex-Rays）、Python 3.12 + pefile/Capstone/NumPy
- **本项目下载**（仅装到通用工具目录，不做全局安装）：
  - `<work-root>\tools\python\`：zstandard 0.25.0（CPython 3.12 Windows x64 wheel，清华 PyPI 镜像）——只读解压 FM24 资源包的 Zstandard 分块
  - `<work-root>\tools\pip-cache\`：pip 下载缓存
  - `<work-root>\tools\ghidra\`、`jdk21\`、`x64dbg\`、`procmon\`：动态分析工具柜（见 TOOLS_INVENTORY.md；挂真机仍待用户授权）

## 约定

- 新下载的工具一律解压到 `<work-root>\tools` 并在 TOOLS_INVENTORY.md 登记；不装全局、不跑社区修改器 EXE。
- 工具本体不进 git（见 `.gitignore`），本目录只保留 `*.md` 清单与 junction。

## 历史

- "没有新增下载"指退役静态分析轮；Mod 路线轮新增见上文 python/、pip-cache/（原 MODDING_TOOLS.md 内容，2026-11-15 并入本文件后删除）。
