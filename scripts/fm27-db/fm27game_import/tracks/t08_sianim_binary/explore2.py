import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "pack.cat").read_bytes()
N = len(b)
print("len", N)
print("bytes 29385930..29385970:", b[29385930:29385975])

print("\n--- tail words (last 60 x u32) ---")
off = N - 240
for i in range(off, N, 4):
    w = struct.unpack_from("<I", b, i)[0]
    print(i, hex(w), w, b[i:i+4].hex(" "))

print("\n--- before names table ---")
for o in range(29385959 - 64, 29385959 + 8, 8):
    print(o, b[o:o+8].hex(" "))
