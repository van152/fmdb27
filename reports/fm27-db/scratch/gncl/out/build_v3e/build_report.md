# FM27 XML → FMF 验证报告

- 时间：2026-12-05 17:53:23
- 源文件：`<fm27-db>\scratch\gncl\out\GNCL_v3.xml`
- SHA-256：`1fdb3b0a4a51775d0127e801a27bb3cd145275ddbdf9d33e651f879bde662640`
- 结论：**FAIL**

## 真机结果

| 项目 | 结果 |
|---|---|
| 导入 XML/FMF | True |
| 准备规则 | False |
| 模拟 3 赛季 | False |
| 错误向量为空 | True |
| 结束年份 | None |
| 耗时 | 18.6 s |

## 产物

- 无产物

## 体检发现

- `info` **INTL_ONLY_RULES**：files 为空但 international_rule_group.cup_comps 有 1 项国际赛事：纯国际赛事补丁的合法形态
