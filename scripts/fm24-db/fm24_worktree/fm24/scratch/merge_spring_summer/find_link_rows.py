import io

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

for i, ln in enumerate(lines):
    if 'db_unique_id" value="4294967297"' in ln:
        print(f"{i+1}: {ln.rstrip()}")
