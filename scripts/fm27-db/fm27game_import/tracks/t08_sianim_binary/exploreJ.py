import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "pack.cat").read_bytes()
N = len(b)

# search for u32 == 5820 anywhere in last 300KB
target = 5820
hits = []
for o in range(N - 300000, N - 4):
    if struct.unpack_from("<I", b, o)[0] == target:
        hits.append(o)
print("u32==5820 hits:", hits)

# search u16 == 5820
h = [o for o in range(N - 300000, N - 2) if struct.unpack_from("<H", b, o)[0] == target]
print("u16==5820 hits:", h[:20])

# dump region right before names as u32
st = 29385959
print("\nlast 400 bytes before names (u32 view):")
for o in range(st - 400, st, 4):
    v = struct.unpack_from("<I", b, o)[0]
    print("  %9d 0x%08x %12d  %s" % (o, v, v, b[o:o+4].hex(" ")))
