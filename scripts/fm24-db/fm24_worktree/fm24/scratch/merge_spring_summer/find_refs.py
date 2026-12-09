import io

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

needles = [
    "2000341011", "2000341013", "2000341015", "2000341017",
    "8591399225092916305", "8591399233682850899",
    "8591399242272785494", "8591399250862720089",
    "8591399225092917267", "8591399233682851861",
    "8591399242272786455", "8591399250862721049",
]
for n in needles:
    hits = [(i + 1, lines[i].strip()) for i in range(len(lines)) if n in lines[i]]
    print(f"{n}: {len(hits)} hits")
    for ln, txt in hits:
        print(f"  {ln}: {txt}")
