# t158 L4 真机加载验证预备包 — 构建报告

- 生成时间：2026-11-24T18:19:55
- 产出目录：`<fm24-db>\scratch\t158\out`
- L4 状态：`0`（预备态：未在 FM24 真机/编辑器上执行加载验收，L4=0）

## 构建摘要
- t140 dat 补丁：10 处突变，
  t133 纯 Python 回读 79/79 表闭合，
  editor.exe 机器码 10/10 目标通过，
  Kane 复盘 通过，
  综合检查点 69/69
- t155 hist 补丁：6 档案块级无损=True，
  外科手术 2 条全部验证通过
- L3 预检：全部通过
- UI 锚点：5 处（A1..A5），原值 vs 改后值已在构建期实测断言

## 交付物
- `scripts/t158_l4_prep_kit.py`（--help/--build/--selftest）
- `<fm24-db>\scratch\t158\out/l4_prep_manifest.json`（machine-readable，status=complete, L4=0）
- `<fm24-db>\scratch\t158\out/L4_CHECKLIST.md`（真机步骤、核对表、一键回滚）
- `<fm24-db>\scratch\t158\out/REPORT.md`（本文）
- `<fm24-db>\scratch\t158\out/DONE.md`（首行 `DONE type=l4_prep_kit`）

## 边界与约束
- 未启动游戏或编辑器进程；未修改 `Z:\`、`scratch/data`、`reports/`、`scratch/t01/LEDGER.json`。
- 所有路径经 `fm24_config` 统一管理；输出落 `scratch/t158/out`。
- `l4_staging/` 为可安全拷贝到真机测试库的最小化补丁包，不含原游戏目录文件的原样副本（除 pl_hist_index/id 逐字节拷贝外）。

