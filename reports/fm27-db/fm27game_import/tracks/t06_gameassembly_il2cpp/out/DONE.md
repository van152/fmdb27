# T06 完成清单

全部交付物已写入 `<fm27game>`。

## 产物

- `lib/usym_parser.py` — Unity USYM `sym-` v2 完整解析器（24B 头 / 24B 记录 / NUL 字符串表；
  `array` 紧凑存储 3,635,421 条记录，支持 `lookup` / `namespace_stats` / `source_tree`）。
- `lib/il2cpp_v39.py` — v39 metadata + PE32+ + USYM 联合查询 API
  （`MetadataV39` / `PEImage` / `UnityFrontend`）。
- `tracks/t06_gameassembly_il2cpp/out/usym_architecture.json` — USYM 格式、统计、命名空间、
  源码目录树、地址→符号样例。
- `tracks/t06_gameassembly_il2cpp/out/native_bridge_full.json` — PE 节表/373 导出/15 个导入 DLL、
  108 个原生方法、109 个自动生成编组类型、反向 P/Invoke 委托、字符串证据。
- `tracks/t06_gameassembly_il2cpp/out/subsystems_dump.json` — Match / Tactics(32 枚举) /
  UI-Skin(160 类) / Database(200 类) 四大子系统。
- `tracks/t06_gameassembly_il2cpp/out/REPORT.md` — 中文取证报告。
- `scripts/t06_verify.py` — `--build` / `--selftest` 验证器。

## 验证

```
py -V:3.12 -B scripts/t06_verify.py --build     # RC=0
py -V:3.12 -B scripts/t06_verify.py --selftest  # RC=0
```

`--selftest` 实测输出：

```
T06 SELFTEST PASS
  USYM v2 3,635,421 records (3,493,256 mapped to methods); metadata v39: 20,104 types / 143,695 methods
  PE exports 373; native methods 108; tactics enums 32
```

## 红线遵守

- 只读访问 `<steam-lib>\steamapps\common\Football Manager 27`；
- 未启动 `fm.exe`，未附加调试器，未对 `game_plugin.dll` 脱壳或绕过反作弊；
- 全部输出位于 `<fm27game>` 内；Python 全程 `py -V:3.12 -B`；
- 未修改共享 `lib/afe_codec.py` / `lib/fm27_config.py` 及其他 Track 文件。
