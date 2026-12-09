import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "pack.cat").read_bytes()
N = len(b)
NAMES = 29385959

# how far back does the 8-byte (u32,0) run go, and are all first-values equal?
o = NAMES
run = []
while o - 8 >= 0:
    v1, v2 = struct.unpack_from("<II", b, o - 8)
    if v2 == 0:
        run.append((o - 8, v1))
        o -= 8
    else:
        break
print("run len", len(run), "start", o)
c = collections.Counter(v for _, v in run)
print("distinct first values:", len(c), c.most_common(6))
print("first 6 records:", run[:6])
print("last 6 records:", run[-6:])

# if 5820 clips, check 8*5820
print("8*5820 =", 8 * 5820, "run*8 =", len(run) * 8, "start =", NAMES - 8 * len(run))
print("\nbytes just before run start:")
print(b[o - 64:o].hex(" "))
print("as u32:", struct.unpack_from("<16I", b, o - 64))
