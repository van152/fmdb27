# t159 — Wave 15 增量回归矩阵

- 生成时间：2026-11-24T10:35:37Z
- 产出目录：`<fm24-db>\scratch\t159\out`
- Wave 15 就绪脚本：9
- Wave 15 通过：9/9
- 联合检查（check_repo + t145 --cached）：全部通过
- 受保护路径 SHA-256 未变：是
- 总体：PASS

## Wave 15 脚本明细

| 脚本 | 就绪标记 | --help | --selftest | 通过 |
|---|---|---|---|---|
| `scripts\t149_edfx_upstream.py` | edfx_verdict.json | PASS | PASS | PASS |
| `scripts\t150_remaining_tables_semantics.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t151_people_roundtrip.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t152_warehouse_v2.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t153_special_members_catalog.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t154_cross_archive_audit.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t155_history_roundtrip.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t157_fm24_sdk.py` | DONE.md | PASS | PASS | PASS |
| `scripts\t158_l4_prep_kit.py` | DONE.md | PASS | PASS | PASS |

## 联合检查
- check_repo.py：PASS (<unknown>:3: SyntaxWarning: invalid escape sequence '\i')
- t145_final_regression.py --cached：PASS (t145 --cached: PASS (24/24, generated=2026-11-24T03:39:54Z, cached only; protected check skipped — use --selftest for a real run))

## 受保护路径守卫
- reports/ 与 scratch/t01/LEDGER.json SHA-256 回归前后：逐字节一致

## 交付物
- `scripts/t159_wave15_regression.py`
- `<fm24-db>\scratch\t159\out/wave15_regression_matrix.json`（status=complete）
- `<fm24-db>\scratch\t159\out/REPORT.md`（本文）
- `<fm24-db>\scratch\t159\out/DONE.md`（首行 DONE type=wave15_regression）
