# -*- coding: utf-8 -*-
import hashlib
import io
import os

V2 = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v2.xml"
ORIG = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
V1 = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


lines = [
    "FM24 合并春夏 v2 补丁报告",
    "=" * 40,
    "",
    "输入(原始,未改动): " + ORIG,
    "  sha256 " + sha(ORIG) + "  size " + str(os.path.getsize(ORIG)),
    "中间版本 v1: " + V1,
    "  sha256 " + sha(V1) + "  size " + str(os.path.getsize(V1)),
    "输出 v2: " + V2,
    "  sha256 " + sha(V2) + "  size " + str(os.path.getsize(V2)),
    "",
    "v2 相对 v1 的唯一变化:",
    "  - 删除 40 条孤儿 db_changes 记录(共 436 行),全部属于已删除的夏季阶段:",
    "    * 4 个夏季命名竞赛(X 夏季赛)各 8 条属性行 = 32 条",
    "    * 4 个夏季存储竞赛各 1 条 ccti 行 = 4 条",
    "    * 4 个夏季命名竞赛的 ADDR 注册行 = 4 条",
    "  - 其余内容逐字节一致(v1 与 v2 语义 diff: 1 个 db_changes 汇总记录 / 104 字段)",
    "",
    "合并后的结构:",
    "  LEC/LPL/LCK/OCT 各仅有 1 个 stage=leag, number_rounds=2, 8 队",
    "  每个 leag 有 2 个 schedule, 各 7 个日期:",
    "    Apr 1 - May 31 / Jul 1 - Aug 31",
    "  stage 描述: LEC/LPL/LCK/OCT 联赛",
    "  父竞赛 130932: hidd / pion / mids / knoc",
    "    mids: 0 条 requirements, 32 队(6 月 3/10/17/21/28 日比赛保留)",
    "    knoc: 4 条 requirements, 全部 stage=leag",
    "  已无 stage=summ 引用、无“夏季赛/Summer”文本、无夏季竞赛 ID",
    "  db_changes: 10,957 条(v1 为 10,997 条)",
    "",
    "验证:",
    "  fmedit validate --tests db: 0 errors, 120 warnings",
    "  (原始 0 errors / 124 warnings; 减少的 4 条均为被删夏季阶段的 ranking_levels 类型不匹配)",
    "  db_changes audit: 0 errors, 3 warnings(与原始相同)",
    "  database_test_mirror: 4 applicable / 7 N/A, 0 errors",
    "  文件编码: UTF-8 BOM; 换行: 全部 CRLF",
    "",
    "注意:",
    "  - 6 月没有联赛赛程,但现有季中赛(mids)仍会在 6 月 3-28 日进行。",
    "  - 静态校验不能替代官方 FM24 编辑器/游戏内的赛程生成测试。",
    "  - 未覆盖原始文件;如需安装,请手动复制 v2 到 editor data 目录。",
    "",
]

report = r"<work-root>/fm24/scratch/merge_spring_summer/patch_report_v2.txt"
with io.open(report, "w", encoding="utf-8", newline="\r\n") as fh:
    fh.write("\n".join(lines))
print(report)
print("\n".join(lines))
