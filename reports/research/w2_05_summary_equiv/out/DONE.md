DONE type=w2_05

- summary.dat：36 B 头 + 32 个 body + 32,765 B 尾块
- 原文件 SHA-256：b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841
- 字段级重组 SHA-256：b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841
- 字节级闭合：PASS diff==0（diff=0 B）
- 有类型字段：481,597 B；held/unknown opaque：5,235,575 B
- editor.exe RTTI：2530 总计 / 501 @db； game_plugin.dll RTTI：6352 总计 / 715 @db
- DATABASE_TABLE 工厂类：editor 61 / plugin 61； 交集 61 张
- DATABASE_SUMMARY 单例：editor=True, plugin=True
- 判断：L3 部分同源：DATABASE_TABLE RTTI 表集合完全一致; DATABASE_SUMMARY 单例 RTTI 两侧均存在。

产出：summary_l3_schema.json、game_vs_editor_equiv.json、REPORT.md、DONE.md
只写 scripts/w2_05_*.py 与 scratch/w2_05_summary_equiv/，未修改其他任务文件；L4=0。
