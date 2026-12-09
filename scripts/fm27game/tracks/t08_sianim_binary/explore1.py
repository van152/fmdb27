import pathlib, struct, re, collections, sys

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

def dump(name):
    b = (S / name).read_bytes()
    print("==", name, len(b))
    print("  head64", b[:64].hex(" "))
    return b

for n in ["pack.cat", "locomotion_male.cat"]:
    b = dump(n)

b = (S / "pack.cat").read_bytes()
N = len(b)
print("header u32@4", struct.unpack_from("<I", b, 4)[0])
print("u32@8..", struct.unpack_from("<8I", b, 8))

# find names block: longest run of [printable or NUL]
run_start = None
best = (0, None, None)
i = 0
while i < N:
    if 32 <= b[i] < 127 or b[i] == 0:
        j = i
        while j < N and (32 <= b[j] < 127 or b[j] == 0):
            j += 1
        if j - i > best[0]:
            best = (j - i, i, j)
        i = j
    else:
        i += 1
print("longest text run", best)

size, s0, s1 = best
seg = b[s0:s1]
names = [x for x in seg.split(b"\x00") if x]
print("names in run", len(names), "first", names[:3], "last", names[-2:])
print("post-run bytes", b[s1:s1 + 32].hex(" "), struct.unpack_from("<I", b, s1) if s1 + 4 <= N else None)
