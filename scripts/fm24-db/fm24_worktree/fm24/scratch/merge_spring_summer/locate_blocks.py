import io
import re

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    text = f.read()
lines = text.splitlines(keepends=True)

INDENT = 4
pat_start = re.compile(r"^\t{%d}<record>\r?$" % INDENT)
pat_end = re.compile(r"^\t{%d}</record>\r?$" % INDENT)

def find_block(start_idx):
    assert pat_start.match(lines[start_idx]), (start_idx, repr(lines[start_idx]))
    depth = 0
    for j in range(start_idx, len(lines)):
        if pat_start.match(lines[j]):
            depth += 1
        if pat_end.match(lines[j]):
            depth -= 1
            if depth == 0:
                return start_idx, j
    raise RuntimeError("no end")

def find_stages(stage_id):
    out = []
    for i, ln in enumerate(lines):
        if f'<string id="id" value="{stage_id}"/>' in ln:
            for j in range(i, max(-1, i - 300), -1):
                if pat_start.match(lines[j]):
                    s, e = find_block(j)
                    out.append((s, e, i))
                    break
    return out

for sid in ("leag", "summ", "mids", "knoc"):
    print("==", sid, "==")
    for j, e, i in find_stages(sid):
        print("  record start line", j + 1, "end line", e + 1, "id line", i + 1)
        print("   first:", repr(lines[j]))
        print("   last :", repr(lines[e]))
        print("   desc :", repr(lines[i + 77]) if i + 77 < len(lines) else "")
