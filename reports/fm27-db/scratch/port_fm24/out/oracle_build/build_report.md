# FM27 XML → FMF 验证报告

- 时间：2026-12-07 16:24:07
- 源文件：`<fm27-db>\scratch\port_fm24\out\GNCL_FM27_oracle.xml`
- SHA-256：`a1125d54a32a9ce1f450b020c83d0fbfec464ff12f0e9bb6ce8bbba21030d4e7`
- 结论：**FAIL**

## 真机结果

| 项目 | 结果 |
|---|---|
| 导入 XML/FMF | True |
| 准备规则 | True |
| 模拟 3 赛季 | True |
| 错误向量为空 | True |
| 结束年份 | 2029 |
| 耗时 | 69.0 s |

## 产物

- `.fmf`：`<fm27-db>\scratch\port_fm24\out\oracle_build\GNCL_FM27_oracle.fmf`
  - 大小 1,210 B，kind `cbd6-clear`，变更 6 条
  - SHA-256 `7b863762c5a74ec09a4ec8d634cca85f3ce451b03be5b90fe25b20b8b7c27feb`
  - 源 XML 变更 6 条 → 一致
- 已验证 `.xml`：`<fm27-db>\scratch\port_fm24\out\oracle_build\GNCL_FM27_oracle.已验证.xml`（18,453 B）

## 体检发现

- 无

## 产物回验

- 把生成的 `.fmf` 重新导入再跑一次：**FAIL**
