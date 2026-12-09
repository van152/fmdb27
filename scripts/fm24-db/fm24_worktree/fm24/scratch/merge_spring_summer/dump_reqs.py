import io

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

for lo, hi, label in ((1063, 1290, "mids"), (1290, 1518, "knoc")):
    print("==", label, "==")
    in_req = False
    for i in range(lo, hi):
        ln = lines[i]
        if '<list id="requirements">' in ln:
            in_req = True
            print(f"{i+1}: {ln.rstrip()}")
            continue
        if in_req:
            print(f"{i+1}: {ln.rstrip()}")
            if "</list>" in ln:
                in_req = False
    print()
