#!/usr/bin/env python3
"""只读分析：统计待验 XML 里的记录，列出所有 table_type=1 的球员及其字符串型属性。"""
from __future__ import annotations
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

path = sys.argv[1]
tree = ET.parse(path)
root = tree.getroot()

# 每条 record: database_table_type, db_unique_id, property, new_value(任意类型)
people = defaultdict(dict)      # uid -> {prop: (kind, value)}
tt_count = defaultdict(int)
for rec in root.iter('record'):
    tt = None
    uid = None
    prop = None
    nv = None
    for ch in rec:
        i = ch.get('id')
        if i == 'database_table_type':
            tt = int(ch.get('value'))
        elif i == 'db_unique_id':
            uid = int(ch.get('value'))
        elif i == 'property':
            prop = int(ch.get('value'))
        elif i == 'new_value':
            nv = (ch.tag, ch.get('value'), dict(ch.attrib))
    if tt is None or uid is None:
        continue
    tt_count[tt] += 1
    if tt == 1 and prop is not None:
        people[uid][prop] = nv

print('record counts by table_type:', dict(sorted(tt_count.items())))
print('distinct people (tt=1):', len(people))
print()

# 找出含字符串属性的球员
str_people = {}
for uid, props in people.items():
    strs = {p: v[1] for p, v in props.items() if v and v[0] == 'string' and v[1]}
    if strs:
        str_people[uid] = strs

print('players with string props:', len(str_people))
for uid, strs in sorted(str_people.items()):
    print(uid, {p: s for p, s in sorted(strs.items())})
