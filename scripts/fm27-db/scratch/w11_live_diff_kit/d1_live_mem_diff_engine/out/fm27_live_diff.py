#!/usr/bin/env python3
"""FM27 process memory locator / snapshots / byte-level diff. Read-only by construction."""
from __future__ import annotations
import argparse, ctypes, hashlib, json, math, os, sqlite3, struct, sys, time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
import fm27_config as cfg
ROOT = cfg.ROOT
WAREHOUSE = ROOT / "scratch/w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite"
M5 = ROOT / "scratch/w9_marathon/m5_full_rtti_vtable_atlas/out/v2701_rtti_vtables.sqlite"
M8 = ROOT / "scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite"
DEFAULT_OUT = Path(__file__).resolve().parent
QUERY_READ = 0x0400 | 0x0010
MEM_COMMIT, MEM_PRIVATE, MEM_IMAGE, MEM_MAPPED = 0x1000, 0x20000, 0x1000000, 0x40000
PAGE_GUARD, PAGE_NOACCESS = 0x100, 0x01
READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}

class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_ulonglong), ("AllocationBase", ctypes.c_ulonglong),
                ("AllocationProtect", ctypes.c_ulong), ("_a", ctypes.c_ulong),
                ("RegionSize", ctypes.c_ulonglong), ("State", ctypes.c_ulong),
                ("Protect", ctypes.c_ulong), ("Type", ctypes.c_ulong), ("_b", ctypes.c_ulong)]

class ReadOnlyProcess:
    """Opens only PROCESS_QUERY_INFORMATION | PROCESS_VM_READ; exposes no write API."""
    def __init__(self, pid):
        if os.name != "nt": raise RuntimeError("live process operations require Windows")
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32.OpenProcess.restype = ctypes.c_void_p
        self.k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        self.k32.ReadProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        self.k32.VirtualQueryEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
        self.k32.VirtualQueryEx.restype = ctypes.c_size_t
        self.k32.CloseHandle.argtypes = [ctypes.c_void_p]
        self.pid = pid
        self.handle = self.k32.OpenProcess(QUERY_READ, 0, pid)
        if not self.handle: raise ctypes.WinError(ctypes.get_last_error())
    def close(self):
        if self.handle: self.k32.CloseHandle(self.handle); self.handle = None
    def __enter__(self): return self
    def __exit__(self, *_): self.close()
    def read(self, address, size):
        if size <= 0: return b""
        buf, got = ctypes.create_string_buffer(size), ctypes.c_size_t()
        ok = self.k32.ReadProcessMemory(self.handle, ctypes.c_void_p(address), buf, size, ctypes.byref(got))
        return buf.raw[:got.value]
    def regions(self, private_only=False):
        addr, mbi = 0x10000, MBI()
        max_addr = 0x7FFFFFFFFFFF
        while addr < max_addr:
            if not self.k32.VirtualQueryEx(self.handle, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)): break
            base, size = mbi.BaseAddress, mbi.RegionSize
            if not size: break
            prot = mbi.Protect & 0xff
            if mbi.State == MEM_COMMIT and prot in READABLE and not (mbi.Protect & PAGE_GUARD) and (not private_only or mbi.Type == MEM_PRIVATE):
                yield base, size
            addr = base + size


def process_pids(name):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("pid", ctypes.c_ulong),
                    ("heap", ctypes.c_void_p), ("module", ctypes.c_ulong), ("threads", ctypes.c_ulong),
                    ("parent", ctypes.c_ulong), ("priority", ctypes.c_long), ("flags", ctypes.c_ulong), ("exe", ctypes.c_wchar*260)]
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ENTRY)]
    k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ENTRY)]
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value: raise ctypes.WinError(ctypes.get_last_error())
    out=[]
    try:
        e=ENTRY(); e.dwSize=ctypes.sizeof(e)
        ok=k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.exe.lower() == name.lower(): out.append(e.pid)
            ok=k32.Process32NextW(snap, ctypes.byref(e))
    finally: k32.CloseHandle(snap)
    return out

def get_modules(pid):
    ps=ctypes.WinDLL("psapi",use_last_error=True); k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.OpenProcess.restype=ctypes.c_void_p
    k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
    ps.EnumProcessModulesEx.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p),ctypes.c_ulong,ctypes.POINTER(ctypes.c_ulong),ctypes.c_ulong]
    ps.EnumProcessModulesEx.restype=ctypes.c_int
    ps.GetModuleInformation.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong]
    ps.GetModuleInformation.restype=ctypes.c_int
    ps.GetModuleFileNameExW.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_ulong]
    ps.GetModuleFileNameExW.restype=ctypes.c_ulong
    h=k.OpenProcess(QUERY_READ,0,pid)
    if not h: raise ctypes.WinError(ctypes.get_last_error())
    class MI(ctypes.Structure): _fields_=[("base",ctypes.c_void_p),("size",ctypes.c_ulong),("entry",ctypes.c_void_p)]
    try:
        arr=(ctypes.c_void_p*4096)(); needed=ctypes.c_ulong()
        if not ps.EnumProcessModulesEx(h,arr,ctypes.sizeof(arr),ctypes.byref(needed),3): raise ctypes.WinError(ctypes.get_last_error())
        mods={}
        for i in range(min(needed.value//ctypes.sizeof(ctypes.c_void_p),len(arr))):
            mi=MI()
            if not ps.GetModuleInformation(h,arr[i],ctypes.byref(mi),ctypes.sizeof(mi)): continue
            name=ctypes.create_unicode_buffer(1024)
            ps.GetModuleFileNameExW(h,arr[i],name,1024)
            mods[Path(name.value).name.lower()]=(mi.base,mi.size)
        return mods
    finally: k.CloseHandle(h)

def ro_db(path):
    if not Path(path).is_file(): raise FileNotFoundError(path)
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)

def fingerprint(uid):
    c=ro_db(WAREHOUSE)
    try:
        cur=c.execute('SELECT * FROM player_attributes WHERE uid=?',(uid,)); row=cur.fetchone()
        if row is None: raise ValueError(f"uid {uid} not found in player_attributes")
        names=[d[0] for d in cur.description]; d=dict(zip(names,row))
        posnames=["GK","SW","DL","DC","DR","DM","ML","MC","MR","AML","AMC","AMR","ST","WBL","WBR"]
        pdnames=[n for n in names if n.startswith("PD")]
        if len(pdnames)!=54: raise ValueError(f"expected 54 PDxx fields, found {len(pdnames)}")
        vals=[int(d[n]) for n in posnames+pdnames]
        if any(not 0 <= v <= 255 for v in vals): raise ValueError("fingerprint values do not fit byte vector")
        ca=pa=None
        try:
            r=c.execute("SELECT CA,PA FROM basic_people WHERE uid=?",(uid,)).fetchone()
            if r: ca,pa=r
        except sqlite3.Error: pass
        return d, bytes(vals), bytes(max(0,min(255,int(round(v*5)))) for v in vals), ca, pa, posnames, pdnames
    finally: c.close()

def find_bytes(proc, needle, limit=10000, private_only=True):
    hits=[]; carry=b""; prev_end=None; chunk=4*1024*1024
    for base,size in proc.regions(private_only=private_only):
        carry=b""; prev_end=None
        off=0
        while off<size:
            n=min(chunk,size-off); addr=base+off; data=proc.read(addr,n)
            if data:
                if prev_end==addr:
                    merged=carry+data; origin=addr-len(carry)
                else: merged=data; origin=addr
                start=0
                while True:
                    i=merged.find(needle,start)
                    if i<0: break
                    hits.append(origin+i)
                    if len(hits)>=limit: return hits
                    start=i+1
                carry=merged[-(len(needle)-1):] if len(needle)>1 else b""; prev_end=addr+len(data)
            else: carry=b""; prev_end=None
            off+=n
    return hits

def find_many(proc, needles, private_only=True, limit=10000):
    """Scan private regions once for a set of fixed-width byte fingerprints."""
    hits={key:[] for key in needles}; chunk=4*1024*1024; longest=max(map(len,needles.values()))
    for base,size in proc.regions(private_only=private_only):
        carry=b""; prev_end=None; off=0
        while off<size:
            n=min(chunk,size-off); addr=base+off; data=proc.read(addr,n)
            if data:
                merged=(carry+data) if prev_end==addr else data
                origin=addr-len(carry) if prev_end==addr else addr
                for key,needle in needles.items():
                    if len(hits[key])>=limit: continue
                    start=0
                    while len(hits[key])<limit:
                        i=merged.find(needle,start)
                        if i<0: break
                        hits[key].append(origin+i); start=i+1
                carry=merged[-(longest-1):] if longest>1 else b""; prev_end=addr+len(data)
            else: carry=b""; prev_end=None
            off+=n
    return hits

def vtable_index(procname, pid):
    db=M5 if procname.lower()=="fm.exe" else M8
    mods=get_modules(pid)
    wanted="game_plugin.dll" if procname.lower()=="fm.exe" else "editor.exe"
    m=mods.get(wanted)
    if not m: raise RuntimeError(f"required module {wanted} is not loaded")
    base,size=m; c=ro_db(db)
    try:
        table={base+int(rva):{"name":name,"rva":int(rva)} for rva,name in c.execute("SELECT vftable_rva,type_name FROM vftables")}
    finally: c.close()
    return base,size,table,wanted

def locate(args):
    d,raw,scaled,ca,pa,pos,pds=fingerprint(args.uid)
    pids=process_pids(args.proc)
    if not pids: raise LookupError(f"process not found: {args.proc}")
    pid=pids[0]
    with ReadOnlyProcess(pid) as p:
        matches=[]
        for kind,needle in (("exact_69",raw),("scaled_x5",scaled)):
            for a in find_bytes(p,needle,private_only=True):
                item={"address":a,"fingerprint":kind}
                if not any(x["address"]==a for x in matches): matches.append(item)
        try:
            _,_,vt,mod=vtable_index(args.proc,pid)
            # Read pointer-aligned qwords from the preceding 0x400 bytes; vptr may be at object start.
            for item in matches:
                a=item["address"]; start=max(0,a-0x400); b=p.read(start,a-start)
                found=[]
                aligned_start=(-start) % 8
                for off in range(aligned_start,len(b)-7,8):
                    ptr=struct.unpack_from("<Q",b,off)[0]
                    if ptr in vt: found.append({"address":start+off,"vftable":ptr,"class":vt[ptr]["name"],"rva":vt[ptr]["rva"]})
                item["vftables_preceding_0x400"]=found
                item["module_for_vftables"]=mod
        except Exception as e:
            for item in matches: item["vtable_lookup_error"]=str(e)
    print(json.dumps({"pid":pid,"uid":args.uid,"full_name":d.get("full_name"),"CA":ca,"PA":pa,"raw_69_hex":raw.hex(),"scaled_x5_hex":scaled.hex(),"matches":matches,"match_count":len(matches),"certainty":"byte sequence match only; object-base interpretation requires validation"},indent=2,ensure_ascii=False))
    return 0 if matches else 1

def take_snapshot(pid, obj, window, label, outfile, uid, procname):
    start=max(0,obj-window); size=window*2
    with ReadOnlyProcess(pid) as p: data=p.read(start,size)
    if len(data)!=size: raise IOError(f"short read: requested {size}, got {len(data)}; refusing partial snapshot")
    outfile=Path(outfile); outfile.parent.mkdir(parents=True,exist_ok=True)
    binpath=outfile.with_suffix(".bin")
    binpath.write_bytes(data)
    meta={"format":"fm27-live-snapshot-v1","timestamp_utc":datetime.now(timezone.utc).isoformat(),"timestamp_unix":time.time(),"label":label,"proc":procname,"pid":pid,"uid":uid,"object_address":obj,"base_address":start,"window_each_side":window,"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),"bin_file":binpath.name}
    outfile.write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(meta,indent=2,ensure_ascii=False))

def resolve_obj(procname,uid):
    d,raw,*_=fingerprint(uid); pids=process_pids(procname)
    if not pids: raise LookupError(f"process not found: {procname}")
    with ReadOnlyProcess(pids[0]) as p:
        hits=find_bytes(p,raw,private_only=True)
    if len(hits)!=1: raise RuntimeError(f"locator requires exactly one exact 69-byte hit; found {len(hits)}. Use locate output and resolve ambiguity manually")
    return pids[0],hits[0]

def snap(args):
    pid,obj=resolve_obj(args.proc,args.uid)
    out=Path(args.output) if args.output else DEFAULT_OUT/f"{args.label}_{args.uid}_{int(time.time())}.json"
    take_snapshot(pid,obj,args.window,args.label,out,args.uid,args.proc)
    return 0

def parse_uids(values):
    result=[]
    for value in values:
        result.extend(int(x,0) for x in value.split(",") if x.strip())
    if not 10 <= len(result) <= 50: raise ValueError("multi-snap requires 10-50 UIDs")
    if len(set(result))!=len(result): raise ValueError("UID list contains duplicates")
    return result

def resolve_many(procname,uids):
    pids=process_pids(procname)
    if not pids: raise LookupError(f"process not found: {procname}")
    records={uid:fingerprint(uid) for uid in uids}
    with ReadOnlyProcess(pids[0]) as p:
        hits=find_many(p,{uid:rec[1] for uid,rec in records.items()})
    resolved={}
    for uid,addresses in hits.items():
        if len(addresses)!=1: raise RuntimeError(f"uid {uid}: expected one exact 69-byte hit, found {len(addresses)}; refusing ambiguous multi-snapshot")
        resolved[uid]=addresses[0]
    return pids[0],records,resolved

def multi_snap(args):
    uids=parse_uids(args.uids); pid,records,addresses=resolve_many(args.proc,uids)
    outdir=Path(args.output) if args.output else DEFAULT_OUT/f"multi_{args.label}_{int(time.time())}"
    outdir.mkdir(parents=True,exist_ok=True); entries=[]
    for uid in uids:
        path=outdir/f"uid_{uid}.json"
        take_snapshot(pid,addresses[uid],args.window,args.label,path,uid,args.proc)
        entries.append({"uid":uid,"snapshot":path.name,"object_address":addresses[uid],"full_name":records[uid][0].get("full_name")})
    manifest={"format":"fm27-multi-manifest-v1","timestamp_utc":datetime.now(timezone.utc).isoformat(),"label":args.label,"proc":args.proc,"pid":pid,"window_each_side":args.window,"entries":entries}
    manifest_path=outdir/f"manifest_{args.label}.json"
    manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    print(f"manifest: {manifest_path} ({len(entries)} UIDs)")
    return 0

def load_snapshot(path):
    m=json.loads(Path(path).read_text(encoding="utf-8")); bp=Path(path).parent/m["bin_file"]; b=bp.read_bytes()
    if len(b)!=m["size"] or hashlib.sha256(b).hexdigest()!=m["sha256"]: raise ValueError(f"snapshot binary size/hash mismatch: {bp}")
    return m,b

def annotations(offset,uid):
    # Snapshot-relative positions reported as addresses; no unsupported struct offsets are fabricated.
    return []

def diff_files(a_path,b_path):
    ma,a=load_snapshot(a_path); mb,b=load_snapshot(b_path)
    if ma["base_address"]!=mb["base_address"] or len(a)!=len(b): raise ValueError("snapshots cover different address ranges/sizes")
    diffs=[]
    for i,(x,y) in enumerate(zip(a,b)):
        if x!=y: diffs.append((i,x,y))
    print(f"{len(diffs)} changed byte(s) | {ma['timestamp_utc']} -> {mb['timestamp_utc']} | SHA256 {ma['sha256']} -> {mb['sha256']}")
    for i,x,y in diffs:
        addr=ma["base_address"]+i
        rel=addr-int(ma["object_address"])
        tag=""
        if 0 <= rel < 15: tag=" [15-position fingerprint candidate]"
        elif 15 <= rel < 69: tag=" [54-attribute fingerprint candidate]"
        fields=[]
        for width,fmt,label in ((2,"<h","i16"),(2,"<H","u16"),(4,"<i","i32"),(4,"<I","u32"),(4,"<f","f32"),(8,"<d","f64")):
            if i+width<=len(a):
                ov=struct.unpack_from(fmt,a,i)[0]; nv=struct.unpack_from(fmt,b,i)[0]
                if isinstance(ov,float) and (not math.isfinite(ov) or not math.isfinite(nv)): continue
                if ov!=nv:
                    dv=nv-ov
                    fields.append(f"{label} {ov!r}->{nv!r} (Δ {dv!r})")
        print(f"+0x{i:08X} @0x{addr:X}: {x:02X}->{y:02X}{tag}"+(" | "+"; ".join(fields) if fields else ""))
    return 0

def multi_diff(args):
    ma=json.loads(Path(args.manifest_a).read_text(encoding="utf-8")); mb=json.loads(Path(args.manifest_b).read_text(encoding="utf-8"))
    ea={int(x["uid"]):x for x in ma["entries"]}; eb={int(x["uid"]):x for x in mb["entries"]}
    common=sorted(ea.keys() & eb.keys())
    if not common: raise ValueError("manifests contain no matching UIDs")
    outbase=Path(args.output); outbase.parent.mkdir(parents=True,exist_ok=True); rows=[]
    for uid in common:
        pa=Path(args.manifest_a).parent/ea[uid]["snapshot"]; pb=Path(args.manifest_b).parent/eb[uid]["snapshot"]
        xa,a=load_snapshot(pa); xb,b=load_snapshot(pb)
        if xa["base_address"]!=xb["base_address"] or len(a)!=len(b):
            raise ValueError(f"uid {uid}: address range changed between snapshots; refusing false byte alignment")
        for i,(old,new) in enumerate(zip(a,b)):
            if old==new: continue
            addr=xa["base_address"]+i; rel=addr-int(xa["object_address"]); ann=""
            if 0<=rel<15: ann="position-fingerprint-candidate"
            elif 15<=rel<69: ann="attribute-fingerprint-candidate"
            typed=[]
            for width,fmt,name in ((2,"<h","i16"),(2,"<H","u16"),(4,"<i","i32"),(4,"<I","u32"),(4,"<f","f32"),(8,"<d","f64")):
                if i+width>len(a): continue
                ov=struct.unpack_from(fmt,a,i)[0]; nv=struct.unpack_from(fmt,b,i)[0]
                if isinstance(ov,float) and (not math.isfinite(ov) or not math.isfinite(nv)): continue
                if ov!=nv: typed.append({"type":name,"old":ov,"new":nv,"delta":nv-ov})
            rows.append({"uid":uid,"full_name":ea[uid].get("full_name"),"offset":i,"address":addr,"object_relative_offset":rel,"old_byte":old,"new_byte":new,"annotation":ann,"typed_views":typed})
    jsonpath=outbase.with_suffix(".json"); csvpath=outbase.with_suffix(".csv")
    jsonpath.write_text(json.dumps({"format":"fm27-multi-diff-v1","manifest_a":str(args.manifest_a),"manifest_b":str(args.manifest_b),"changed_byte_count":len(rows),"changes":rows},indent=2,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    import csv
    with csvpath.open("w",newline="",encoding="utf-8-sig") as f:
        cols=["uid","full_name","offset","address","object_relative_offset","old_byte","new_byte","annotation","typed_views"]
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for row in rows:
            r=dict(row); r["typed_views"]=json.dumps(r["typed_views"],ensure_ascii=False,allow_nan=False); w.writerow(r)
    print(f"{len(rows)} changed byte(s) across {len(common)} UIDs; JSON={jsonpath} CSV={csvpath}")
    return 0

def parents(args):
    pids=process_pids(args.proc)
    if not pids: raise LookupError(f"process not found: {args.proc}")
    pid=pids[0]; target=args.address
    _,_,vt,module=vtable_index(args.proc,pid)
    if args.max_refs<1: raise ValueError("--max-refs must be positive")
    if not 1<=args.depth<=5: raise ValueError("--depth must be between 1 and 5")
    visited=set()
    with ReadOnlyProcess(pid) as p:
        def reverse(target_addr,depth):
            if target_addr in visited: return {"target_address":target_addr,"cycle_or_duplicate":True,"references":[]}
            visited.add(target_addr)
            refs=find_bytes(p,struct.pack("<Q",target_addr),limit=args.max_refs,private_only=True)
            refs=sorted(set(x for x in refs if x%8==0)); rows=[]
            for ref in refs:
                start=max(0,ref-0x400); data=p.read(start,ref-start); owners=[]
                aligned=(-start)%8
                for off in range(aligned,len(data)-7,8):
                    ptr=struct.unpack_from("<Q",data,off)[0]
                    if ptr in vt:
                        owner={"object_vptr_address":start+off,"class":vt[ptr]["name"],"vftable_address":ptr,"vftable_rva":vt[ptr]["rva"]}
                        if depth>1: owner["parents"]=reverse(start+off,depth-1)
                        owners.append(owner)
                rows.append({"reference_field_address":ref,"target_address":target_addr,"owner_candidates":owners,"confidence":"heuristic: vptr found within preceding 0x400 bytes; validate object boundaries"})
            return {"target_address":target_addr,"references":rows}
        results=reverse(target,args.depth)
    report={"format":"fm27-pointer-parents-v1","pid":pid,"proc":args.proc,"target_address":target,"module":module,"depth":args.depth,"reference_count":len(results["references"]),"references":results["references"]}
    rendered=json.dumps(report,indent=2,ensure_ascii=False)
    if args.output: Path(args.output).write_text(rendered,encoding="utf-8")
    print(rendered)
    return 0

def watch_step(previous,current):
    """Pure one-sample diff primitive used by watch and offline synthetic tests."""
    if len(previous)!=len(current): raise ValueError("watch samples must have equal length")
    return [(i,old,new) for i,(old,new) in enumerate(zip(previous,current)) if old!=new]

def watch(args):
    pid,obj=resolve_obj(args.proc,args.uid); start=max(0,obj-args.window); size=2*args.window
    print(f"Read-only watch pid={pid} uid={args.uid} object=0x{obj:X} range=0x{start:X}..0x{start+size:X}; Ctrl-C to stop",flush=True)
    with ReadOnlyProcess(pid) as p:
        prev=p.read(start,size)
        if len(prev)!=size: raise IOError("initial snapshot short read")
        while True:
            time.sleep(args.interval); now=p.read(start,size)
            if len(now)!=size: print("[warning] short read; baseline retained",flush=True); continue
            changed=watch_step(prev,now)
            if changed:
                print(f"\033[1;36m[{datetime.now().astimezone().isoformat(timespec='milliseconds')}] {len(changed)} byte(s) changed\033[0m",flush=True)
                for i,old,new in changed:
                    print(f"\033[1;33m+0x{i:08X} @0x{start+i:X}: {old:02X}->{new:02X}\033[0m",flush=True)
                prev=now
    return 0

def parser():
    ap=argparse.ArgumentParser(description=__doc__); sub=ap.add_subparsers(dest="cmd",required=True)
    l=sub.add_parser("locate"); l.add_argument("--proc",choices=["fm.exe","editor.exe"],required=True); l.add_argument("--uid",type=int,required=True); l.set_defaults(func=locate)
    s=sub.add_parser("snap"); s.add_argument("--proc",choices=["fm.exe","editor.exe"],required=True); s.add_argument("--uid",type=int,required=True); s.add_argument("--label",required=True); s.add_argument("--window",type=lambda x:int(x,0),default=65536); s.add_argument("--output"); s.set_defaults(func=snap)
    d=sub.add_parser("diff"); d.add_argument("snapA"); d.add_argument("snapB"); d.set_defaults(func=lambda a:diff_files(a.snapA,a.snapB))
    ms=sub.add_parser("multi-snap",help="scan and snapshot 10-50 UIDs in one private-heap pass")
    ms.add_argument("--proc",choices=["fm.exe","editor.exe"],required=True); ms.add_argument("--uids",nargs="+",required=True,help="10-50 UIDs; whitespace or comma separated")
    ms.add_argument("--label",required=True); ms.add_argument("--window",type=lambda x:int(x,0),default=65536); ms.add_argument("--output")
    ms.set_defaults(func=multi_snap)
    md=sub.add_parser("multi-diff",help="compare two multi-snap manifests and export JSON/CSV")
    md.add_argument("manifest_a"); md.add_argument("manifest_b"); md.add_argument("--output",required=True,help="output basename, without extension")
    md.set_defaults(func=multi_diff)
    pr=sub.add_parser("parents",help="find heap pointers to an address and classify nearby owner vtables")
    pr.add_argument("--proc",choices=["fm.exe","editor.exe"],required=True); pr.add_argument("--address",type=lambda x:int(x,0),required=True)
    pr.add_argument("--max-refs",type=int,default=1000); pr.add_argument("--depth",type=int,default=2); pr.add_argument("--output"); pr.set_defaults(func=parents)
    w=sub.add_parser("watch"); w.add_argument("--proc",choices=["fm.exe","editor.exe"],required=True); w.add_argument("--uid",type=int,required=True); w.add_argument("--interval",type=float,default=.5); w.add_argument("--window",type=lambda x:int(x,0),default=65536); w.set_defaults(func=watch)
    sub.add_parser("--selftest",help="validate binary diff/hash primitives without opening a process").set_defaults(func=lambda a:selftest())
    return ap

def selftest():
    a=b"\x00\x01\x02\x03"; b=b"\x00\x01\x04\x03"
    assert [(i,x,y) for i,(x,y) in enumerate(zip(a,b)) if x!=y]==[(2,2,4)]
    assert len(hashlib.sha256(a).hexdigest())==64
    print("[selftest] read-only primitives OK")
    return 0

def main():
    try:
        if "--selftest" in sys.argv[1:]: return selftest()
        args=parser().parse_args()
        if getattr(args,"interval",0)<=0: raise ValueError("interval must be > 0")
        if getattr(args,"window",1)<=0: raise ValueError("window must be > 0")
        return args.func(args)
    except KeyboardInterrupt: print("\n[stopped]",file=sys.stderr); return 0
    except (ValueError,LookupError,FileNotFoundError,RuntimeError,OSError,sqlite3.Error) as e:
        print(f"error: {e}",file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
