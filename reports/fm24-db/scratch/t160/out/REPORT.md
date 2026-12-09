# t160: lang_db_2400.dat + lang_update_db.dat 双向修改重打包引擎

- status: **complete**
- 成员总数: 704 (2 个归档 × 22 语种 × 16 成员)
- 无损重编码 diff=0: 是
- 字节精确闭合: 是
- 变长译名修补: 全部生效
- 耗时: 123.26s

## 归档无损校验

| 归档 | 文件 | 成员 | diff=0 | byte-exact | SHA-256 |
|---|---|---:|---:|---:|---|
| `lang_db_2400` | `<work-root>\fm24\input\lang_db_2400.dat` | 352 | 352 | 352 | `66f05b9049971440...` |
| `lang_update_db` | `<fm24-db>\scratch\data\lang_update_db.dat` | 352 | 352 | 352 | `fa2608e89b96fcae...` |

## 变长译名修补前后回读对比

| 语言ID | 表类型 | DBID | 槽位 | 修改前 | 修改后 | 匹配 |
|---:|---:|---:|---:|---|---|---:|
| 1000002 | 21 | 600 | 0 | 迪恩考特球场 | 测试球场 | 1 |

- 重打包文件: ['<fm24-db>\\scratch\\t160\\out\\lang_db_2400_patched.dat', '<fm24-db>\\scratch\\t160\\out\\lang_update_db_patched.dat']
- 所有补丁精确生效: True

- 总耗时: 123.26s  pass=True
