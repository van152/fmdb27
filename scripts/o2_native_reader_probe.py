#!/usr/bin/env python3
"""Read-only PE probe for literal archive/member names; negative results are not semantic proof."""
import argparse, hashlib, json, sys
from pathlib import Path
import pefile
import capstone
import fm27_config as cfg

OUT=cfg.ROOT/'scratch/w8_deep_overnight/o2_held_columns_ida_closure/out'
TARGETS=[b'summary_db.dat',b'server_extra_db.dat',b'client_extra_db.dat',b'summary.dat',b'table_extra_3',b'table_extra_9']
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');p.parse_args()
 try:
  pe=pefile.PE(str(cfg.EDITOR_EXE),fast_load=True); raw=bytes(pe.__data__); base=pe.OPTIONAL_HEADER.ImageBase
  hits={s.decode():[{'file_offset':hex(i),'va':hex(base+pe.get_rva_from_offset(i))} for i in range(len(raw)) if raw.startswith(s,i)] for s in TARGETS}
  x={'binary':cfg.EDITOR_EXE.name,'sha256':hashlib.sha256(raw).hexdigest(),'image_base':hex(base),'probe':'exact ASCII byte-string scan of complete PE image; no process execution','literal_hits':hits,'conclusion':'A missing filename literal does not exclude reader code; names may be hashed, generated, or passed through generic container readers. No native reader VA is claimed.'}
  OUT.mkdir(parents=True,exist_ok=True);(OUT/'native_reader_probe.json').write_text(json.dumps(x,indent=2)+'\n',encoding='utf-8');print(json.dumps(x,indent=2));return 0
 except Exception as e: print(f'probe failed: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
