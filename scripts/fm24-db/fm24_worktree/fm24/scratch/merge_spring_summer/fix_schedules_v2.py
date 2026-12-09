# -*- coding: utf-8 -*-
"""把每个 leag 阶段里的两个 schedule record 合并为一个，用 break_periods 跳过 6 月。"""
from __future__ import annotations

import re
import sys

SRC = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v2.xml"
DST = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v3.xml"


def make_single_schedule(first_time: str) -> str:
    """构造单 schedule record：match_days Sat + break_periods 6月。
    缩进：schedule list=5 tabs, schedule record=6 tabs,
    schedule 字段=7 tabs, match_days list=7 tabs,
    match_days record=8 tabs, match_days 字段=9 tabs,
    break_periods list=7 tabs, break_periods record=8 tabs,
    start_date/end_date record=9 tabs, 其字段=10 tabs."""
    t5, t6, t7, t8, t9, t10 = "\t" * 5, "\t" * 6, "\t" * 7, "\t" * 8, "\t" * 9, "\t" * 10
    return (
        f'{t5}<list id="schedule">\n'
        f'{t6}<record>\n'
        f'{t7}<string id="check_clashes" value="domestic"/>\n'
        f'{t7}<list id="match_days">\n'
        f'{t8}<record>\n'
        f'{t9}<string id="day_of_week" value="sat"/>\n'
        f'{t9}<integer id="time" value="{first_time}"/>\n'
        f'{t8}</record>\n'
        f'{t7}</list>\n'
        f'{t7}<list id="break_periods">\n'
        f'{t8}<record>\n'
        f'{t9}<record id="start_date">\n'
        f'{t10}<unsigned id="id" value="1937007732"/>\n'
        f'{t10}<integer id="day_of_month" value="1"/>\n'
        f'{t10}<string id="month" value="jun"/>\n'
        f'{t10}<integer id="year" value="2000"/>\n'
        f'{t10}<integer id="time" value="0"/>\n'
        f'{t9}</record>\n'
        f'{t9}<record id="end_date">\n'
        f'{t10}<unsigned id="id" value="1701733492"/>\n'
        f'{t10}<integer id="day_of_month" value="30"/>\n'
        f'{t10}<string id="month" value="jun"/>\n'
        f'{t10}<integer id="year" value="2000"/>\n'
        f'{t10}<integer id="time" value="0"/>\n'
        f'{t9}</record>\n'
        f'{t8}</record>\n'
        f'{t7}</list>\n'
        f'{t6}</record>\n'
        f'{t5}</list>'
    )


def main() -> int:
    with open(SRC, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig")

    # Pattern: a schedule list containing exactly two schedule records, each with
    # <integer id="number_dates" value="7"/>, <record id="start_date">, <record id="end_date">
    # We match the whole <list id="schedule">...</list> block.
    pattern = re.compile(
        r'\t{5}<list id="schedule">\n'
        r'\t{6}<record>\n'
        r'\t{7}<string id="check_clashes" value="domestic"/>\n'
        r'\t{7}<integer id="number_dates" value="7"/>\n'
        r'\t{7}<record id="start_date">.*?</record>\n'   # start_date record
        r'\t{7}<record id="end_date">.*?</record>\n'     # end_date record
        r'\t{7}<list id="match_days">\n'
        r'\t{8}<record>\n'
        r'\t{9}<string id="day_of_week" value="sat"/>\n'
        r'\t{9}<integer id="time" value="(\d+)"/>\n'     # capture first time
        r'\t{8}</record>\n'
        r'\t{7}</list>\n'
        r'\t{6}</record>\n'
        r'\t{6}<record>\n'                                # second schedule record
        r'\t{7}<string id="check_clashes" value="domestic"/>\n'
        r'\t{7}<integer id="number_dates" value="7"/>\n'
        r'\t{7}<record id="start_date">.*?</record>\n'
        r'\t{7}<record id="end_date">.*?</record>\n'
        r'\t{7}<list id="match_days">\n'
        r'\t{8}<record>\n'
        r'\t{9}<string id="day_of_week" value="sat"/>\n'
        r'\t{9}<integer id="time" value="\d+"/>\n'
        r'\t{8}</record>\n'
        r'\t{7}</list>\n'
        r'\t{6}</record>\n'
        r'\t{5}</list>',
        re.S,
    )

    count = 0

    def repl(m):
        nonlocal count
        count += 1
        first_time = m.group(1)
        return make_single_schedule(first_time)

    new_text = pattern.sub(repl, text)

    if count != 4:
        print(f"ERROR: expected 4 schedule blocks to merge, found {count}")
        sys.exit(1)

    print(f"Merged {count} schedule blocks into single schedules with break_periods")

    # Verify no number_dates remains
    remaining = len(re.findall(r'<integer id="number_dates" value="7"/>', new_text))
    print(f"Remaining number_dates=7 entries: {remaining}")
    if remaining != 0:
        print("ERROR: some number_dates=7 entries remain")
        sys.exit(1)

    # Verify break_periods count
    bp_count = len(re.findall(r'<list id="break_periods">', new_text))
    print(f"break_periods lists added: {bp_count}")
    if bp_count != 4:
        print("ERROR: expected 4 break_periods lists")
        sys.exit(1)

    with open(DST, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write(new_text)

    print(f"Written: {DST} ({len(new_text.encode('utf-8-sig'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
