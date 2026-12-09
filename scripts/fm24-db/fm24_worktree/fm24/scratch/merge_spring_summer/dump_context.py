import io

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

for i, ln in enumerate(lines):
    if '<list id="db_changes">' in ln:
        print("db_changes starts line", i + 1)
        break

for lo, hi in ((5468, 5595), (108930, 108980), (109000, 109130)):
    print(f"===== {lo+1}-{hi} =====")
    for i in range(lo, hi):
        print(f"{i+1}: {lines[i].rstrip()}")
