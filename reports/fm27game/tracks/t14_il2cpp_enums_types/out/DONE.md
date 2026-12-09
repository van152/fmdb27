# T14 DONE

- 状态：完成，`py -V:3.12 -B scripts/t14_verify.py --selftest` 退出码 **RC=0**。
- 数据源：`<steam-lib>\steamapps\common\Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat`
  （只读；SHA-256 `a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd`）。
- 新增：`lib/il2cpp_enums.py`、`scripts/t14_verify.py`。
- 产物：`all_fm_si_enums.json`、`tactics_match_enums.json`、
  `core_structs_fields.json`、`REPORT.md`、本文件。
- 核心结果：破解 T7 `dataIndex:u32@6` 与 T8 压缩整数 + zigzag；
  14 个标准枚举 139/139 成员铁证通过；2,143 个枚举 / 19,340 个成员全部实证解码；
  FM/SI 枚举 230 个；桥接结构体 800 个。
- 未修改 T06 已验证接口；未启动游戏、未接触 Denuvo。
