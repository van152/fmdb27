"""Read-only FM27 v4000 numbered-table reader (stdlib + zstandard)."""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
from itertools import islice
import json
import re
import struct
import sys
import time

import fm27_config as cfg
from w2_01_grammar import PROGRAMS
import zstandard

OUT = cfg.SCRATCH_DIR / 'w2_01_reader' / 'out'
EVIDENCE = cfg.SCRATCH_DIR / 'w1_01_unicorn' / 'out'
TRACE = EVIDENCE / 'wire_traces_79of79.json'
FACTORY = EVIDENCE / 'fm27_rtti_factory.json'
LAYOUTS = cfg.SCRIPTS_DIR / 'w2_01_layouts.py'
MAGIC = cfg.DAT_MAGIC + struct.pack('<H', cfg.DB_VERSION)
ARCH_HEADER = MAGIC + struct.pack('<HH', 0xEA9, 9)
HEADER, FOOTER = 13, 9
MARKER = b'\0\0\0\0\1'
IDENT = struct.Struct('<III').unpack_from
UINT = {n:struct.Struct('<'+c).unpack_from for n,c in ((1,'B'),(2,'H'),(4,'I'),(8,'Q'))}


class WireError(ValueError):
    """Invalid wire data or a grammar path that has not been established."""


def _frames(region):
    while region:
        if not region.startswith(cfg.ZSTD_MAGIC):
            raise WireError('invalid FMF frame signature')
        dec = zstandard.ZstdDecompressor().decompressobj()
        raw = dec.decompress(region)
        if not dec.eof or len(dec.unused_data) >= len(region):
            raise WireError('incomplete FMF frame')
        yield raw
        region = dec.unused_data


class FM27Archive:
    """Numbered members of one archive; data is never written back.

    Optional `field_names` is keyed by (archive, tid, row0_off); unmapped
    offsets keep col_<off> names. Maps should use the offsets of this build.
    """
    def __init__(self, arch, *, field_names=None):
        if arch not in ('server', 'client'):
            raise ValueError(f'unknown archive {arch!r}')
        self.arch = arch
        self.field_names = field_names or {}
        self.path = cfg.dat_path(f'{arch}_db.dat')
        self._raw = raw = self.path.read_bytes()
        if raw[:12] != ARCH_HEADER or raw[12:21] != cfg.FMF_MAGIC or len(raw) < 37:
            raise WireError(f'{arch}: invalid FM27 envelope')
        toc, base = (21+n for n in struct.unpack_from('<QQ', raw, 21))
        if not 37 <= base <= toc or raw[toc:toc+9] != cfg.FMF_MAGIC:
            raise WireError(f'{arch}: invalid FMF offsets')
        self._base = base
        directory = b''.join(_frames(raw[toc+9:]))
        p = 0

        def take(n):
            nonlocal p
            start = p
            p += n
            if p > len(directory):
                raise WireError('truncated FMF directory')
            return directory[start:p]

        def uint():
            return int.from_bytes(take(4), 'little')

        def text():
            return take(uint()).decode('utf-8')

        if text() != f'{arch}_db':
            raise WireError('incorrect FMF root')
        self.entries = entries = {}
        for _ in range(uint()):
            name = text()+text()
            off, packed, size, _, _ = struct.unpack('<5Q', take(40))
            if off+packed > toc-base:
                raise WireError(f'{name}: member outside FMF data')
            if m := re.fullmatch(r'table_(\d+)\.dat', name):
                tid = int(m[1])
                if tid in entries:
                    raise WireError(f'duplicate table {tid}')
                entries[tid] = off, packed, size
        if uint() or p != len(directory):
            raise WireError('unexpected FMF directory tail')

    def payload(self, tid):
        off, packed, size = self.entries[tid]
        p = self._base+off
        hits = [b for b in _frames(self._raw[p:p+packed]) if len(b) == size]
        if len(hits) != 1:
            raise WireError(f'{self.arch}/{tid}: expected a unique size-matched frame')
        return hits[0]

    def iter_rows(self, tid, decode_fields=True):
        return iter_rows(self, tid, decode_fields)

    def verify_table(self, tid):
        return verify_table(self, tid)


@lru_cache(maxsize=2)
def _open(arch):
    return FM27Archive(arch)


def _archive(arch):
    return arch if isinstance(arch, FM27Archive) else _open(arch)


def _signature(row):
    return tuple((x['caller'], 's' if x['dst_kind']=='str_len' else x['n'])
                 for x in row['reads'] if x['dst_kind']!='str_body')


# These readers have an invariant straight-line path on this version. Their
# variable-width reads are the length-prefixed strings in the W1 call trace.
STRING_ONLY = {('server',i) for i in (8,12,18,27,45,48)} | {('client',i) for i in (8,18,27)}


def _build_profiles(evidence, factory):
    if evidence['version'] != cfg.DB_VERSION or evidence['binary'] != cfg.EDITOR_EXE.name:
        raise WireError('incorrect W1 trace version')
    if (factory['sha256'] != evidence['sha256'] or factory['factory_va'] != evidence['factory_va']
            or factory['archive_reader_slot'] != 17):
        raise WireError('W1 RTTI and wire trace inputs disagree')
    by_tid = {t['table_id']:t for t in factory['tables']}
    result = {}
    for t in evidence['tables']:
        key = t['archive'], t['table_id']
        rows = t['wire_traces']
        flags = tuple(sorted({r['flag'] for r in rows}))
        slot = t['reader_slot']
        variants = by_tid[key[1]].get('variants', [])
        readers = {flag: (v['vtable_va'],v['slots'][str(slot)])
                   for v in variants for flag in v['flags'] if v['slots'].get(str(slot))}
        for row in rows:
            if readers.get(row['flag']) != (row['vtable_va'],row['reader_va']):
                raise WireError(f'{key}: W1 RTTI and reader trace disagree on row {row["row"]}')
        vas = tuple(sorted({f'0x{readers[f][1]:x}' for f in PROGRAMS.get(key,flags)}))
        if not rows:
            mode, spec = 'empty', None
        elif key in PROGRAMS:
            mode, spec = 'variable', None
        elif len(t['unique_row_lens']) == 1 or key in STRING_ONLY:
            sig = {_signature(r) for r in rows}
            if len(sig) != 1 or len(flags) != 1:
                raise WireError(f'{key}: inconsistent trace layout')
            ops = [n for _, n in sig.pop()]
            if t['reader_slot']==19:
                if key != ('server',29) or ops[0] != 1 or ops[-3:] != [4,4,4]:
                    raise WireError(f'{key}: unknown slot-19 identity layout')
                ops = ops[1:-3]
            else:
                if ops[-1] != 12 or any(r['identity'] is None for r in rows):
                    raise WireError(f'{key}: unknown identity layout')
                ops.pop()
            if key in STRING_ONLY:
                mode, spec = 'variable', tuple(ops)
            elif 's' not in ops:
                mode, spec = 'fixed', tuple(ops)
            else:
                mode, spec = 'held', None
        else:
            mode, spec = 'held', None
        if key in result:
            raise WireError(f'{key}: duplicate profile')
        result[key] = mode, spec, flags, vas, slot if rows else None
    if (sum(a=='server' for a,_ in result),sum(a=='client' for a,_ in result),len(result)) != (59,20,79):
        raise WireError('W1 profiles must cover exactly 59 server and 20 client numbered members')
    return result


@lru_cache(maxsize=1)
def _profiles():
    from w2_01_layouts import PROFILES
    return PROFILES


def _format(width):
    return {1:'B',2:'H',4:'I',8:'Q'}.get(width,f'{width}s')


@lru_cache(maxsize=None)
def _fixed(widths):
    return struct.Struct('<B'+''.join(map(_format,widths))+'III')


@lru_cache(maxsize=None)
def _compile(ops):
    """Specialize the trusted grammar constants into a cursor walker."""
    source = ['def walk(b, p, end, H=UINT[2], I=UINT[4]):']
    serial = 0

    def emit(block, prefix):
        nonlocal serial
        pending = 0
        def add(line):
            source.append(prefix+line)
        for op in (*block, None):
            if isinstance(op, int):
                pending += op
                continue
            if pending:
                add(f'p += {pending}')
                pending = 0
            if op is None:
                continue
            if isinstance(op,tuple) and op[0]=='held':
                add(f'raise WireError({("unimplemented reader branch " + op[1])!r})')
                continue
            serial += 1
            name = f'n{serial}'
            width = 4 if op == 's' else abs(op[1])
            signed = op != 's' and op[1] < 0
            read = {1:'b[p]',2:'H(b,p)[0]',4:'I(b,p)[0]'}[width]
            add(f'if p+{width} > end: raise WireError(f"short control at {{p}}")')
            add(f'{name} = {read}')
            add(f'p += {width}')
            if signed and op[0]=='tag':
                add(f'if {name} >= {1 << (8*width-1)}: {name} -= {1 << (8*width)}')
            elif signed:
                add(f'if {name} >= {1 << (8*width-1)}: raise WireError(f"negative count at {{p-{width}}}")')
            if op == 's':
                add(f'p += {name}')
            elif op[0]=='v':
                body = op[2]
                if all(isinstance(x,int) for x in body):
                    add(f'p += {name} * {sum(body)}')
                else:
                    add(f'for _ in range({name}):')
                    emit(body,prefix+'    ')
            elif op[0] in ('if','tag'):
                for test, body in op[2]:
                    add(f'if {name} {test}:')
                    if body:
                        emit(body,prefix+'    ')
                    else:
                        source.append(prefix+'    pass')
            elif op[0]=='switch':
                for j,(value,body) in enumerate(op[2]):
                    add(f'{"if" if j==0 else "elif"} {name} == {value}:')
                    if body:
                        emit(body,prefix+'    ')
                    else:
                        source.append(prefix+'    pass')
                intro = 'else: ' if op[2] else ''
                add(f'{intro}raise WireError(f"unimplemented selector {{{name}}} at {{p-{width}}}")')
            else:
                raise AssertionError(op)
    emit(ops,'    ')
    source += ['    if p+12 > end: raise WireError(f"row body exceeds footer: {p+12} > {end}")',
               '    return p+12']
    env = dict(UINT=UINT,WireError=WireError)
    exec('\n'.join(source),env)
    return env['walk']


def _decode(ops, data, start):
    p = start
    fields = []

    def number(n):
        nonlocal p
        a = p
        p += n
        return UINT[n](data,a)[0] if n in UINT else data[a:p].hex()

    def run(block, path):
        nonlocal p
        for j, op in enumerate(block):
            key = path+(j,)
            at = p
            if isinstance(op,int):
                val = number(op)
            elif op=='s':
                n = number(4)
                val = data[p:p+n].decode('utf-8',errors='surrogateescape')
                p += n
            else:
                if op[0]=='held':
                    raise WireError(f'unimplemented reader branch {op[1]}')
                width = abs(op[1])
                n = number(width)
                if op[0]=='tag' and op[1]<0 and n >= 1 << (8*width-1):
                    n -= 1 << (8*width)
                fields.append((key,at,n))
                if op[0]=='v':
                    for i in range(n):
                        run(op[2],key+(i,))
                elif op[0]=='switch':
                    run(dict(op[2])[n],key)
                else:
                    for i,(test,body) in enumerate(op[2]):
                        cmp, literal = test.split()
                        v = int(literal)
                        if {'==':n==v,'!=':n!=v,'>=':n>=v,'<':n<v}[cmp]:
                            run(body,key+(i,))
                continue
            fields.append((key,at,val))
    run(ops,())
    return p, fields


def _header(b):
    if len(b) < HEADER+FOOTER or b[:8] != MAGIC or b[12] != 0:
        raise WireError('invalid numbered-member header')
    return UINT[4](b,8)[0], len(b)-FOOTER


def _fields(entries):
    result = {}
    for name,value in entries:
        if name in result:
            raise WireError(f'field name collision: {name!r}')
        result[name] = value
    return result


def _rowdict(p, q, flag, ident):
    ordinal, dbid, uid = ident
    return dict(offset=p,end_offset=q,flag=flag,ordinal=ordinal,dbid=dbid,uid=uid)


def _walk(arch, tid, b, state, decode_fields, emit_rows):
    count, end = _header(b)
    mode, spec, flags, vas, slot = _profiles()[(arch.arch,tid)]
    state.update(rows_declared=count, footer_off=end, mode=mode, reader_vas=vas, reader_slot=slot)
    p = HEADER
    state.update(rows_decoded=0, end_pos=p)
    if slot==19:
        state['identity_note'] = 'slot-19 reads three separate u32s at 0x140f74f99, 0x140f74fb8, 0x140f74fef; validated as the physical ordinal/dbid/uid triple'
    if mode=='held':
        raise WireError('no fully implemented row grammar')
    if mode=='empty' and count:
        raise WireError('nonzero row count for empty-table profile')
    if mode=='fixed':
        layout = _fixed(spec)
        stride = layout.size
        if p+count*stride != end:
            raise WireError(f'fixed stride {stride} cannot account for payload')
        columns = []
        off = 1
        for w in spec:
            columns.append(arch.field_names.get((arch.arch,tid,off),f'col_{off}'))
            off += w
        flag = next(iter(flags))
        for i, row in enumerate(layout.iter_unpack(memoryview(b)[HEADER:end])):
            if row[0] != flag or row[-3]!=i or row[-2]!=row[-1]:
                state.update(rows_decoded=i,end_pos=p)
                raise WireError(f'row {i} at {p}: invalid flag or identity {row[0]}, {row[-3:]}')
            q = p+stride
            if emit_rows:
                result = _rowdict(p,q,flag,row[-3:])
                if decode_fields:
                    result['fields'] = _fields(zip(columns,(v.hex() if isinstance(v,bytes) else v for v in row[1:-3])))
                yield result
            p = q
    elif mode=='variable':
        spec = PROGRAMS.get((arch.arch,tid)) or {flags[0]:spec}
        compiled = {flag:_compile(ops) for flag,ops in spec.items()}
        row0_offsets = {}
        for i in range(count):
            try:
                if p>=end:
                    raise WireError('row starts at or after footer')
                flag = b[p]
                if flag not in compiled:
                    raise WireError(f'unimplemented row flag {flag}')
                q = compiled[flag](b,p+1,end)
                identity = IDENT(b,q-12)
                if identity[0]!=i or identity[1]!=identity[2]:
                    raise WireError(f'invalid identity {identity}, computed end {q}')
                if emit_rows:
                    result = _rowdict(p,q,flag,identity)
                    if decode_fields:
                        actual, fields = _decode(spec[flag], b, p+1)
                        if actual != q-12:
                            raise WireError('decoded fields disagree with compiled grammar')
                        if i==0:
                            row0_offsets = {(flag,key):at-p for key,at,_ in fields}
                        result['fields'] = _fields((
                            arch.field_names.get((arch.arch,tid,row0_offsets[(flag,key)]),f'col_{at-p}')
                            if (flag,key) in row0_offsets else f'col_{at-p}',value)
                            for key,at,value in fields)
                    yield result
            except WireError as exc:
                state.update(rows_decoded=i,end_pos=p)
                raise WireError(f'row {i} at {p}: {exc}') from exc
            p = q
    state.update(rows_decoded=count,end_pos=p)
    if p != end:
        raise WireError(f'footer diff {p-end:+d}')
    if b[p:p+5] != MARKER:
        raise WireError('invalid footer marker')
    state.update(footer_closed=True,diff=0,footer_hex=b[p:].hex(),footer_u32=UINT[4](b,p+5)[0])


def iter_rows(arch, tid, decode_fields=True):
    """Stream rows. Exhaust the iterator to validate the footer."""
    a = _archive(arch)
    yield from _walk(a,tid,a.payload(tid),{},decode_fields,True)


def verify_table(arch, tid):
    """Walk every row without allocating field dicts; return closure evidence."""
    a = _archive(arch)
    state = dict(archive=a.arch,table_id=tid,footer_closed=False,diff=None)
    begin = time.perf_counter()
    try:
        payload = a.payload(tid)
        state['payload_sha256'] = hashlib.sha256(payload).hexdigest()
        for _ in _walk(a,tid,payload,state,False,False):
            raise AssertionError('verification unexpectedly emitted a row')
    except (WireError,zstandard.ZstdError) as exc:
        state['error'] = str(exc)
        if state.get('mode') != 'held' and 'end_pos' in state:
            state['diff'] = state['end_pos']-state['footer_off']
    state['seconds'] = round(time.perf_counter()-begin,6)
    return state


def verify_all():
    """Verify all 79 numbered members and return the per-table evidence."""
    begin = time.perf_counter()
    profiles = _profiles()
    records = []
    for name in ('server','client'):
        a = _open(name)
        if a.entries.keys() != {t for arch,t in profiles if arch==name}:
            raise WireError(f'{name}: FMF table IDs differ from W1 profiles')
        records.extend(verify_table(a,tid) for tid in sorted(a.entries))
    closed = sum(r['footer_closed'] and r['diff']==0 for r in records)
    return dict(version=cfg.DB_VERSION,closed=closed,total=len(records),complete=closed==79,
                L4=0,seconds=round(time.perf_counter()-begin,3),tables=records)


def _selftest(report):
    evidence = json.loads(TRACE.read_bytes())
    factory = json.loads(FACTORY.read_bytes())
    if _build_profiles(evidence,factory) != _profiles():
        raise WireError('compact layouts differ from W1 evidence')
    results = {(r['archive'],r['table_id']):r for r in report['tables']}
    checked = 0
    for t in evidence['tables']:
        k = t['archive'], t['table_id']
        archive = _open(k[0])
        state = results[k]
        if ((state['payload_sha256'],state['rows_declared'],state['footer_off'],state['footer_hex']) !=
                (t['payload_sha256'],t['rows_header'],t['footer_off'],t['footer_hex'])):
            raise WireError(f'{k}: payload does not match W1 build')
        if not t['wire_traces']:
            continue
        payload = archive.payload(k[1])
        rows = _walk(archive,k[1],payload,{},True,True)
        for trace in t['wire_traces']:
            row = next(rows,None)
            if row is None or (row['offset'],row['end_offset'],row['flag'],row['ordinal']) != (
                    trace['row_start'],trace['row_start']+1+trace['row_len'],trace['flag'],trace['row']):
                raise WireError(f'{k}: row boundary mismatch with W1 trace at row {trace["row"]}')
            if trace['identity'] is not None and any(row[n]!=v for n,v in trace['identity'].items()):
                raise WireError(f'{k}: identity mismatch with W1')
            checked += 1
        rows.close()

    def must_fail(a, tid, b, message):
        try:
            list(_walk(a,tid,b,{},False,False))
        except WireError as exc:
            if message in str(exc):
                return
            raise
        raise WireError(f'{a.arch}/{tid}: corrupt fixture unexpectedly accepted ({message})')

    a = _open('server')
    b = bytearray(a.payload(5))
    b[HEADER] ^= 0x80
    must_fail(a,5,b,'invalid flag or identity')
    b[HEADER] ^= 0x80
    b[HEADER+_fixed(_profiles()['server',5][1]).size-12] ^= 1
    must_fail(a,5,b,'invalid flag or identity')
    b = bytearray(a.payload(52))
    b[-9] ^= 1
    must_fail(a,52,b,'invalid footer marker')
    b[-9] ^= 1
    must_fail(a,52,b+b'\\x00','footer diff')
    b = bytearray(a.payload(8))
    b[HEADER+1:HEADER+5] = b'\\xff'*4
    must_fail(a,8,b,'exceeds footer')
    print(f'selftest: W1 payload hashes + {checked} row traces; corrupt fixtures rejected')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list',action='store_true')
    mode.add_argument('--dump',nargs=2,metavar=('ARCH','TID'))
    mode.add_argument('--verify-all',action='store_true')
    mode.add_argument('--selftest',action='store_true')
    parser.add_argument('--limit',type=int)
    args = parser.parse_args(argv)
    if args.limit is not None and (not args.dump or args.limit<0):
        parser.error('--limit requires --dump and a nonnegative integer')
    try:
        if args.list:
            for name in ('server','client'):
                for tid in sorted(_open(name).entries):
                    print(name,tid,_profiles()[(name,tid)][0])
            return 0
        if args.dump:
            arch,s = args.dump
            if arch not in ('server','client') or not s.isascii() or not s.isdigit():
                parser.error('expected --dump {server,client} TID')
            tid = int(s)
            if tid not in _open(arch).entries:
                parser.error(f'no such table {arch}/{tid}')
            rows = iter_rows(arch,tid)
            if args.limit is not None:
                rows = islice(rows,args.limit)
            for row in rows:
                print(json.dumps(row))
            return 0
        report = verify_all()
        if args.verify_all:
            OUT.mkdir(parents=True,exist_ok=True)
            (OUT/'reader_79of79_closure.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        for r in report['tables']:
            print(f"{r['archive']}/{r['table_id']}: {r.get('error','closed')} diff={r['diff']}")
        print(f"{report['closed']}/{report['total']} closed in {report['seconds']:.3f}s")
        if args.selftest and report['complete']:
            _selftest(report)
        return int(not report['complete'])
    except (WireError,zstandard.ZstdError) as exc:
        print(exc,file=sys.stderr)
        return 1
    except (OSError,ValueError,KeyError,struct.error) as exc:
        print(exc,file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
