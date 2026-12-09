# -*- coding: utf-8 -*-
import io

PATH = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/lec_stage_out.txt"

with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

with io.open(OUT, "w", encoding="utf-8", newline="") as f:
    for i in range(1517, 1655):
        f.write("%d: %s\n" % (i + 1, lines[i].rstrip("\r\n")))
print("wrote", OUT)
