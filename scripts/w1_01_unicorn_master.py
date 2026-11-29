"""Trace numbered FM27 tables with bounded Unicorn execution of editor.exe."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter

import fm27_config as cfg
import unicorn as u
from unicorn import x86_const as x
import zstandard as zstd
from w1_01_rtti_factory import (Image, OUT, FACTORY, POOL, DB_LOADED, DB_VERSION_VAS,
                                STRING_READER, ARCHIVE_READER_SLOT)

STACK, HEAP, ENV, STUB = 0x100000000, 0x200000000, 0x300000000, 0x400000000
SS, HS = 0x100000, 0x4000000
STREAM_PTR, STREAM, VTABLE, TLS, CTX = (ENV + i*0x1000 for i in range(5))
RSP = STACK+SS-0x108
ARGS = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)


def frames(region):
    while region.startswith(cfg.ZSTD_MAGIC):
        dec = zstd.ZstdDecompressor().decompressobj()
        data = dec.decompress(region)
        if not dec.eof:
            raise ValueError('truncated FMF Zstandard frame')
        yield data
        region = dec.unused_data
    if region:
        raise ValueError('unexpected trailing FMF bytes')


def numbered(archive, emu=None):
    raw = cfg.dat_path(archive+'_db.dat').read_bytes()
    if raw[:8] != cfg.DAT_MAGIC + struct.pack('<H', cfg.DB_VERSION) or raw[12:21] != cfg.FMF_MAGIC:
        raise ValueError(f'{archive}: invalid FM27 envelope')
    # Outer version pair is distinct from the numbered-payload schema (4000).
    if emu is not None:
        wire_version, revision = struct.unpack_from('<HH',raw,8)
        emu.mu.mem_write(CTX+0x720,struct.pack('<HH',wire_version,revision))
        emu.mu.mem_write(0x1420CDBDA,struct.pack('<HH',revision,wire_version))
        emu.archive_version = dict(version=wire_version,revision=revision)
    toc, base = (21+i for i in struct.unpack_from('<QQ', raw, 21))
    if not 37 <= base <= toc < len(raw) or raw[toc:toc+9] != cfg.FMF_MAGIC:
        raise ValueError(f'{archive}: invalid FMF offsets')
    directory = b''.join(frames(raw[toc+9:]))
    pos = 0
    def take(n):
        nonlocal pos
        end = pos+n
        if end > len(directory):
            raise ValueError('truncated directory')
        data = directory[pos:end]
        pos = end
        return data
    def uint():
        return struct.unpack('<I', take(4))[0]
    def text():
        return take(uint()).decode('utf-8')
    folder = text()
    if folder != archive+'_db':
        raise ValueError(f'unexpected FMF root {folder!r}')
    entries = {}
    for _ in range(uint()):
        name = text()+text()
        off, packed, size, _, _ = struct.unpack('<5Q', take(40))
        if off+packed > toc-base:
            raise ValueError(f'{name}: outside FMF data')
        if match := re.fullmatch(r'table_(\d+)\.dat', name):
            tid = int(match[1])
            if tid in entries:
                raise ValueError(f'duplicate table {tid}')
            entries[tid] = (off, packed, size)
    if uint() != 0 or pos != len(directory):
        raise ValueError('unexpected directory tail')
    for tid, (off, packed, size) in sorted(entries.items()):
        hits = [b for b in frames(raw[base+off:base+off+packed]) if len(b)==size]
        if len(hits)!=1:
            raise ValueError(f'{archive}/{tid}: expected one size-matched frame, got {len(hits)}')
        yield tid, hits[0]


class Fault(Exception):
    def __init__(self, va, reason):
        self.va, self.reason = va, reason
        super().__init__(f'{va:#x}: {reason}')


class EditorEmulator:
    def __init__(self, image):
        self.image = image
        self.mu = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        mu = self.mu
        for addr, size in [(image.base,(image.pe.OPTIONAL_HEADER.SizeOfImage+4095)&~4095),
                           (STACK,SS),(HEAP,HS),(ENV,0x20000),(STUB,0x20000)]:
            mu.mem_map(addr,size)
        mu.mem_write(image.base,image.mapped)
        mu.mem_write(STUB,b'\xc3'*0x20000)
        mu.reg_write(x.UC_X86_REG_GS_BASE,TLS)
        self.qwrite(TLS+0x30,TLS)
        self.qwrite(TLS+0x58,TLS+0x100)
        for i in range(32):
            self.qwrite(TLS+0x100+8*i,ENV+0x10000+i*0x800)
            mu.mem_write(ENV+0x10004+i*0x800,b'\xff\xff\xff\x7f')
        self.qwrite(STREAM_PTR,STREAM)
        self.qwrite(STREAM,VTABLE)
        for i in range(32):
            self.qwrite(VTABLE+i*8, STUB+0x100+i*8)
        self.imports = {}
        image.pe.parse_data_directories(directories=[1])
        for dll in getattr(image.pe,'DIRECTORY_ENTRY_IMPORT',[]):
            for imp in dll.imports:
                addr = STUB+0x1000+len(self.imports)*8
                self.imports[addr] = imp.name.decode() if imp.name else f'{dll.dll!r}#{imp.ordinal}'
                self.qwrite(imp.address,addr)
        mu.hook_add(u.UC_HOOK_CODE,self.stub,begin=STUB,end=STUB+0x1ffff)
        mu.hook_add(u.UC_HOOK_MEM_INVALID,self.invalid)
        self.patch(POOL, STUB+0x300)
        self.patch(STRING_READER, STUB+0x308)
        self.patch(0x140FAA0A0, STUB+0x310)  # cold init 0x140faa17e: 0x18-byte element
        self.patch(0x140722830, STUB+0x318)  # cold init 0x14072290e: 0x48-byte element
        for address in DB_LOADED:
            mu.mem_write(address,b'\x01')
        # Empty lookup vectors: loaded database cross-references are not synthesized.
        self.qwrite(ENV+0x5000+0x80,ENV+0x6000)
        for va in (0x1420CD4C8,0x1420CD4D0,0x1420CD4D8,0x1420CD4E0,0x1420CD510,0x1420CD518,0x1420CD520,0x1420CD550):
            self.qwrite(va,ENV+0x5000)
        for va in DB_VERSION_VAS:
            mu.mem_write(va,struct.pack('<H',cfg.DB_VERSION))
        self.qwrite(0x1420CE300,ENV+0x7000)
        self.qwrite(ENV+0x7000,ENV+0x7100)
        self.qwrite(ENV+0x7128,STUB+0x320)
        self.heap = HEAP
        self.allocs = {}

    def patch(self, va, stub):
        self.mu.mem_write(va,b'\x48\xb8'+struct.pack('<Q',stub)+b'\xff\xe0')

    def qwrite(self, addr, value):
        self.mu.mem_write(addr,struct.pack('<Q',value))

    def qread(self, addr):
        return struct.unpack('<Q', self.mu.mem_read(addr,8))[0]

    def alloc(self, n):
        size = max(16,(n+15)&~15)
        addr = self.heap
        if not 0 < n <= HS or addr+size > HEAP+HS:
            raise ValueError(f'invalid allocation size {n:#x}')
        self.heap += size
        self.allocs[addr] = n
        self.mu.mem_write(addr,b'\0'*size)
        return addr

    def invalid(self, mu, access, address, size, value, _):
        self.fault = Fault(mu.reg_read(x.UC_X86_REG_RIP),f'memory access {access} at {address:#x}, size {size}')
        return False

    def read(self, stream, dst, n, caller, kind=None):
        if stream!=STREAM or self.pos+n>self.end:
            raise ValueError(f'invalid stream read: stream={stream:#x}, pos={self.pos}, n={n}, end={self.end}')
        data = self.payload[self.pos:self.pos+n]
        inside = self.obj and self.obj<=dst<self.obj+self.allocs[self.obj]
        off = dst-self.obj if inside else None
        if kind is None:
            kind = ('this' if inside else 'stack' if STACK<=dst<STACK+SS else
                    'heap' if HEAP<=dst<HEAP+HS else 'global')
        self.reads.append(dict(wire_pos=self.pos,n=n,dst_kind=kind,obj_off=off,caller=hex(caller),
                               u_val=int.from_bytes(data,'little') if n in (1,2,4,8) else None))
        self.pos += n
        return data

    def stub(self, mu, addr, size, _):
        caller = self.qread(mu.reg_read(x.UC_X86_REG_RSP))
        a,b,c,d = (mu.reg_read(reg) for reg in ARGS)
        try:
            if addr == STUB+0x128:
                data = self.read(a,b,c,caller)
                if c:
                    mu.mem_write(b,data)
                ret = c
            elif addr == STUB+0x300:
                ret = self.alloc(b)
            elif addr in (STUB+0x310,STUB+0x318):
                ret = self.alloc(0x18 if addr==STUB+0x310 else 0x48)
            elif addr==STUB+0x320 and caller==0x140AD6926:
                ret = 1  # select no synthetic berth value in national-team-container reader
            elif addr == STUB+0x308:
                # 0x140001a49 reads u32 length, 0x140001c58 reads bytes.
                # Reproduce the non-interning path: refcount, byte count, text, NUL.
                n = int.from_bytes(self.read(a,c,4,caller,'str_len'),'little')
                limit = self.qread(0x142029900)
                if n and (not n<limit or n>0x100000):
                    raise ValueError(f'string length {n} outside trace limit')
                if n:
                    data = self.read(a,c,n,caller,'str_body')
                    buf = self.alloc(n+9)
                    mu.mem_write(buf,struct.pack('<II',1,n)+data+b'\0')
                    ptr = buf+4
                else:
                    ptr = self.qread(0x1420CB348)
                self.qwrite(c,ptr)
                mu.mem_write(b,b'\0'*4)
                ret = b
            else:
                name = self.imports.get(addr)
                if name in ('memcpy','memmove'):
                    mu.mem_write(a,bytes(mu.mem_read(b,c)))
                    ret = a
                elif name=='memset' and c<=HS:
                    mu.mem_write(a,bytes([b&255])*c)
                    ret = a
                elif name in ('free','_free_base'):
                    ret = 0
                elif name in ('malloc','_malloc_base'):
                    ret = self.alloc(a)
                elif name in ('GetCurrentThreadId','InterlockedPopEntrySList'):
                    ret = 2 if name=='GetCurrentThreadId' else 0
                elif name == 'strlen':
                    for ret in range(0x100000):
                        if mu.mem_read(a+ret,1)==b'\0':
                            break
                    else:
                        raise ValueError('unterminated strlen input')
                else:
                    raise ValueError(f'unhandled import {name}' if name else f'unhandled stream/stub {addr-STUB:#x}')
            mu.reg_write(x.UC_X86_REG_RAX,ret)
        except (ValueError,u.UcError) as exc:
            self.fault = Fault(caller,str(exc))
            mu.emu_stop()

    def call(self, va, *args, stack=()):
        self.fault = None
        self.mu.mem_write(RSP,struct.pack('<16Q',STUB,0,0,0,0,*stack,*([0]*(11-len(stack)))))
        self.mu.reg_write(x.UC_X86_REG_RSP,RSP)
        self.mu.reg_write(x.UC_X86_REG_RAX,0)
        for reg,val in zip(ARGS,(*args,0,0,0,0)):
            self.mu.reg_write(reg,val)
        try:
            self.mu.emu_start(va,STUB,count=100_000_000)
        except u.UcError as exc:
            raise self.fault or Fault(self.mu.reg_read(x.UC_X86_REG_RIP),str(exc)) from exc
        if self.fault:
            raise self.fault
        rip = self.mu.reg_read(x.UC_X86_REG_RIP)
        if rip != STUB:
            raise Fault(rip,'instruction budget exhausted')
        return self.mu.reg_read(x.UC_X86_REG_RAX)

    def construct(self, tid, flag):
        self.heap = HEAP
        self.allocs.clear()
        self.obj = 0
        self.reads = []
        return self.call(FACTORY,tid,flag)

    def row(self, tid, flag, a7, index, reader_slot):
        self.mu.mem_write(STREAM+8,struct.pack('<III',1000,self.stream_flags,0))
        self.obj = self.construct(tid,flag)
        if self.obj not in self.allocs:
            raise Fault(FACTORY,f'factory did not return a tracked object ({self.obj:#x})')
        vt = self.qread(self.obj)
        slot = self.qread(vt+reader_slot*8)
        if not self.image.code(slot):
            raise Fault(FACTORY,f'invalid slot[{reader_slot}] at {slot:#x}')
        self.last_vtable, self.last_slot = vt, slot
        if reader_slot==ARCHIVE_READER_SLOT:
            ret = self.call(slot,self.obj,STREAM_PTR,1,CTX,stack=(tid,index,a7,0))
        else:
            ret = self.call(slot,self.obj,STREAM_PTR,0,cfg.DB_VERSION,stack=(0,0,a7,0))
        if ret&255!=1:
            raise Fault(slot,f'slot[{reader_slot}] returned AL={ret&255:#x}')


def trace(emu, archive, tid, payload, probe=False, stream_flags=None, reader_slot=ARCHIVE_READER_SLOT,
          sample_rows=50):
    end = len(payload)-9
    if (end<13 or payload[:8]!=cfg.DAT_MAGIC+struct.pack('<H',cfg.DB_VERSION)
            or payload[end:end+5]!=b'\0\0\0\0\1'):
        raise ValueError(f'{archive}/{tid}: invalid payload envelope or footer marker')
    compact = tid in (0,72) and reader_slot==ARCHIVE_READER_SLOT
    emu.stream_flags = (2 if compact else 0) if stream_flags is None else stream_flags
    emu.mu.mem_write(0x1420CDC0A,bytes([int(compact)]))  # gate at 0x140779a2b
    count = struct.unpack_from('<I',payload,8)[0]
    target = min(count,1) if probe else count if count<=1500 else min(count,sample_rows)
    rec = dict(archive=archive,table_id=tid,rows_header=count,rows_target=target,rows_ok=0,
               footer_off=end,footer_hex=payload[end:].hex(),payload_sha256=hashlib.sha256(payload).hexdigest(),
               wire_traces=[],status='held',error=None,reader_slot=reader_slot,stream_flags=emu.stream_flags,
               compact_ref_mode=compact,archive_version=getattr(emu,'archive_version',None))
    emu.payload,emu.pos,emu.end = payload,13,end
    lengths = Counter()
    try:
        for i in range(target):
            start = emu.pos
            if start>=end:
                raise Fault(FACTORY,f'row {i} starts at/after footer')
            flag = payload[start]
            if reader_slot==ARCHIVE_READER_SLOT:
                emu.pos += 1  # separate flag read at real archive callsite 0x1406e532f
            emu.row(tid,flag,int(archive=='server'),i,reader_slot)
            n = emu.pos-start-1
            if not n:
                raise Fault(emu.last_slot,'zero-length decoded body')
            start_read = start + int(reader_slot==ARCHIVE_READER_SLOT)
            for rd in emu.reads:
                if rd['wire_pos']!=start_read:
                    raise Fault(emu.last_slot,'noncontiguous stream trace')
                start_read += rd['n']
            if start_read!=emu.pos:
                raise Fault(emu.last_slot,'stream trace did not cover row body')
            lengths[n] += 1
            last = emu.reads[-1]
            identity = None
            if last['wire_pos']==emu.pos-12 and last['n']==12 and last['obj_off']==8:
                ordinal, dbid, uid = struct.unpack_from('<III',payload,emu.pos-12)
                if ordinal==i and dbid==uid:
                    identity = dict(ordinal=ordinal,dbid=dbid,uid=uid)
            rec['wire_traces'].append(dict(row=i,row_start=start,flag=flag,row_len=n,identity=identity,
                                           vtable_va=emu.last_vtable,reader_va=emu.last_slot,reads=emu.reads))
            rec['rows_ok'] += 1
        if target==count and emu.pos==end:
            rec['status']='closed'
        elif target!=count and len(lengths)==1 and 13+count*(1+next(iter(lengths)))==end:
            rec['status']='sample_fixed'
            rec['fixed_equation']=dict(header=13,rows=count,flag=1,row_len=next(iter(lengths)),total=end)
        elif target>=50 and target<count and len(lengths)>1 and all(r['identity'] for r in rec['wire_traces']):
            rec['status']='sample_variable'
        else:
            rec['error']='row/footer boundary or fixed-length equation not proven'
            if target:
                rec['error_va']=hex(emu.last_slot)
    except Fault as exc:
        rec.update(error=exc.reason,error_va=hex(exc.va),failed_reads=emu.reads)
    rec.update(end_pos=emu.pos, unique_row_lens=sorted(lengths))
    return rec


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest',action='store_true',help='run strict all-table acceptance check')
    p.add_argument('--probe',action='store_true',help='diagnostics: trace at most one row; do not overwrite outputs')
    p.add_argument('--diagnose-flags',choices=(0,2),type=int,help='diagnostics: override stream bit 1; do not overwrite outputs')
    p.add_argument('--diagnose-slot',choices=(17,19),type=int,help='diagnostics: compare one slot; do not overwrite outputs')
    args = p.parse_args(argv)
    try:
        image=Image()
        results=[]
        counts=Counter()
        emu=EditorEmulator(image)
        for arch in ('server','client'):
            for tid,payload in numbered(arch,emu):
                diagnostic = args.probe or args.diagnose_flags is not None or args.diagnose_slot is not None
                rec=trace(emu,arch,tid,payload,args.probe,args.diagnose_flags,args.diagnose_slot or ARCHIVE_READER_SLOT,
                          sample_rows=512 if tid==24 else 50)
                if not diagnostic and rec['status']=='held':
                    alternate=trace(emu,arch,tid,payload,stream_flags=2,reader_slot=19)
                    summary_keys=('reader_slot','stream_flags','status','error','error_va','end_pos','rows_ok')
                    if alternate['status']!='held':
                        alternate['alternate_attempt']={k:rec.get(k) for k in summary_keys}
                        rec=alternate
                    else:
                        rec['alternate_attempt']={k:alternate.get(k) for k in summary_keys}
                counts[arch]+=1
                results.append(rec)
                print(arch,tid,rec['status'],rec['rows_ok'],rec['unique_row_lens'],rec.get('error_va',''),rec['error'],flush=True)
        complete=counts=={'server':59,'client':20} and all(r['status']!='held' for r in results)
        if not diagnostic:
            publish(image,results,complete)
        return int(not complete)
    except (OSError, ValueError, zstd.ZstdError, u.UcError) as exc:
        print(exc,file=sys.stderr)
        return 2


def publish(image, results, complete):
    OUT.mkdir(parents=True,exist_ok=True)
    counts=Counter(r['status'] for r in results)
    count_pass=sum(n for status,n in counts.items() if status!='held')
    result=dict(binary=cfg.EDITOR_EXE.name,sha256=hashlib.sha256(image.raw).hexdigest(),version=cfg.DB_VERSION,
                factory_va=FACTORY,complete=complete,status_counts=dict(counts),tables=results)
    with (OUT/'wire_traces_79of79.json').open('w',encoding='utf-8') as f:
        json.dump(result,f,separators=(',',':'))
    report=['# FM27 numbered table wire trace','',f'`editor.exe` factory `{FACTORY:#x}`. L4=0.',
            f'SHA-256: `{result["sha256"]}`.', '',f'{count_pass}/79 meet their trace criterion: {dict(counts)}.','',
            '## FM27 reader and boundaries','',
            '- L3: The archive caller reads the factory flag at `0x1406e532f`, calls the factory at `0x1406e5346`, and invokes `[vptr+0x88]` (slot 17) at `0x1406e5374`. Therefore the tracer starts with slot 17, not the FM24 slot-19 assumption. A bounded slot-19 comparison is recorded when slot 17 fails its criterion; see the per-table reader below.',
            '- Numbered payload version is `0x0fa0`. The outer `0x0ea9/9` pair also feeds reader context `+0x720/+0x722` (see `0x140ad4740` and `0x1407ef69d`). Global revision gates include `0x140fbb49d` and `0x140fbb69c`.',
            '- `closed`: all declared rows traced, exact cursor at the 9-byte footer, and footer marker `00 00 00 00 01` verified. The final u32 is retained verbatim; its semantics are not asserted.',
            '- `sample_fixed`: at least 50 machine-decoded rows with one observed stride and the exact full-table size equation; unsampled rows were not replayed.',
            '- `sample_variable`: at least 50 machine-decoded rows with multiple lengths and each sampled ordinal / equal dbid and uid verified from the trailing 12-byte object identity read; no full-table closure is claimed.',
            '- The emulator supplies zeroed pools, empty cross-reference vectors, a non-interning string reader and selected host stubs. This is not a claim that all runtime state or resolved objects match the live editor.', '',
            '| Table | Status | Slot | Rows (traced / target / declared) | End / footer | Error |','|---|---|---:|---|---|---|']
    for r in results:
        slot=str(r['reader_slot']) if r['rows_header'] else '—'
        report.append(f"| {r['archive']}/{r['table_id']} | {r['status']} | {slot} | {r['rows_ok']} / {r['rows_target']} / {r['rows_header']} | {r['end_pos']} / {r['footer_off']} | {r.get('error_va','')} {r['error'] or ''} |")
    (OUT/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    (OUT/'DONE.md').write_text('# W1-01\n\n'+('Passed' if complete else 'Held: acceptance not met')+
                               f': {count_pass}/79 meet their trace criteria. {dict(counts)}.\n\n'
                               'See REPORT.md for FM27 slot selection and the limits of sampled evidence.\n',encoding='utf-8')


if __name__=='__main__':
    sys.exit(main())
