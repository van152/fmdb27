#!/usr/bin/env python3
"""Build a read-only static instruction, reference, RTTI and vftable atlas for editor.exe."""
from __future__ import annotations
import argparse, bisect, hashlib, json, re, sqlite3, struct, sys, time
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

TASK = "w9_marathon/m8_editor_exe_full_re"
OUT = cfg.SCRATCH_DIR / TASK / "out"
DB = OUT / "editor_atlas.sqlite"
ASCII = re.compile(rb'[\x20-\x7e]{4,}')
BATCH = 25000

def main(out: Path = OUT) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    path = cfg.EDITOR_EXE
    if not path.is_file(): raise FileNotFoundError(f"read-only editor.exe not found: {path}")
    data = path.read_bytes(); pe = pefile.PE(data=data, fast_load=True)
    base = int(pe.OPTIONAL_HEADER.ImageBase); image_size = int(pe.OPTIONAL_HEADER.SizeOfImage)
    def off(rva):
        try:
            x = int(pe.get_offset_from_rva(int(rva)))
            return x if 0 <= x < len(data) else None
        except Exception: return None
    def rva(fileoff):
        try: return int(pe.get_rva_from_offset(fileoff))
        except Exception: return None
    def rd(rv, n):
        o=off(rv)
        return data[o:o+n] if o is not None and o+n <= len(data) else None
    def u32(rv):
        b=rd(rv,4); return struct.unpack('<I',b)[0] if b else None
    secs=[]
    for s in pe.sections:
        secs.append((int(s.VirtualAddress), min(int(s.SizeOfRawData), max(0,image_size-int(s.VirtualAddress))), int(s.Characteristics), s.Name.rstrip(b'\0').decode('ascii','replace')))
    # Exception directory: preserve every directory row, validate image mapping separately.
    ex=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]; functions=[]; invalid_exception=0
    if ex.VirtualAddress and ex.Size % 12 == 0:
        for i in range(ex.Size//12):
            b=rd(int(ex.VirtualAddress)+12*i,12)
            if not b: invalid_exception+=1; continue
            begin,end,uw=struct.unpack('<III',b)
            valid=bool(0 < begin < end <= image_size and off(begin) is not None and off(end-1) is not None)
            functions.append((i,begin,end,uw,int(valid)))
            invalid_exception += not valid
    validfunc=sorted((b,e,u) for _,b,e,u,v in functions if v)
    starts=sorted(set(b for b,_,_ in validfunc))
    # All printable ASCII candidates mapped to an RVA; strings are heuristic byte sequences.
    strings=[]
    for m in ASCII.finditer(data):
        rv=rva(m.start())
        if rv is not None: strings.append((rv,m.group().decode('latin1')))
    string_by_rva={x[0]:x[1] for x in strings}
    # Scan mapped readable sections for decorated RTTI type names and MSVC TypeDescriptors.
    names={}; td_first={}
    for start,size,chars,_ in secs:
        if not chars & 0x40000000 or not size: continue
        raw=rd(start,size)
        if raw is None: continue
        p=0
        while True:
            p=raw.find(b'.?A',p)
            if p<0: break
            z=raw.find(b'\0',p,min(len(raw),p+2048))
            if z>p:
                try: name=raw[p:z].decode('ascii')
                except UnicodeDecodeError: name=''
                if name.startswith(('.?AV','.?AU','.?AT')):
                    nr=start+p; td=nr-16
                    if td>=0 and rd(td,16) is not None:
                        names[td]=name; td_first.setdefault(name,td)
            p+=1
    # COLs: x64 signature, pSelf exact, and known type descriptor.
    cols={}
    for start,size,chars,_ in secs:
        if not chars & 0x40000000 or size<24: continue
        raw=rd(start,size)
        if raw is None: continue
        for p in range(0,len(raw)-23,4):
            sig,obj,cd,td,chd,selfr=struct.unpack_from('<IIIIII',raw,p); cr=start+p
            if sig==1 and selfr==cr and td in names and off(chd) is not None:
                cols[cr]=(td,obj,cd,chd)
    # CHD and BCD inheritance data. Preserve all valid individual base descriptors.
    hierarchy=[]; bases=[]; hier_for_col={}
    for cr,(td,obj,cd,chd) in cols.items():
        h=rd(chd,16)
        if not h: continue
        sig,attrs,count,array=struct.unpack('<IIII',h)
        if count>4096 or off(array) is None: continue
        local=[]; valid=True
        for j in range(count):
            br=u32(array+4*j); bd=rd(br,28) if br is not None else None
            if not bd: valid=False; break
            btd,contained,mdisp,pdisp,vdisp,battrs,bchd=struct.unpack('<IIiiiII',bd)
            bname=names.get(btd)
            if bname is None and btd < image_size:
                sn=rd(btd+16,512)
                if sn:
                    zz=sn.find(b'\0')
                    if zz>0:
                        try: bname=sn[:zz].decode('ascii')
                        except UnicodeDecodeError: pass
            row=(cr,j,array+4*j,br,btd,bname,contained,mdisp,pdisp,vdisp,battrs,bchd)
            bases.append(row); local.append(row)
        if valid:
            hierarchy.append((chd,sig,attrs,count,array,cr)); hier_for_col[cr]=(chd,local)
    # Locate complete address-point tables by a preceding VA(COL), then contiguous exact function starts.
    tables={}
    for start,size,chars,_ in secs:
        if not chars & 0x40000000 or size<8: continue
        raw=rd(start,size)
        if raw is None: continue
        for p in range(0,len(raw)-7,8):
            col=struct.unpack_from('<Q',raw,p)[0]-base
            if col not in cols: continue
            q=p+8; slots=[]
            while q+8<=len(raw):
                target=struct.unpack_from('<Q',raw,q)[0]-base
                if target not in starts: break
                slots.append((len(slots),target)); q+=8
            if slots: tables[start+p+8]=(col,slots)
    if DB.exists(): DB.unlink()
    con=sqlite3.connect(DB); cur=con.cursor()
    cur.executescript('''PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE sections(name TEXT,virtual_address INTEGER,raw_size INTEGER,characteristics INTEGER);
    CREATE TABLE exception_entries(ordinal INTEGER PRIMARY KEY,begin_rva INTEGER,end_rva INTEGER,unwind_rva INTEGER,valid INTEGER);
    CREATE TABLE functions(begin_rva INTEGER PRIMARY KEY,end_rva INTEGER,unwind_rva INTEGER,size INTEGER);
    CREATE TABLE instructions(insn_rva INTEGER PRIMARY KEY,function_rva INTEGER,size INTEGER,mnemonic TEXT,op_str TEXT,bytes BLOB);
    CREATE TABLE refs(insn_rva INTEGER,target_rva INTEGER,function_rva INTEGER,kind TEXT,target_text TEXT);
    CREATE TABLE calls(insn_rva INTEGER,target_rva INTEGER,function_rva INTEGER,target_function_rva INTEGER,kind TEXT);
    CREATE TABLE strings(rva INTEGER PRIMARY KEY,text TEXT);
    CREATE TABLE types(type_descriptor_rva INTEGER PRIMARY KEY,name TEXT);
    CREATE TABLE locators(col_rva INTEGER PRIMARY KEY,type_descriptor_rva INTEGER,object_offset INTEGER,cd_offset INTEGER,chd_rva INTEGER);
    CREATE TABLE hierarchies(chd_rva INTEGER PRIMARY KEY,signature INTEGER,attributes INTEGER,base_count INTEGER,base_array_rva INTEGER,col_rva INTEGER);
    CREATE TABLE bases(col_rva INTEGER,ordinal INTEGER,base_array_entry_rva INTEGER,bcd_rva INTEGER,type_descriptor_rva INTEGER,type_name TEXT,contained_bases INTEGER,mdisp INTEGER,pdisp INTEGER,vdisp INTEGER,attributes INTEGER,base_chd_rva INTEGER);
    CREATE TABLE vftables(vftable_rva INTEGER PRIMARY KEY,col_rva INTEGER,type_descriptor_rva INTEGER,type_name TEXT,object_offset INTEGER,slot_count INTEGER,all_slots_exception_valid INTEGER);
    CREATE TABLE virtual_slots(vftable_rva INTEGER,slot INTEGER,function_rva INTEGER,exception_directory_hit INTEGER,PRIMARY KEY(vftable_rva,slot));
    CREATE INDEX refs_target ON refs(target_rva); CREATE INDEX refs_fn ON refs(function_rva);
    CREATE INDEX calls_target ON calls(target_function_rva); CREATE INDEX calls_fn ON calls(function_rva);
    CREATE INDEX strings_text ON strings(text); CREATE INDEX bases_type ON bases(type_descriptor_rva);
    CREATE INDEX vftables_type ON vftables(type_descriptor_rva); CREATE INDEX slots_function ON virtual_slots(function_rva);''')
    cur.executemany('INSERT INTO sections VALUES (?,?,?,?)',[(n,a,s,c) for a,s,c,n in secs])
    cur.executemany('INSERT INTO exception_entries VALUES (?,?,?,?,?)',functions)
    cur.executemany('INSERT OR IGNORE INTO functions VALUES (?,?,?,?)',[(b,e,u,e-b) for b,e,u in validfunc])
    cur.executemany('INSERT INTO strings VALUES (?,?)',strings)
    cur.executemany('INSERT INTO types VALUES (?,?)',sorted(names.items()))
    cur.executemany('INSERT INTO locators VALUES (?,?,?,?,?)',[(c,td,obj,cd,chd) for c,(td,obj,cd,chd) in cols.items()])
    cur.executemany('INSERT OR IGNORE INTO hierarchies VALUES (?,?,?,?,?,?)',hierarchy)
    cur.executemany('INSERT INTO bases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',bases)
    for vt,(col,slots) in tables.items():
        td,obj,cd,chd=cols[col]
        cur.execute('INSERT INTO vftables VALUES (?,?,?,?,?,?,?)',(vt,col,td,names[td],obj,len(slots),1))
        cur.executemany('INSERT INTO virtual_slots VALUES (?,?,?,1)',[(vt,i,fr) for i,fr in slots])
    # Linear disassembly of each valid unwind range. Decode all instructions returned by Capstone;
    # preserve RIP-relative memory operands and direct immediate calls, without claiming CFG reachability.
    md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
    batch_i=[]; batch_r=[]; batch_c=[]; ins_count=0; decoded_ranges=0; rip_count=0; call_count=0; t0=time.time()
    for ix,(b,e,uw) in enumerate(validfunc):
        o=off(b)
        if o is None: continue
        code=data[o:o+(e-b)]
        for ins in md.disasm(code,base+b):
            ir=ins.address-base; ins_count+=1
            batch_i.append((ir,b,ins.size,ins.mnemonic,ins.op_str,bytes(ins.bytes)))
            for op in ins.operands:
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                    target=ins.address+ins.size+op.mem.disp-base
                    batch_r.append((ir,target,b,'rip',string_by_rva.get(target))); rip_count+=1
                if op.type==X86_OP_IMM and ins.mnemonic.startswith('call'):
                    target=int(op.imm)-base
                    j=bisect.bisect_right(starts,target)-1
                    tf=validfunc[j][0] if j>=0 and validfunc[j][0]<=target<validfunc[j][1] else None
                    batch_c.append((ir,target,b,tf,'direct')); call_count+=1
        decoded_ranges+=1
        if len(batch_i)>=BATCH:
            cur.executemany('INSERT OR REPLACE INTO instructions VALUES (?,?,?,?,?,?)',batch_i); batch_i=[]
        if len(batch_r)>=BATCH: cur.executemany('INSERT INTO refs VALUES (?,?,?,?,?)',batch_r); batch_r=[]
        if len(batch_c)>=BATCH: cur.executemany('INSERT INTO calls VALUES (?,?,?,?,?)',batch_c); batch_c=[]
        if decoded_ranges%20000==0: print(f'[disasm] ranges={decoded_ranges}/{len(validfunc)} instructions={ins_count}')
    cur.executemany('INSERT OR REPLACE INTO instructions VALUES (?,?,?,?,?,?)',batch_i)
    cur.executemany('INSERT INTO refs VALUES (?,?,?,?,?)',batch_r); cur.executemany('INSERT INTO calls VALUES (?,?,?,?,?)',batch_c)
    meta={'binary':str(path),'sha256':hashlib.sha256(data).hexdigest(),'size_bytes':len(data),'image_base':hex(base),'size_of_image':hex(image_size),'machine':hex(int(pe.FILE_HEADER.Machine)),'timestamp':int(pe.FILE_HEADER.TimeDateStamp),'exception_directory_rva':hex(int(ex.VirtualAddress)),'exception_directory_size':int(ex.Size),'exception_directory_entries':len(functions),'invalid_exception_entries':int(invalid_exception),'valid_runtime_functions':len(validfunc),'functions_disassembled':decoded_ranges,'decoded_instructions':ins_count,'rip_relative_reference_rows':rip_count,'direct_call_rows':call_count,'ascii_string_candidates':len(strings),'rtti_type_descriptors':len(names),'valid_complete_object_locators':len(cols),'valid_class_hierarchies':len(hierarchy),'base_descriptor_rows':len(bases),'vftables':len(tables),'virtual_slots':sum(len(x[1]) for x in tables.values()),'analysis_seconds':round(time.time()-t0,3),'evidence_notes':['Static file analysis only; source executable opened read-only.','RUNTIME_FUNCTION entries are unwind ranges, not necessarily source-level functions.','Capstone linear decoding is confined to each valid runtime range; it does not imply control-flow reachability.','Printable ASCII sequences are candidate strings, not guaranteed null-terminated semantic strings.','Vftable slot sequence ends at the first target that is not an exact BeginAddress in a valid Exception Directory runtime function.']}
    cur.executemany('INSERT INTO metadata VALUES (?,?)',[(k,json.dumps(v,ensure_ascii=False)) for k,v in meta.items()])
    con.commit(); con.close()
    (out/'atlas_summary.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'REPORT.md').write_text('# M8 第1轮：editor.exe 全量静态逆向总图\n\n只读 PE 静态分析。 SQLite 表包括 Exception Directory、线性反汇编指令、RIP-relative 引用、direct calls、ASCII 候选字符串、MSVC COL/类型/继承树及虚表槽。\n\n'+'\n'.join(f'- **{k}:** `{v}`' for k,v in meta.items())+'\n\n限制：线性反汇编不表示 CFG 可达；字符串为可打印 ASCII 候选；虚表终止条件按异常目录精确函数起始点保守识别，故不保证覆盖所有 ABI 变体。\n',encoding='utf-8')
    (out/'DONE.md').write_text('M8 editor.exe 静态 atlas 已生成；SQLite 与 atlas_summary.json 位于本目录。\n',encoding='utf-8')
    print(json.dumps(meta,ensure_ascii=False,indent=2)); return meta

def selftest():
    assert cfg.EDITOR_EXE.name.lower()=='editor.exe'
    assert DB.name=='editor_atlas.sqlite' and 'm8_editor_exe_full_re' in str(OUT)
    assert struct.calcsize('<IIIIII')==24
    summary_path=OUT/'atlas_summary.json'
    if not DB.is_file() or not summary_path.is_file(): raise FileNotFoundError('atlas build outputs missing')
    summary=json.loads(summary_path.read_text(encoding='utf-8'))
    con=sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True)
    checks=(con.execute('select count(*) from exception_entries').fetchone()[0]==summary['exception_directory_entries'],
            con.execute('select count(*) from functions').fetchone()[0]==summary['valid_runtime_functions'],
            con.execute('select count(*) from instructions').fetchone()[0]==summary['decoded_instructions'],
            con.execute('select count(*) from refs').fetchone()[0]==summary['rip_relative_reference_rows'],
            con.execute('select count(*) from calls').fetchone()[0]==summary['direct_call_rows'],
            con.execute('select count(*) from strings').fetchone()[0]==summary['ascii_string_candidates'],
            con.execute('select count(*) from vftables').fetchone()[0]==summary['vftables'],
            con.execute('select count(*) from virtual_slots').fetchone()[0]==summary['virtual_slots'])
    con.close()
    if not all(checks): raise AssertionError(f'atlas count validation failed: {checks}')
    return True

def cli():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,default=OUT)
    g=p.add_mutually_exclusive_group(); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true')
    a=p.parse_args()
    try:
        if a.selftest: selftest(); print('selftest: OK'); return 0
        result=main(a.out); return 0 if result['valid_runtime_functions'] else 1
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(cli())
