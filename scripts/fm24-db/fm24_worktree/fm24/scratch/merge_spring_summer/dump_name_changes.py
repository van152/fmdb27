import io
import re

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

IDS = {
    "8591399220797949970": "LEC spring name",
    "8591399229387884564": "LPL spring name",
    "8591399237977819158": "LCK spring name",
    "8591399246567753752": "OCT spring name",
    "8591399225092917267": "LEC summer name",
    "8591399233682851861": "LPL summer name",
    "8591399242272786455": "LCK summer name",
    "8591399250862721049": "OCT summer name",
    "8591399225092916305": "LEC summer subcomp",
    "8591399233682850899": "LPL summer subcomp",
    "8591399242272785494": "LCK summer subcomp",
    "8591399250862720089": "OCT summer subcomp",
}

# find all records at depth 2 (2 tabs) whose block contains any of these IDs
pat_start = re.compile(r"^\t{2}<record>\r?$")
pat_end = re.compile(r"^\t{2}</record>\r?$")

def block(s):
    d = 0
    for j in range(s, len(lines)):
        if pat_start.match(lines[j]):
            d += 1
        if pat_end.match(lines[j]):
            d -= 1
            if d == 0:
                return s, j
    raise RuntimeError

found = []
for i, ln in enumerate(lines):
    for k, label in IDS.items():
        if f'value="{k}"' in ln:
            for j in range(i, max(-1, i - 200), -1):
                if pat_start.match(lines[j]):
                    s, e = block(j)
                    found.append((s, e, k, label))
                    break
            break

seen = set()
for s, e, k, label in sorted(found):
    if (s, e) in seen:
        continue
    seen.add((s, e))
    print(f"--- {label} {k}: lines {s+1}-{e+1} ---")
    for j in range(s, e + 1):
        print(f"{j+1}: {lines[j].rstrip()}")
    print()
