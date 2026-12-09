import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "locomotion_official.amd").read_bytes()
N = len(b)
base = 28059  # first plausible f32 alignment
fl = struct.unpack_from("<%df" % ((N - base) // 4), b, base)
print("n", len(fl))
for i in range(0, 240, 8):
    print(i, ["%8.4f" % x for x in fl[i:i + 8]])
print("\nzero-run analysis (positions of 0.0 in first 20000):")
z = [i for i in range(20000) if fl[i] == 0.0]
print(len(z), z[:40])
print("deltas", [z[i + 1] - z[i] for i in range(min(39, len(z) - 1))])
