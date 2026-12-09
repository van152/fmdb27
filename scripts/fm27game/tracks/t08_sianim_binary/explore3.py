import pathlib, struct, re

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.cat", "locomotion_female.cat", "locomotion_official.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    hits = [m.start() for m in re.finditer(rb"[a-z]+/[a-z]+/[a-z]", b)]
    print("==", n, N, "pathlike hits", len(hits), hits[:5], hits[-3:] if hits else "")
    if hits:
        f = hits[0]
        print("   ctx", b[f - 16:f + 100])
        # longest text run
        best = (0, None)
        i = 0
        while i < N:
            if 32 <= b[i] < 127 or b[i] == 0:
                j = i
                while j < N and (32 <= b[j] < 127 or b[j] == 0):
                    j += 1
                if j - i > best[0]:
                    best = (j - i, i)
                i = j
            else:
                i += 1
        print("   longest text run", best)
