# -*- coding: utf-8 -*-
"""Merge each region's spring ('leag') and summer ('summ') league stages.

Strategy (line-preserving, no whole-file reformat):
  * keep the spring stage, set number_rounds=2
  * append the summer stage's schedule record to the spring stage's schedule list
  * rename the merged stage and its competition-name rows
  * delete the summer stage block
  * drop the four spring-league requirements from the parent June cup ('mids')
  * retarget the four parent championship-playoff ('knoc') requirements summ -> leag

Output is written as UTF-8 with BOM and CRLF line endings.
"""

import io
import os
import re

SRC = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
DST = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
REPORT = r"<work-root>/fm24/scratch/merge_spring_summer/patch_report.txt"

EOL = "\r\n"

# spring competition-name row -> new (cnam, csnm)
NAME_ROWS = {
    "8591399220797949970": ("LEC 联赛", "LEC"),
    "8591399229387884564": ("LPL 联赛", "LPL"),
    "8591399237977819158": ("LCK 联赛", "LCK"),
    "8591399246567753752": ("OCT 联赛", "OCT"),
}
NEW_DESC = {
    "LEC": "LEC 联赛",
    "LPL": "LPL 联赛",
    "LCK": "LCK 联赛",
    "OCT": "OCT 联赛",
}

PROP_CNAM = "1668178285"
PROP_CSNM = "1668509293"

pat4_start = re.compile(r"^\t{4}<record>\r?$")
pat4_end = re.compile(r"^\t{4}</record>\r?$")
pat2_start = re.compile(r"^\t{2}<record>\r?$")
pat2_end = re.compile(r"^\t{2}</record>\r?$")


def read_lines(path):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines(keepends=True)


def find_block(lines, start, pat_start, pat_end):
    depth = 0
    for j in range(start, len(lines)):
        if pat_start.match(lines[j]):
            depth += 1
        if pat_end.match(lines[j]):
            depth -= 1
            if depth == 0:
                return start, j
    raise RuntimeError("unterminated block at line %d" % (start + 1))


def stage_id(lines, s, e):
    for j in range(s, min(s + 6, e + 1)):
        m = re.search(r'<string id="id" value="([^"]+)"/>', lines[j])
        if m:
            return m.group(1)
    return None


def find_list_block(lines, s, e, list_id):
    open_idx = None
    for j in range(s, e + 1):
        if re.search(r'<list id="%s">' % re.escape(list_id), lines[j]):
            open_idx = j
            break
    if open_idx is None:
        raise RuntimeError("list %s not found in block %d-%d" % (list_id, s + 1, e + 1))
    depth = 0
    for j in range(open_idx, e + 1):
        for m in re.finditer(r"<list\b[^>]*?(/?)>", lines[j]):
            if m.group(1) != "/":
                depth += 1
        depth -= len(re.findall(r"</list>", lines[j]))
        if depth == 0:
            return open_idx, j
    raise RuntimeError("list %s not closed" % list_id)


def set_attr_value(line, attr, new_value):
    pat = re.compile(r'(%s=")[^"]*(")' % re.escape(attr))
    new_line, n = pat.subn(lambda m: m.group(1) + new_value + m.group(2), line, count=1)
    if n != 1:
        raise RuntimeError("attribute %s not found in %r" % (attr, line))
    return new_line


def main():
    lines = read_lines(SRC)
    orig_len = len(lines)
    report = []

    # ---- locate all stage records -------------------------------------
    stages = []
    for i, ln in enumerate(lines):
        if pat4_start.match(ln):
            s, e = find_block(lines, i, pat4_start, pat4_end)
            sid = stage_id(lines, s, e)
            if sid:
                stages.append((s, e, sid))

    summers = [b for b in stages if b[2] == "summ"]
    if len(summers) != 4:
        raise RuntimeError("expected 4 summer stages, found %d" % len(summers))

    pairs = []
    for sm in summers:
        s, e, _ = sm
        prev = [b for b in stages if b[2] == "leag" and b[1] + 1 == s]
        if len(prev) != 1:
            raise RuntimeError("could not pair summer stage at line %d" % (s + 1))
        pairs.append((prev[0], sm))
    pairs.sort()

    # ---- operations ---------------------------------------------------
    edits = {}
    deletions = []
    inserts = {}

    for idx, ((ls, le, _), (ss, se, _)) in enumerate(pairs):
        label = ("LEC", "LPL", "LCK", "OCT")[idx]
        report.append("")
        report.append("== %s ==" % label)

        # number_rounds 1 -> 2 in spring stage
        nr = [j for j in range(ls, le + 1) if '<integer id="number_rounds" value="1"/>' in lines[j]]
        if len(nr) != 1:
            raise RuntimeError("%s: number_rounds line count %d" % (label, len(nr)))
        edits[nr[0]] = lines[nr[0]].replace('value="1"', 'value="2"')
        report.append("number_rounds: line %d -> 2" % (nr[0] + 1))

        # descriptions
        desc = [j for j in range(ls, le + 1) if '<string id="description"' in lines[j]]
        if len(desc) != 1:
            raise RuntimeError("%s: description line count %d" % (label, len(desc)))
        if label not in lines[desc[0]]:
            raise RuntimeError("%s: description does not mention region: %r" % (label, lines[desc[0]]))
        edits[desc[0]] = set_attr_value(lines[desc[0]], "value", NEW_DESC[label])
        report.append("stage description: line %d -> %s" % (desc[0] + 1, NEW_DESC[label]))

        # move summer schedule record into spring schedule list
        s_open, s_close = find_list_block(lines, ls, le, "schedule")
        m_open, m_close = find_list_block(lines, ss, se, "schedule")
        inner = lines[m_open + 1:m_close]
        if not inner:
            raise RuntimeError("%s: empty summer schedule list" % label)
        inserts.setdefault(s_close, []).extend(inner)
        report.append(
            "schedule: append %d lines from summer list %d-%d before spring list close line %d"
            % (len(inner), m_open + 1, m_close + 1, s_close + 1)
        )

        deletions.append((ss, se))
        report.append("delete summer stage block lines %d-%d" % (ss + 1, se + 1))

    # ---- parent mids: remove four 'leag' requirements -----------------
    mids = [b for b in stages if b[2] == "mids"]
    if len(mids) != 1:
        raise RuntimeError("expected one mids stage, found %d" % len(mids))
    ms, me, _ = mids[0]
    r_open, r_close = find_list_block(lines, ms, me, "requirements")
    req_block = lines[r_open:r_close + 1]
    n_leag = sum(1 for ln in req_block if '<string id="stage" value="leag"/>' in ln)
    if n_leag != 4:
        raise RuntimeError("mids: expected 4 leag requirements, found %d" % n_leag)
    indent = "\t" * 5
    edits[r_open] = indent + '<list id="requirements"/>' + EOL
    deletions.append((r_open + 1, r_close))
    report.append("")
    report.append("== parent mids ==")
    report.append("remove 4 stage=leag requirements, lines %d-%d -> empty list" % (r_open + 1, r_close + 1))

    # ---- parent knoc: summ -> leag ------------------------------------
    knoc = [b for b in stages if b[2] == "knoc"]
    if len(knoc) != 1:
        raise RuntimeError("expected one knoc stage, found %d" % len(knoc))
    ks, ke, _ = knoc[0]
    k_open, k_close = find_list_block(lines, ks, ke, "requirements")
    k_hits = [j for j in range(k_open, k_close + 1) if '<string id="stage" value="summ"/>' in lines[j]]
    if len(k_hits) != 4:
        raise RuntimeError("knoc: expected 4 summ requirements, found %d" % len(k_hits))
    for j in k_hits:
        edits[j] = lines[j].replace('value="summ"', 'value="leag"')
    report.append("")
    report.append("== parent knoc ==")
    report.append("retarget 4 stage=summ requirements to stage=leag at lines " + ", ".join(str(j + 1) for j in k_hits))

    # ---- rename spring competition-name rows --------------------------
    name2block = {}
    for i, ln in enumerate(lines):
        if pat2_start.match(ln):
            s, e = find_block(lines, i, pat2_start, pat2_end)
            did = None
            prop = None
            for j in range(s, e + 1):
                m = re.search(r'<large id="db_unique_id" value="([^"]+)"/>', lines[j])
                if m:
                    did = m.group(1)
                m = re.search(r'<unsigned id="property" value="([^"]+)"/>', lines[j])
                if m:
                    prop = m.group(1)
            if did in NAME_ROWS and prop in (PROP_CNAM, PROP_CSNM):
                name2block[(did, prop)] = (s, e)

    report.append("")
    report.append("== competition-name rows ==")
    for did, (cnam, csnm) in NAME_ROWS.items():
        for prop, new_value in ((PROP_CNAM, cnam), (PROP_CSNM, csnm)):
            key = (did, prop)
            if key not in name2block:
                raise RuntimeError("name row not found: %s %s" % key)
            s, e = name2block[key]
            nv = [j for j in range(s, e + 1) if '<string id="new_value"' in lines[j]]
            if len(nv) != 1:
                raise RuntimeError("new_value line count %d for %s %s" % (len(nv), did, prop))
            edits[nv[0]] = set_attr_value(lines[nv[0]], "value", new_value)
            report.append("line %d: %s %s -> %s" % (nv[0] + 1, did, prop, new_value))

    # ---- build output -------------------------------------------------
    del_starts = {}
    for s, e in sorted(deletions):
        if s > e:
            continue
        if s in del_starts:
            raise RuntimeError("overlapping deletions at line %d" % (s + 1))
        del_starts[s] = e

    out = []
    i = 0
    while i < len(lines):
        if i in inserts:
            out.extend(inserts[i])
        if i in del_starts:
            i = del_starts[i] + 1
            continue
        out.append(edits.get(i, lines[i]))
        i += 1

    with io.open(DST, "w", encoding="utf-8-sig", newline="") as f:
        f.write("".join(out))

    report.append("")
    report.append("input lines: %d, output lines: %d" % (orig_len, len(out)))
    report.append("written: %s" % DST)

    with io.open(REPORT, "w", encoding="utf-8", newline="") as f:
        f.write(EOL.join(report) + EOL)
    print("OK lines %d -> %d" % (orig_len, len(out)))
    print("report:", REPORT)


if __name__ == "__main__":
    main()
