import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.cat", "locomotion_official.cat", "locomotion_female.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    for i in range(N - 128, N, 4):
        print("  ", i, b[i:i + 4].hex(" "), struct.unpack_from("<I", b, i)[0], b[i:i+4])

b = (S / "locomotion_male.cat").read_bytes()
print("\ntext run at 11401727:")
print(b[11401727:11401727 + 400])
print("\nprev bytes:", b[11401727 - 40:11401727].hex(" "))
print("after run:", b[11401727 + 6629:11401727 + 6629 + 40].hex(" "))
