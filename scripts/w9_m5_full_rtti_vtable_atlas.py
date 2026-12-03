#!/usr/bin/env python3
"""Build a complete static MSVC x64 RTTI / vftable atlas for game_plugin.dll."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import pefile

OUT = cfg.SCRATCH_DIR / "w9_marathon" / "m5_full_rtti_vtable_atlas" / "out"
DB = OUT / "v2701_rtti_vtables.sqlite"

class Image:
    def __init__(self, path):
        self.path=path; self.data=path.read_bytes(); self.pe=pefile.PE(data=self.data, fast_load=True)
        self.base=int(self.pe.OPTIONAL_HEADER.ImageBase); self.image_size=int(self.pe.OPTIONAL_HEADER.SizeOfImage)
        self.sections=self.pe.sections
    def off(self,rva):
        try:
            o=self.pe.get_offset_from_rva(int(rva))
            return o if 0 <= o < len(self.data) else None
        except Exception: return None
    def read(self,rva,n):
        o=self.off(rva)
        if o is None or o+n>len(self.data): return None
        return self.data[o:o+n]
    def u32(self,rva):
        b=self.read(rva,4); return struct.unpack('<I',b)[0] if b else None

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    path=cfg.GAME_PLUGIN_DLL
    if not path.is_file(): raise FileNotFoundError(path)
    im=Image(path); pe=im.pe
    names={}; td_by_name={}
    # TD name starts at +0x10; only mapped sections, ASCII decorated names.
    for sec in im.sections:
        if not (int(sec.Characteristics)&0x40000000): continue
        start=int(sec.VirtualAddress); length=min(int(sec.SizeOfRawData), max(0,im.image_size-start))
        raw=im.read(start,length)
        if raw is None: continue
        pos=0
        while True:
            p=raw.find(b'.?A',pos)
            if p<0: break
            end=raw.find(b'\0',p,min(len(raw),p+2048))
            if end>p:
                try: name=raw[p:end].decode('ascii')
                except UnicodeDecodeError: name=''
                if name.startswith((".?AV",".?AU",".?AT")):
                    nr=start+p; td=nr-16
                    if td>=0 and im.read(td,16) is not None:
                        names[td]=name; td_by_name.setdefault(name,td)
            pos=p+1
    # RUNTIME_FUNCTION exact starts are the validation domain for slots.
    d=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]; funcs=set(); raw_count=0
    if d.VirtualAddress and d.Size%12==0:
        for i in range(d.Size//12):
            b=im.read(int(d.VirtualAddress)+12*i,12)
            if not b: continue
            begin,end,unwind=struct.unpack('<III',b); raw_count+=1
            if 0<begin<end<=im.image_size and im.off(begin) is not None and im.off(end-1) is not None: funcs.add(begin)
    # COLs require x64 signature 1, self RVA, and exact known TD RVA.
    cols={}
    for sec in im.sections:
        if not (int(sec.Characteristics)&0x40000000): continue
        start=int(sec.VirtualAddress); size=min(int(sec.SizeOfRawData),max(0,im.image_size-start))
        raw=im.read(start,size)
        if raw is None: continue
        for off in range(0,max(0,len(raw)-23),4):
            sig,obj,cd,td,chd,selfr=struct.unpack_from('<IIIIII',raw,off)
            crva=start+off
            if sig==1 and selfr==crva and td in names and im.off(chd) is not None:
                cols[crva]=(td,obj,cd,chd)
    # Decode class hierarchy and all referenced base descriptors (including unknown TD refs).
    hier=[]; base_rows=[]; hierarchy_for_col={}
    for col,(td,obj,cd,chd) in cols.items():
        h=im.read(chd,16)
        if not h: continue
        sig,attrs,count,array=struct.unpack('<IIII',h)
        if count>4096 or not im.off(array): continue
        bases=[]; valid=True
        for j in range(count):
            br=im.u32(array+4*j)
            bd=im.read(br,28) if br is not None else None
            if not bd: valid=False; break
            btd,contained,mdisp,pdisp,vdisp,battrs,bchd=struct.unpack('<IIiiiII',bd)
            bname=names.get(btd)
            if bname is None:
                no=im.read(btd+16,512) if btd+16<im.image_size else None
                if no:
                    z=no.find(b'\0');
                    if z>0:
                        try: bname=no[:z].decode('ascii')
                        except UnicodeDecodeError: bname=None
            row=(col,j,array+4*j,br,btd,bname,contained,mdisp,pdisp,vdisp,battrs,bchd)
            base_rows.append(row); bases.append((br,btd,bname,contained,mdisp,pdisp,vdisp,battrs,bchd))
        if valid:
            hier.append((chd,sig,attrs,count,array,col)); hierarchy_for_col[col]=(chd,bases)
    # Locator references in data are VA(COL); consecutive exact exception starts are slots.
    tables={}
    for sec in im.sections:
        if not (int(sec.Characteristics)&0x40000000): continue
        start=int(sec.VirtualAddress); size=min(int(sec.SizeOfRawData),max(0,im.image_size-start))
        raw=im.read(start,size)
        if raw is None: continue
        for off in range(0,max(0,len(raw)-15),8):
            q=struct.unpack_from('<Q',raw,off)[0]; col=q-im.base
            if col not in cols: continue
            slots=[]; p=off+8
            while p+8<=len(raw):
                va=struct.unpack_from('<Q',raw,p)[0]; fr=va-im.base
                if fr not in funcs: break
                slots.append((len(slots),fr)); p+=8
            if slots:
                vt=start+off+8
                tables[vt]=(col,slots)
    if DB.exists(): DB.unlink()
    con=sqlite3.connect(DB)
    con.executescript('''PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE types(type_descriptor_rva INTEGER PRIMARY KEY,name TEXT);
    CREATE TABLE locators(col_rva INTEGER PRIMARY KEY,type_descriptor_rva INTEGER,object_offset INTEGER,cd_offset INTEGER,chd_rva INTEGER);
    CREATE TABLE hierarchies(chd_rva INTEGER PRIMARY KEY,signature INTEGER,attributes INTEGER,base_count INTEGER,base_array_rva INTEGER,col_rva INTEGER);
    CREATE TABLE bases(col_rva INTEGER,ordinal INTEGER,base_array_entry_rva INTEGER,bcd_rva INTEGER,type_descriptor_rva INTEGER,type_name TEXT,contained_bases INTEGER,mdisp INTEGER,pdisp INTEGER,vdisp INTEGER,attributes INTEGER,base_chd_rva INTEGER);
    CREATE TABLE vftables(vftable_rva INTEGER PRIMARY KEY,col_rva INTEGER,type_descriptor_rva INTEGER,type_name TEXT,object_offset INTEGER,slot_count INTEGER,all_slots_exception_valid INTEGER);
    CREATE TABLE virtual_slots(vftable_rva INTEGER,slot INTEGER,function_rva INTEGER,exception_directory_hit INTEGER,PRIMARY KEY(vftable_rva,slot));
    CREATE INDEX bases_type ON bases(type_descriptor_rva); CREATE INDEX bases_col ON bases(col_rva);
    CREATE INDEX locators_type ON locators(type_descriptor_rva); CREATE INDEX vftables_type ON vftables(type_descriptor_rva);
    CREATE INDEX slots_function ON virtual_slots(function_rva);''')
    sha=hashlib.sha256(im.data).hexdigest()
    meta={'binary':str(path),'sha256':sha,'size_bytes':len(im.data),'image_base':hex(im.base),'size_of_image':hex(im.image_size),'type_descriptors':len(names),'raw_exception_entries':raw_count,'valid_exception_function_starts':len(funcs),'valid_cols':len(cols),'hierarchy_rows':len(hier),'vftables':len(tables),'slot_count':sum(len(x[1]) for x in tables.values()),'slot_validation':'Each recorded slot target equals an exact BeginAddress in parsed IMAGE_DIRECTORY_ENTRY_EXCEPTION (RUNTIME_FUNCTION).'}
    con.executemany('INSERT INTO metadata VALUES (?,?)',[(k,json.dumps(v)) for k,v in meta.items()])
    con.executemany('INSERT INTO types VALUES (?,?)',sorted(names.items()))
    con.executemany('INSERT INTO locators VALUES (?,?,?,?,?)',[(c,td,obj,cd,chd) for c,(td,obj,cd,chd) in cols.items()])
    con.executemany('INSERT OR IGNORE INTO hierarchies VALUES (?,?,?,?,?,?)',hier)
    con.executemany('INSERT INTO bases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',base_rows)
    for vt,(col,slots) in tables.items():
        td,obj,cd,chd=cols[col]; name=names[td]
        con.execute('INSERT INTO vftables VALUES (?,?,?,?,?,?,?)',(vt,col,td,name,obj,len(slots),int(all(fr in funcs for _,fr in slots))))
        con.executemany('INSERT INTO virtual_slots VALUES (?,?,?,1)',[(vt,n,fr) for n,fr in slots])
    con.commit(); con.close()
    (OUT/'atlas_summary.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'REPORT.md').write_text('# FM27 game_plugin.dll RTTI/vftable atlas\n\nStatic read-only analysis.\n\n'+ '\n'.join(f'- **{k}:** `{v}`' for k,v in meta.items())+'\n\nCOL recognition requires signature=1, pSelf==COL RVA, and pTypeDescriptor matching a decorated RTTI TypeDescriptor. Hierarchy rows follow CHD base-array order. Vftable slots are recorded only while targets exactly match exception-directory function starts; trailing nulls, thunks without RUNTIME_FUNCTION starts, and unrecognized/non-function entries terminate a table. This is a conservative exact-slot atlas, not proof that every possible ABI table shape was found.\n',encoding='utf-8')
    (OUT/'DONE.md').write_text('Completed static atlas build. Database: v2701_rtti_vtables.sqlite\n',encoding='utf-8')
    print(json.dumps(meta,indent=2)); return meta

def cli():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true'); a=p.parse_args()
    if a.selftest:
        if not DB.exists(): print('FAIL database missing'); return 1
        c=sqlite3.connect(DB); ok=c.execute('select count(*) from types').fetchone()[0]>0 and c.execute('select count(*) from virtual_slots where exception_directory_hit<>1').fetchone()[0]==0; c.close(); print('PASS' if ok else 'FAIL'); return 0 if ok else 1
    return 0 if main()['valid_cols'] else 1
if __name__=='__main__':
    try: sys.exit(cli())
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); sys.exit(2)
