DONE type=fm24_sdk

交付物：scripts/t157_fm24_sdk.py（FM24 全库统一纯 Python 读写 SDK & CLI）

子系统连通性与实测样本详见 scratch/t157/out/sdk_selftest_report.json
（status=complete，12/12 子检查通过，退出码 0）。

CLI 用法：
  py -V:3.12 -B scripts/t157_fm24_sdk.py --help
  py -V:3.12 -B scripts/t157_fm24_sdk.py --selftest
  py -V:3.12 -B scripts/t157_fm24_sdk.py inventory
  py -V:3.12 -B scripts/t157_fm24_sdk.py lookup 28049320
  py -V:3.12 -B scripts/t157_fm24_sdk.py lookup "Harry Kane"

约束：原始 .dat 只读；未修改 reports/、scratch/t01/LEDGER.json 及既有脚本；所有路径经 fm24_config 派生，未硬编码绝对路径。
