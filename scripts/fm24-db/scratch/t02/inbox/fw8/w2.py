import importlib.util, struct
from pathlib import Path
spec=importlib.util.spec_from_file_location("m", "<work-root>/fm24/scripts/modding_read_dbdat.py")
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
DB=Path("<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
p,packed,layout=m._entries(db_path=DB, archive="client_db.dat")
e=m._resolve_table(8, layout["entries"], p.name)
raw=m._decompress_entry(packed, layout["data_base"], e)
n=len(raw)
for off in range(0xc00, 0xd80, 32):
    print(f"{off:04x} "+" ".join(f"{b:02x}" for b in raw[off:off+32]) + "  " + "".join(chr(b) if 32<=b<127 else "." for b in raw[off:off+32]))
