# FM27 XML → FMF 验证报告

- 时间：2026-12-05 19:00:48
- 源文件：`<fm27-db>\scratch\gncl\out\GNCL_v5_rounds.xml`
- SHA-256：`2363bbe6d87be3eb664e4c6c4e65784bdd9c31aec0cfd8ce9ba2e8ae8670dcb5`
- 结论：**FAIL**

## 真机结果

| 项目 | 结果 |
|---|---|
| 导入 XML/FMF | True |
| 准备规则 | True |
| 模拟 3 赛季 | True |
| 错误向量为空 | True |
| 结束年份 | 2029 |
| 耗时 | 63.7 s |

## 产物

- `.fmf`：`<fm27-db>\scratch\gncl\out\build_v5_rounds\GNCL_v5_rounds.fmf`
  - 大小 1,407 B，kind `cbd6-clear`，变更 6 条
  - SHA-256 `57203694fa39b8796bd5461b6f9eea1a77cd97c55e16571f5c8d9054ac2989f2`
  - 源 XML 变更 6 条 → 一致
- 已验证 `.xml`：`<fm27-db>\scratch\gncl\out\build_v5_rounds\GNCL_v5_rounds.已验证.xml`（21,947 B）

## 体检发现

- 无

## 产物回验

- 把生成的 `.fmf` 重新导入再跑一次：**FAIL**
