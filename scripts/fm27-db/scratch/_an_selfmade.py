#!/usr/bin/env python3
"""只读分析：找出"自建球员"——只有 name 属性、没有 fullname/firstname 的那种，并把其全部属性打出来。"""
from __future__ import annotations
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

path = sys.argv[1]
root = ET.parse(path).getroot()

P_NAME, P_FULL, P_FIRST = 1348890209, 1348693601, 1349742177

people = defaultdict(dict)
order = []
for rec in root.iter('record'):
    tt = uid = prop = None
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
            nv = (ch.tag, ch.get('value'))
    if tt != 1 or uid is None or prop is None:
        continue
    if uid not in people:
        order.append(uid)
    people[uid][prop] = nv

selfmade = [u for u in order if P_FULL not in people[u] and P_FIRST not in people[u]]
print('总人数:', len(people), ' 疑似自建:', len(selfmade))
for u in selfmade:
    print('---', u)
    for p, v in sorted(people[u].items()):
        print('   ', p, v)
