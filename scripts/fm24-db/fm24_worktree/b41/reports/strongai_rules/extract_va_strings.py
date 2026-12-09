import pefile
from pathlib import Path
exe=Path(r"D:\tmp\fm24\reports\strongai_rules\editor_source.exe")
pe=pefile.PE(str(exe))
base=pe.OPTIONAL_HEADER.ImageBase
vas=[0x1418D9BCC,0x1418DC76B,0x1418F5B52,0x14193E650,0x14192668F,0x1419266F7,0x1418F68FA,0x1418EB9F1,0x14193D710,0x1418F642F,0x1418E7D2D]
rows=[]
for va in vas:
    off=pe.get_offset_from_rva(va-base)
    raw=pe.__data__[off:off+512].split(b"\0",1)[0]
    try: s=raw.decode("utf-8")
    except UnicodeDecodeError: s=raw.decode("latin1","replace")
    rows.append((hex(va),s))
out="\n".join(f"{va} {s}" for va,s in rows)
Path(r"D:\tmp\fm24\reports\strongai_rules\reports\ida_va_strings.txt").write_text(out,encoding="utf-8")
print(out)
