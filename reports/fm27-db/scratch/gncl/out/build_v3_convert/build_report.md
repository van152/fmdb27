# FM27 XML → FMF 验证报告

- 时间：2026-12-05 17:49:20
- 源文件：`<fm27-db>\scratch\gncl\out\GNCL_v3.xml`
- SHA-256：`1fdb3b0a4a51775d0127e801a27bb3cd145275ddbdf9d33e651f879bde662640`
- 结论：**FAIL**

## 真机结果

| 项目 | 结果 |
|---|---|
| 导入 XML/FMF | True |
| 准备规则 | True |
| 模拟 3 赛季 | True |
| 错误向量为空 | True |
| 结束年份 | 2029 |
| 耗时 | 17.4 s |

## 产物

- `.fmf`：`<fm27-db>\scratch\gncl\out\build_v3_convert\GNCL_v3.fmf`
  - 大小 1,400 B，kind `cbd6-clear`，变更 6 条
  - SHA-256 `70246afbc256d9068835debde396f6d5cea90d2ebcde3781a3c7ced88f37c02f`
  - 源 XML 变更 6 条 → 一致
- 已验证 `.xml`：`<fm27-db>\scratch\gncl\out\build_v3_convert\GNCL_v3.已验证.xml`（29,896 B）

## 体检发现

- `info` **INTL_ONLY_RULES**：files 为空但 international_rule_group.cup_comps 有 1 项国际赛事：纯国际赛事补丁的合法形态

## 产物回验

- 把生成的 `.fmf` 重新导入再跑一次：**FAIL**
