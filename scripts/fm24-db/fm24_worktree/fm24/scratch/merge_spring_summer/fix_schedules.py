# -*- coding: utf-8 -*-
"""合并两个 schedule 记录为一个，使用 break_periods 跳过 6 月。"""
from __future__ import annotations

import io
import re
import sys

SRC = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v2.xml"
DST = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v3.xml"

# region comp DBID -> (DBID of storage comp for cross-check)
REGION_DBIDS = {
    "1002872": "LEC",
    "1002873": "LPL",
    "2000341001": "LCK",
    "2000341002": "OCT",
}


def main() -> int:
    with open(SRC, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig")

    # Sanity: BOM and CRLF
    assert raw.startswith(b"\xef\xbb\xbf"), "source missing UTF-8 BOM"
    assert b"\r\n" in text.encode("utf-8"), "source missing CRLF"

    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    fixed = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.rstrip("\r\n")

        # Detect start of a stage record that is type=league (leag stage)
        if stripped == "\t\t\t<record>":
            # Look ahead to see if this is a leag stage block
            block_end = None
            depth = 1
            j = i + 1
            while j < len(lines) and depth > 0:
                s = lines[j].rstrip("\r\n")
                if s == "\t\t\t<record>":
                    depth += 1
                elif s == "\t\t\t</record>":
                    depth -= 1
                    if depth == 0:
                        block_end = j
                        break
                j += 1

            if block_end is not None:
                block = lines[i:block_end + 1]
                block_text = "".join(block)
                # Check if this is a leag stage (has <string id="id" value="leag"/>)
                if '<string id="id" value="leag"/>' in block_text:
                    # Check if it has two schedule records
                    sched_starts = [m.start() for m in re.finditer(r'<list id="schedule">', block_text)]
                    if len(sched_starts) == 1:
                        sched_text = block_text[sched_starts[0]:]
                        # Count schedule records inside
                        sched_record_count = sched_text.count('<record>')
                        # A schedule with match_days/start_date/end_date structure:
                        # <record> ... <integer id="number_dats" ...> ... <record id="start_date"> ... </record> ...
                        if '<integer id="number_dates" value="7"/>' in sched_text:
                            # This is our target: merge two schedules into one with break_periods
                            new_block = merge_schedules(block_text)
                            out.append(new_block)
                            i = block_end + 1
                            fixed += 1
                            continue

        out.append(line)
        i += 1

    result = "".join(out)
    if fixed != 4:
        print(f"WARNING: expected to fix 4 leag stages, fixed {fixed}")
    else:
        print(f"Fixed {fixed} leag stages")

    # Verify no number_dates/start_date/end_date remain in schedule context
    remaining = len(re.findall(r'<integer id="number_dates" value="7"/>', result))
    print(f"Remaining number_dates=7 entries: {remaining}")

    with open(DST, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write(result)

    print(f"Written: {DST} ({len(result.encode('utf-8-sig'))} bytes)")
    return 0


def merge_schedules(block_text: str) -> str:
    """Replace two schedule records (Apr-May + Jul-Aug) with one schedule
    spanning Apr-Aug with a break_period for June."""
    # Find the schedule list
    sched_list_start = block_text.index('<list id="schedule">')
    sched_list_end = block_text.index('</list>', sched_list_start) + len('</list>')

    # Build the new single schedule
    new_schedule = '''<list id="schedule">
			<record>
				<string id="check_clashes" value="domestic"/>
				<list id="match_days">
					<record>
						<string id="day_of_week" value="sat"/>
						<integer id="time" value="1130"/>
					</record>
				</list>
				<list id="break_periods">
					<record>
						<record id="start_date">
							<unsigned id="id" value="1937007732"/>
							<integer id="day_of_month" value="1"/>
							<string id="month" value="jun"/>
							<integer id="year" value="2000"/>
							<integer id="time" value="0"/>
						</record>
						<record id="end_date">
							<unsigned id="id" value="1701733492"/>
							<integer id="day_of_month" value="30"/>
							<string id="month" value="jun"/>
							<integer id="year" value="2000"/>
							<integer id="time" value="0"/>
						</record>
					</record>
				</list>
			</record>
		</list>'''

    return block_text[:sched_list_start] + new_schedule + block_text[sched_list_end:]


if __name__ == "__main__":
    sys.exit(main())
