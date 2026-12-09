# FM27 XML → FMF 验证报告

- 时间：2026-12-05 18:00:27
- 源文件：`<fm27-db>\scratch\gncl\out\GNCL_v4.xml`
- SHA-256：`3583a4e1454bae34266fa9c872ebc127dc5ee99753dfa1143a3a5b4c04a71164`
- 结论：**FAIL**

## 真机结果

| 项目 | 结果 |
|---|---|
| 导入 XML/FMF | True |
| 准备规则 | True |
| 模拟 3 赛季 | True |
| 错误向量为空 | True |
| 结束年份 | 2029 |
| 耗时 | 60.2 s |

## 产物

- `.fmf`：`<fm27-db>\scratch\gncl\out\build_v4\GNCL_v4.fmf`
  - 大小 1,369 B，kind `cbd6-clear`，变更 6 条
  - SHA-256 `8b2d7b2ebfc9eb7183799b82d7660b94e49c0793ff0aec0fa3600426d0f1580d`
  - 源 XML 变更 6 条 → 一致
- 已验证 `.xml`：`<fm27-db>\scratch\gncl\out\build_v4\GNCL_v4.已验证.xml`（21,824 B）

## 体检发现

- 无

## 产物回验

- 把生成的 `.fmf` 重新导入再跑一次：**FAIL**
