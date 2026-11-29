"""FM27 v4000 numbered-payload codec and editor.exe slot[17] validation.

Use decode_table() / encode_table(). Variable fields are keyed by the W2
operation path (including vector indices and branch indices), not by moving
byte offsets. Fixed fields are tuples in W2 struct order. Decode streams rows;
consume them all to validate the footer. The container itself is not rewritten.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
from hashlib import sha256
import json
import operator
import struct
import sys
import time

import fm27_config as cfg
import w2_01_fm27_reader as w2

OUT = cfg.SCRATCH_DIR / 'w3_01_roundtrip' / 'out'
RESULT = OUT / 'table_roundtrip_79of79.json'
HEADER = struct.Struct('<8sIB')
FOOTER = struct.Struct('<5sI')
IDENT = struct.Struct('<III')
CMP = {'==': operator.eq, '!=': operator.ne, '>=': operator.ge, '<': operator.lt}
TARGETS = [('server', t) for t in (3, 9, 10, 24, 25, 71, 2, 21)] + [('client', 3)]


def require(ok, message):
    if not ok:
        raise w2.WireError(message)


def publish(path, record):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def archives():
    profiles = w2._profiles()
    for name, count in [('server', 59), ('client', 20)]:
        arch = w2.FM27Archive(name)
        require(len(arch.entries) == count and arch.entries.keys() ==
                {t for a, t in profiles if a == name}, f'{name}: table census mismatch')
        yield arch


@lru_cache(maxsize=None)
def programs(arch, tid):
    mode, spec, flags, _, _ = w2._profiles()[arch, tid]
    return (w2.PROGRAMS.get((arch, tid)) or {flags[0]: spec}) if mode == 'variable' else {}


def decode_table(arch, tid, payload=None):
    a = w2._archive(arch)
    b = a.payload(tid) if payload is None else payload
    count, end = w2._header(b)
    header, footer = HEADER.unpack_from(b), FOOTER.unpack_from(b, end)
    require(footer[0] == w2.MARKER, 'invalid footer marker')
    mode, spec, flags, _, _ = w2._profiles()[a.arch, tid]

    def rows():
        if mode == 'fixed':
            layout = w2._fixed(spec)
            require(count * layout.size + HEADER.size == end, 'wrong fixed table size')
            for i, row in enumerate(layout.iter_unpack(memoryview(b)[HEADER.size:end])):
                require(row[0] in flags and row[-3] == i and row[-2] == row[-1],
                        f'{a.arch}/{tid}: invalid fixed row {i}')
                p = HEADER.size + i * layout.size
                yield dict(w2._rowdict(p, p+layout.size, row[0], row[-3:]), fields=row[1:-3])
            return
        ps = programs(a.arch, tid)
        for row in w2._walk(a, tid, b, {}, False, True):
            p, q = row['offset'], row['end_offset']
            tail, entries = w2._decode(ps[row['flag']], b, p+1)
            require(tail == q-12, 'field decoder disagrees with W2 cursor')
            yield dict(row, fields={k: v for k, _, v in entries})

    return header, rows(), footer


@lru_cache(maxsize=None)
def predicate(test):
    op, literal = test.split()
    return CMP[op], int(literal)


def encode_fields(ops, fields, out):
    used = 0

    def emit(block, path):
        nonlocal used
        for j, op in enumerate(block):
            key = path+(j,)
            if isinstance(op, tuple) and op[0] == 'held':
                raise w2.WireError(f'unimplemented reader branch {op[1]}')
            if key not in fields:
                raise w2.WireError(f'missing field {key}')
            value = fields[key]
            used += 1
            if isinstance(op, int):
                if op in w2.UINT:
                    out.extend(value.to_bytes(op, 'little'))
                else:
                    raw = bytes.fromhex(value)
                    require(len(raw) == op, f'wrong opaque field width at {key}')
                    out.extend(raw)
            elif op == 's':
                raw = value.encode('utf-8', 'surrogateescape')
                out.extend(len(raw).to_bytes(4, 'little'))
                out.extend(raw)
            else:
                kind, width, body = op
                out.extend(value.to_bytes(abs(width), 'little', signed=width < 0))
                if kind == 'v':
                    require(0 <= value <= len(fields), f'invalid vector count at {key}')
                    for i in range(value):
                        emit(body, key+(i,))
                elif kind == 'switch':
                    cases = dict(body)
                    require(value in cases, f'unknown selector at {key}: {value}')
                    emit(cases[value], key)
                elif kind in ('if', 'tag'):
                    for i, (test, sub) in enumerate(body):
                        compare, literal = predicate(test)
                        if compare(value, literal):
                            emit(sub, key+(i,))
                else:
                    raise w2.WireError(f'unknown control {kind}')

    emit(ops, ())
    require(used == len(fields), 'unused fields (vector count or branch changed?)')


def encode_table(arch, tid, header, rows, footer):
    """Rebuild a payload from decode_table values; offset metadata is ignored."""
    name = arch.arch if isinstance(arch, w2.FM27Archive) else arch
    mode, spec, flags, _, _ = w2._profiles()[name, tid]
    require(header[0] == w2.MAGIC and header[2] == 0 and footer[0] == w2.MARKER,
            'invalid payload envelope')
    require(mode in ('fixed', 'variable', 'empty'), f'unsupported profile: {mode}')
    out = bytearray(HEADER.pack(*header))
    fixed = w2._fixed(spec) if mode == 'fixed' else None
    ps = programs(name, tid)
    allowed = ps if ps else flags
    n = 0
    for row in rows:
        flag, dbid, uid = row['flag'], row['dbid'], row['uid']
        require(n < header[1] and row['ordinal'] == n and dbid == uid and flag in allowed,
                f'{name}/{tid}: invalid row {n}')
        if fixed:
            values = row['fields']
            require(len(values) == len(spec) and all(
                len(v) == width for width, v in zip(spec, values) if width not in w2.UINT),
                'wrong fixed field count or opaque width')
            out.extend(fixed.pack(flag, *values, n, dbid, uid))
        else:
            require(flag in ps, f'{name}/{tid}: no program for flag {flag}')
            out.append(flag)
            encode_fields(ps[flag], row['fields'], out)
            out.extend(IDENT.pack(n, dbid, uid))
        n += 1
    require(n == header[1], f'{name}/{tid}: row count mismatch')
    out.extend(FOOTER.pack(*footer))
    return bytes(out)


def stage1():
    records = []
    for a in archives():
        for tid in sorted(a.entries):
            raw = a.payload(tid)
            h, rows, f = decode_table(a, tid, raw)
            rebuilt = encode_table(a, tid, h, rows, f)
            original, encoded = sha256(raw).hexdigest(), sha256(rebuilt).hexdigest()
            require(original == encoded and rebuilt == raw, f'{a.arch}/{tid}: payload mismatch')
            records.append(dict(archive=a.arch, table_id=tid, rows=h[1], bytes=len(raw),
                                original_sha256=original, encoded_sha256=encoded, diff=0))
    return records


def leaf_ops(ops, path):
    """Resolve a concrete W2 field path to its grammar operation."""
    op = ops[path[0]]
    if len(path) == 1:
        return op
    if op[0] in ('if', 'tag'):
        return leaf_ops(op[2][path[1]][1], path[2:])
    if op[0] == 'v':
        return leaf_ops(op[2], path[2:])
    raise w2.WireError(f'unexpected field path {path}')


def fields_at(a, tid, raw, row):
    p = row['offset']
    ps = programs(a.arch, tid)
    if ps:
        ops = ps[row['flag']]
        _, entries = w2._decode(ops, raw, p+1)
        return [(k, at-p, v, leaf_ops(ops, k)) for k, at, v in entries]
    entries = []
    off = 1
    for i, w in enumerate(w2._profiles()[a.arch, tid][1]):
        entries.append((i, off, row['fields'][i], w))
        off += w
    return entries


def stage2():
    from w1_01_unicorn_master import EditorEmulator, Image, CTX, Fault

    class Oracle(EditorEmulator):
        def read(self, stream, dst, n, caller, kind=None):
            data = super().read(stream, dst, n, caller, kind)
            self.reads[-1]['dst'] = dst
            return data

        def run(self, a, tid, raw, row):
            pair = a._raw[8:12]
            self.mu.mem_write(CTX+0x720, pair)
            self.mu.mem_write(0x1420CDBDA, pair[2:]+pair[:2])
            self.stream_flags = 0
            self.mu.mem_write(0x1420CDC0A, b'\0')
            p, q = row['offset'], row['end_offset']
            self.payload, self.pos, self.end = raw, p+1, q
            try:
                self.row(tid, row['flag'], int(a.arch == 'server'), row['ordinal'], 17)
            except Fault as exc:
                raise w2.WireError(str(exc)) from exc
            require(self.pos == q, f'{a.arch}/{tid}: slot[17] did not reach row end')
            require(f'0x{self.last_slot:x}' in w2._profiles()[a.arch, tid][3], 'unexpected reader VA')
            require(bytes(self.mu.mem_read(self.obj+8, 12)) == raw[q-12:q], 'object identity mismatch')
            cursor = p+1
            for r in self.reads:
                require(r['wire_pos'] == cursor, 'noncontiguous oracle trace')
                cursor += r['n']
            require(cursor == q, 'trace does not cover row')
            return {r['wire_pos']-p: r for r in self.reads if r['dst_kind'] != 'str_body'}

        def stored(self, read, op):
            dst = read['dst']
            if op != 's':
                return int.from_bytes(self.mu.mem_read(dst, op), 'little')
            require(read['dst_kind'] == 'str_len', 'not a string read')
            ptr = self.qread(dst)
            size = int.from_bytes(self.mu.mem_read(ptr, 4), 'little')
            require(0 < size <= 0x100000, 'unexpected stored string size')
            return bytes(self.mu.mem_read(ptr+4, size)).decode('utf-8', 'surrogateescape')

    image = Image()
    expected = json.loads(w2.FACTORY.read_bytes())['sha256']
    binary_hash = sha256(cfg.EDITOR_EXE.read_bytes()).hexdigest()
    require(binary_hash == expected, 'editor.exe differs from W1 evidence')
    emu = Oracle(image)
    opened = {a.arch: a for a in archives()}
    records = []
    for name, tid in TARGETS:
        a = opened[name]
        raw = a.payload(tid)
        h, rows, f = decode_table(a, tid, raw)
        # Stock COMP never selects its optional names branch; PAST has no string op.
        needs_text = tid not in (2, 21, 25, 71)
        for row in rows:
            if tid == 71 and row['ordinal'] != 299:
                continue  # established nonempty nested transfer/loan path
            entries = fields_at(a, tid, raw, row)
            if needs_text and not any(op == 's' and len(v.encode('utf-8', 'surrogateescape')) > 1
                                      for _, _, v, op in entries):
                continue
            reads = emu.run(a, tid, raw, row)
            integer = text = None
            for key, off, value, op in entries:
                rd = reads.get(off)
                if rd is None:
                    continue
                if (integer is None and op in (1, 2, 4, 8) and rd['n'] == op and rd['dst_kind'] == 'this'
                        and emu.stored(rd, op) == value):
                    integer = key, value, op
                if (text is None and op == 's' and rd['dst_kind'] == 'str_len' and
                        len(value.encode('utf-8', 'surrogateescape')) > 1 and emu.stored(rd, op) == value):
                    text = key, value, op
            if integer and (text or not needs_text):
                break
        else:
            raise w2.WireError(f'{name}/{tid}: no suitable real row for mutation')
        # Use the full table, keeping its real ordinal and all following rows.
        variants = [('integer', None)] if not needs_text else [('shorter', 'X'), ('longer', text[1]+' [W3-01 extension]')]
        if tid == 25:
            variants.append(('activate_optional_names', None))
        for label, replacement in variants:
            k, old, _ = integer
            changes = {k: old ^ 1}
            extra = {}
            if replacement is not None:
                changes[text[0]] = replacement
            if label == 'activate_optional_names':
                changes[(9,)] = 4
                extra = {(9, 1, 0): 'W3 Cup', (9, 1, 1): 'W3'}
                changes.update(extra)
            idx = row['ordinal']

            def changed_rows():
                for r in decode_table(a, tid, raw)[1]:
                    if r['ordinal'] == idx:
                        vals = r['fields'].copy() if isinstance(r['fields'], dict) else list(r['fields'])
                        for key, value in changes.items():
                            vals[key] = value
                        r = dict(r, fields=vals)
                    yield r

            encoded = encode_table(a, tid, h, changed_rows(), f)
            delta = 0 if replacement is None else len(replacement.encode('utf-8', 'surrogateescape')) - len(text[1].encode('utf-8', 'surrogateescape'))
            delta += sum(4+len(value.encode('utf-8')) for value in extra.values())
            require(len(encoded)-len(raw) == delta and (delta < 0 if label == 'shorter' else
                    delta > 0 if label in ('longer', 'activate_optional_names') else delta == 0), 'wrong length change')
            p, q = row['offset'], row['end_offset']
            require(encoded[:p] == raw[:p] and encoded[q+delta:] == raw[q:], 'bytes outside edited row changed')
            patched = dict(row, end_offset=q+delta)
            patched['fields'] = row['fields'].copy() if isinstance(row['fields'], dict) else list(row['fields'])
            for key, value in changes.items():
                patched['fields'][key] = value
            evidence = emu.run(a, tid, encoded, patched)
            verified = []
            for key, off, actual, op in fields_at(a, tid, encoded, patched):
                if key not in changes:
                    continue
                rd = evidence.get(off)
                if key == (9,) and label == 'activate_optional_names':
                    op = abs(op[1])
                require(rd is not None and (rd['dst_kind'] == 'str_len' if op == 's' else
                        rd['dst_kind'] == 'this' and rd['n'] == op), 'edit not read at expected field')
                stored = emu.stored(rd, op)
                require(stored == actual == changes[key], 'edited object value mismatch')
                verified.append(dict(path=key, row_offset=off, caller_va=rd['caller'], object_offset=rd['obj_off'],
                                     before=None if key in extra else row['fields'][key],
                                     expected=changes[key], stored=stored))
            require(len(verified) == len(changes), 'not every edit verified')
            records.append(dict(archive=name, table_id=tid, variant=label, ordinal=idx, flag=row['flag'],
                                reader_va=hex(emu.last_slot), vtable_va=hex(emu.last_vtable), slot=17,
                                start=p, original_end=q, expected_end=q+delta, consumed_end=emu.pos,
                                byte_delta=delta, edited_payload_sha256=sha256(encoded).hexdigest(), edits=verified))
    return binary_hash, records


def unit_test():
    model = {(0,): 'a\udcff', (1,): 2, (1, 0, 0): 123, (1, 1, 0): 456, (2,): '010203'}
    ops = ('s', ('v', -1, (4,)), 3)
    b = bytearray()
    encode_fields(ops, model, b)
    end, values = w2._decode(ops, b, 0)
    require(end == len(b) and {k: v for k, _, v in values} == model, 'codec fixture failed')
    for patch in ({(1,): 1}, {(1,): 3}, {(2,): '01'}):
        try:
            encode_fields(ops, model | patch, bytearray())
        except w2.WireError:
            continue
        raise w2.WireError('bad field fixture accepted')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--build', action='store_true')
    g.add_argument('--selftest', action='store_true', help='repeat both stages and test invalid inputs')
    args = p.parse_args(argv)
    try:
        begin = time.perf_counter()
        if args.selftest:
            unit_test()
        tables = stage1()
        print(f'Stage 1: {len(tables)}/79 byte identical', flush=True)
        digest, edits = stage2()
        result = dict(version=cfg.DB_VERSION, total=len(tables), rows=sum(t['rows'] for t in tables),
                      diff=0, L4=0, binary=cfg.EDITOR_EXE.name, binary_sha256=digest,
                      oracle_scope='slot[17] native code; W1 stream, string helper and runtime stubs',
                      tables=tables, edited_cases=edits)
        if args.build:
            publish(RESULT, result)
        elif RESULT.exists():
            # JSON normalization handles lists vs tuple grammar paths.
            require(json.loads(RESULT.read_bytes()) == json.loads(json.dumps(result)), 'build report differs from replay')
        print(f'Stage 2: {len(edits)} cases on {len(TARGETS)} tables; {time.perf_counter()-begin:.2f}s')
        return 0
    except (w2.WireError, struct.error, OverflowError) as exc:
        print(f'validation: {exc}', file=sys.stderr)
        return 1
    except (OSError, ImportError, ValueError, KeyError) as exc:
        print(f'fatal: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
