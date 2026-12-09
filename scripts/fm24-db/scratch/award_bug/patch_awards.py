#!/usr/bin/env python3
"""Remove duplicated China League Two awards from an editor-data XML.

The 0.4/0.4.1 rule file copied 14 base awards three times each and attached
the 42 copies to the North/South groups and two custom competitions.  This
script restores the 14 base awards to the main competition (562348658130804
/ DBID 130932, taken from their own odvl old value) and drops the 42 copies
plus their field-change records.
"""
from __future__ import annotations

import argparse
import re
import struct
from pathlib import Path

TAG_RE = re.compile(r"<(/?)record(\s[^>]*)?>")
INT_FIELD = re.compile(r'<integer id="database_table_type" value="(\d+)"\s*/>')
UID_FIELD = re.compile(r'<large id="db_unique_id" value="(\d+)"\s*/>')
PROP_FIELD = re.compile(r'<unsigned id="property" value="(\d+)"\s*/>')
NEW_VALUE_RE = re.compile(r'<record id="new_value">.*?</record>', re.S)
COMP_RE = re.compile(r'(<large id="competition" value=")(\d+)("\s*/>)')
DBID_RE = re.compile(r'(<integer id="DBID" value=")(\d+)("\s*/>)')

BASE_COMP = "562348658130804"
BASE_DBID = "130932"
SPLIT_COMP = "4307306738044281"


def code_of(value: int) -> str:
    return struct.pack("<I", value).decode("ascii", errors="replace")


def records(text: str):
    """Yield (start, end, body, depth) for every <record> element."""
    stack: list[int] = []
    for match in TAG_RE.finditer(text):
        if match.group(1):  # closing tag
            if not stack:
                raise ValueError(f"unbalanced </record> at {match.start()}")
            start = stack.pop()
            yield start, match.end(), text[start:match.end()], len(stack)
        else:
            stack.append(match.start())
    if stack:
        raise ValueError("unbalanced <record> tags")


def patch(text: str) -> tuple[str, dict]:
    base: set[str] = set()
    custom: set[str] = set()
    parsed = []
    for start, end, body, _depth in records(text):
        table = INT_FIELD.search(body)
        uid = UID_FIELD.search(body)
        prop = PROP_FIELD.search(body)
        nested = re.search(r"<record", body[7:])
        if not (table and uid and prop):
            continue
        if nested and table.start() > nested.start() + 7:
            continue  # fields belong to a nested record, not this one
        if table.group(1) != "0":
            continue
        code = code_of(int(prop.group(1)))
        new_value = NEW_VALUE_RE.search(body)
        nv_uid = UID_FIELD.search(new_value.group(0)) if new_value else None
        nv_comp = COMP_RE.search(new_value.group(0)) if new_value else None
        info = {
            "start": start,
            "end": end,
            "body": body,
            "uid": uid.group(1),
            "code": code,
            "new_value": new_value,
            "nv_uid": nv_uid.group(1) if nv_uid else None,
            "nv_comp": nv_comp.group(2) if nv_comp else None,
        }
        parsed.append(info)
        if code == "YPOC":
            base.add(info["uid"])
            custom.add(info["nv_uid"])

    removals = []
    restorations = []
    for info in parsed:
        if info["code"] == "YPOC":
            removals.append(info)
        elif info["code"] == "imWA" and info["uid"] in custom:
            removals.append(info)
        elif info["code"] == "icWA" and info["uid"] in custom:
            removals.append(info)
        elif info["code"] == "ELED" and info["uid"] in custom:
            removals.append(info)
        elif info["code"] == "imWA" and info["uid"] in base and info["nv_comp"] == SPLIT_COMP:
            restorations.append(info)

    edits = []
    for info in removals:
        edits.append((info["start"], info["end"], ""))
    for info in restorations:
        nv = info["new_value"].group(0)
        nv_new = COMP_RE.sub(lambda m: m.group(1) + BASE_COMP + m.group(3), nv)
        nv_new = DBID_RE.sub(lambda m: m.group(1) + BASE_DBID + m.group(3), nv_new)
        if nv_new == nv:
            raise ValueError(f"restoration failed for {info['uid']}")
        new_body = info["body"][:info["new_value"].start()] + nv_new + info["body"][info["new_value"].end():]
        edits.append((info["start"], info["end"], new_body))

    for start, end, _ in sorted(edits):
        pass
    output = text
    for start, end, replacement in sorted(edits, reverse=True):
        output = output[:start] + replacement + output[end:]

    summary = {
        "base_awards": len(base),
        "custom_awards": len(custom),
        "removed_copy_records": sum(1 for x in removals if x["code"] == "YPOC"),
        "removed_awmi_records": sum(1 for x in removals if x["code"] == "imWA"),
        "removed_awci_records": sum(1 for x in removals if x["code"] == "icWA"),
        "removed_delete_records": sum(1 for x in removals if x["code"] == "ELED"),
        "restored_awmi_records": len(restorations),
        "edits": len(edits),
    }
    return output, summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    text = args.input.read_text(encoding="utf-8")
    output, summary = patch(text)
    args.output.write_text(output, encoding="utf-8", newline="")
    print(summary)


if __name__ == "__main__":
    main()
