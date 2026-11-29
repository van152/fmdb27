"""Byte-symmetric transcription of the FM27 editor.exe DATABASE_SUMMARY loader."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
import struct
import sys

import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / 'w3_03_summary_named' / 'out'
SHA256 = 'b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841'
NULL = 0xffffffff

# Function starts in the exact editor.exe build; inline fields are listed in
# wire order by Codec. Names of unproven business fields use C destination offsets.
EVIDENCE = {
    'file':'0x140C82870', 'continent':'0x140C82870', 'nation':'0x140C8AD50',
    'city':'0x140C8AD50 (DS_CITY)', 'club':'0x140C8AD50 (DS_CLUB)',
    'club_data':'0x140C8AD50 (DS_CLUB_DATA); 0x140C866F0',
    'stage':'0x140C8E6D0; 0x140C8F640; 0x1401A3C90; 0x140147940',
    'nation_gender':'0x140C852F0', 'nation_entry':'0x140C852F0',
    'nation_entry_small':'0x140C852F0', 'comp_data_record':'0x140C86390 via 0x140C8FA20',
    'db_record':'0x140C8DEE0 (DS_RECORD)', 'stadium':'0x140C82870 (DS_STADIUM)',
    'derby':'0x140C82870 (DS_DERBY)', 'stage_name':'0x140C82870 (DS_STAGE_NAME)',
    'string':'0x140001A00', 'metrics':'0x140C82870; 0x140BD5770',
}


class SummaryError(ValueError):
    pass


class Codec:
    def __init__(self, data=None):
        self.data = data
        self.out = bytearray()
        self.pos = 0
        self.stack = []
        self.types = Counter()
        self.sections = []
        self.schema = {}

    def fail(self, msg):
        raise SummaryError(f'at {self.pos:#x} ({"/".join(self.stack)}): {msg}')

    def take(self, n):
        if self.pos+n > len(self.data):
            self.fail(f'truncated {n}-byte field')
        r = self.data[self.pos:self.pos+n]
        self.pos += n
        return r

    def raw(self, fmt, value=None):
        try:
            if self.data is not None:
                return struct.unpack('<'+fmt, self.take(struct.calcsize('<'+fmt)))[0]
            b = struct.pack('<'+fmt,value)
        except struct.error as ex:
            self.fail(str(ex))
        self.out.extend(b)
        self.pos += len(b)
        return value

    def observe(self, key, shape):
        if self.data is not None:
            spec = self.schema.setdefault(self.stack[-1], {})
            if key not in spec:
                spec[key] = dict(shape=shape, occurrences=0,
                                 business_semantics='held' if key.startswith(('field_at_', 'values_at_', 'legacy_')) else 'see codec and report')
            spec[key]['occurrences'] += 1

    def field(self, d, key, fmt='I'):
        self.observe(key, fmt)
        if self.data is None:
            return self.raw(fmt,d[key])
        d[key] = self.raw(fmt)
        return d[key]

    def fields(self, d, **spec):
        for name, fmt in spec.items():
            self.field(d, name, fmt)

    def text(self, d, key):
        self.observe(key, 'u32 count + byte string (UTF-8 with reversible surrogateescape)')
        # engine byte string; reversible even if a member contains non-UTF8
        if self.data is not None:
            d[key] = self.take(self.raw('I')).decode('utf8','surrogateescape')
        else:
            b = d[key].encode('utf8','surrogateescape')
            self.raw('I',len(b))
            self.out.extend(b)
            self.pos += len(b)

    def vector(self, d, key, item, *, fmt='I', limit=None, minimum=1, shape=None):
        self.observe(key, f'{fmt} count + {shape}')
        self.stack.append(key)
        try:
            if self.data is None:
                seq = d[key]
                n = len(seq)
                if limit is not None and n > limit:
                    self.fail(f'count {n} exceeds {limit}')
                self.raw(fmt,n)
                for v in seq:
                    item(v)
            else:
                n = self.raw(fmt)
                if n > (len(self.data)-self.pos)//minimum or (limit is not None and n > limit):
                    self.fail(f'invalid count {n}')
                seq = d[key] = [item(None) for _ in range(n)]
            return seq
        finally:
            self.stack.pop()

    def scalars(self, d, key, typ, limit=None):
        return self.vector(d,key,lambda v:self.raw(typ,v),limit=limit,minimum=struct.calcsize('<'+typ),shape=typ)

    def record(self, fn, d=None):
        self.stack.append(fn.__name__)
        if self.data is not None:
            d = {}
        try:
            fn(d)
            self.types[fn.__name__] += 1
            return d
        finally:
            self.stack.pop()

    def records(self,d,key,fn,limit=None):
        return self.vector(d,key,lambda v:self.record(fn,v),limit=limit,shape=fn.__name__)

    def optional_record(self,d,key,fn):
        if self.field(d,key+'_present','B') == 1:
            self.observe(key, fn.__name__)
            v = self.record(fn,d.get(key))
            if self.data is not None:
                d[key] = v

    def version(self,d,key='version',fmt='B'):
        v = self.field(d,key,fmt)
        self.types[f'{self.stack[-1]}.{key}.{v}'] += 1
        return v

    def extended_uid(self,d,key,fmt='B'):
        if self.field(d,key) == NULL:
            v = self.version(d,fmt=fmt)
            self.field(d,'extended_uid')
            return v
        return 0

    # 0x140C8E6D0; vector serialization via 0x140C8F640,
    # 0x1401A3C90 (u32 count + u8 values) and 0x140147940.
    def stage(self,d):
        v = self.extended_uid(d,'uid')
        self.scalars(d,'ids_at_0','I')
        self.records(d,'children_at_24',self.stage)
        if v < 3:
            self.fields(d, legacy_flags_0='B',legacy_flags_1='B',legacy_flags_2='B',legacy_flags_3='B')
        else:
            self.field(d,'flags_at_189','B')
            if v >= 4:
                self.field(d,'flags_at_190','B')
            self.field(d,'flags_at_188','B')
        self.fields(d,colour_at_168_rgb555='H',colour_at_172_rgb555='H',colour_at_176_rgb555='H')
        if v:
            self.field(d,'date_at_184')
        if v >= 2:
            self.scalars(d,'ids_at_48','I')
            self.scalars(d,'values_at_72','H')
            self.scalars(d,'values_at_96','B')
        if v >= 5:
            self.scalars(d,'values_at_128','I')

    def continent(self,d):
        v = self.extended_uid(d,'uid','b')
        if v > 0:
            self.field(d,'field_at_72','H')
            self.records(d,'stage_list_at_8',self.stage)
            self.records(d,'stage_list_at_32',self.stage)
        if v >= 2:
            self.fields(d,colour_at_56_rgb555='H',colour_at_60_rgb555='H',colour_at_64_rgb555='H')

    # 0x140C86390; wrapped by 0x140C8FA20.
    def comp_data_record(self,d):
        v = self.version(d,fmt='b')
        if v >= 2:
            self.field(d,'field_at_0')
        self.text(d,'string_at_8')
        self.text(d,'string_at_16')
        self.fields(d,field_at_24='I',field_at_28='I',field_at_32='I',field_at_36='H',field_at_38='B',field_at_39='B')

    # 0x140C852F0.
    def nation_gender(self,d):
        v = self.version(d,fmt='b')
        self.records(d,'records_at_0',self.comp_data_record,9)
        self.records(d,'entries_at_364',self.nation_entry,4)
        self.records(d,'entries_at_432',self.nation_entry_small,3)
        self.records(d,'stage_list_at_456',self.stage)
        self.fields(d,field_at_480='H',field_at_482='H',field_at_484='H')
        if v <= 6:
            self.field(d,'legacy_u16','H')
        self.field(d,'field_at_486','B')

    def nation_entry(self,d):
        v = self.version(d,fmt='b')
        self.field(d,'field_at_0')
        if v >= 6:
            self.field(d,'field_at_4')
        self.fields(d,field_at_8='H',field_at_10='H')
        if v >= 6:
            self.field(d,'field_at_12','B')
        if v >= 7:
            self.field(d,'field_at_13','B')

    def nation_entry_small(self,d):
        self.fields(d,field_at_0='I',field_at_4='B',field_at_5='B')

    # 0x140C8AD50 LABEL_268; small-vector first two capacities in 0x140C866F0.
    def club_data(self,d):
        v = self.version(d,fmt='b')
        self.records(d,'entries_at_0',self.comp_data_record,9 if v < 8 else 6)
        self.scalars(d,'values_at_244','I',3)
        self.scalars(d,'values_at_321','B',3)
        self.scalars(d,'values_at_260','I',6 if v < 7 else 3)
        self.scalars(d,'values_at_276','I',5)
        self.scalars(d,'values_at_309','B',5)
        self.scalars(d,'values_at_298','H',5)
        self.scalars(d,'values_at_315','B',5)
        if v >= 6:
            self.field(d,'field_at_324','H')

    def club(self,d):
        v = self.extended_uid(d,'club_uid')
        self.fields(d,field_at_40='B',field_at_41='B',field_at_42='B',field_at_43='B')
        if v <= 3:
            self.field(d,'legacy_u8','B')
        self.fields(d,field_at_44='B',colour_at_20_rgb555='H',colour_at_24_rgb555='H',colour_at_28_rgb555='H')
        if v >= 9:
            self.fields(d,colour_at_32_rgb555='H',colour_at_36_rgb555='H')
        if v <= 4 and self.field(d,'legacy_payload_present','b') == 1:
            self.fail('held legacy club payload (0x1408C1960)')
        if v >= 6:
            self.optional_record(d,'club_data',self.club_data)
            if 'club_data' in d:
                self.field(d,'field_at_45','B')

    def city(self,d):
        v = self.extended_uid(d,'city_uid','b')
        self.field(d,'field_at_4')
        if v > 0:
            self.field(d,'field_at_16','B')

    def nation(self,d):
        v = self.version(d,fmt='b')
        self.fields(d,nation_ordinal='I',nation_uid='I')
        if v >= 4:
            self.field(d,'second_ntc_uid')
        self.field(d,'field_at_148')
        if v >= 4:
            self.field(d,'field_at_152')
        self.fields(d,continent_uid='I',field_at_v311='I',colour_at_168_rgb555='H',colour_at_172_rgb555='H')
        if v >= 5:
            self.field(d,'colour_at_176_rgb555','H')
        if v >= 8:
            self.fields(d,colour_at_180_rgb555='H',colour_at_184_rgb555='H')
        if v >= 6:
            self.field(d,'field_at_156')
            if v >= 7:
                self.fields(d,field_at_164='H',field_at_166='H')
            self.field(d,'field_at_160')
            self.scalars(d,'values_at_48','I')
        self.records(d,'clubs',self.club)
        if v < 6:
            self.records(d,'legacy_stage_list_0',self.stage)
            if v >= 3:
                self.records(d,'legacy_stage_list_1',self.stage)
        else:
            self.optional_record(d,'nation_gender_0',self.nation_gender)
            self.optional_record(d,'nation_gender_1',self.nation_gender)
        self.records(d,'cities',self.city)

    # 0x140C8DEE0: DS_RECORD.
    def db_record(self,d):
        self.field(d,'uid_at_8')

    # 0x140C82870 inline serializers.
    def stadium(self,d):
        self.fields(d,field_at_16='I',uid_at_8='I')

    def derby(self,d):
        self.fields(d,leading_byte='B',field_at_16='I',field_at_20='I',field_at_24='I',field_at_28='B',uid_at_8='I')

    def stage_name(self,d):
        self.text(d,'text_at_0')
        self.field(d,'uid_at_8')

    def metrics(self,d):
        if self.data is not None:
            d['metrics'] = []
            while True:
                key = self.raw('I')
                if key == NULL:
                    break
                d['metrics'].append(dict(index=key,float32_bits=self.raw('I')))
        else:
            for item in d['metrics']:
                if item['index'] == NULL:
                    self.fail('reserved metric index')
                self.raw('I',item['index'])
                self.raw('I',item['float32_bits'])
            self.raw('I',NULL)

    def section(self, key, fn, *args):
        start = self.pos
        fn(*args)
        self.sections.append(dict(section=key,offset=start,end=self.pos,size=self.pos-start))

    def file(self,d):
        # DAT envelope: 03 01 + little-endian 'tad.' + u16 disk version.
        if (self.raw('H',0x0103),self.raw('I',0x2e646174)) != (0x0103,0x2e646174):
            self.fail('incorrect tad. signature')
        v = self.field(d,'version','H')
        if v != 3:
            self.fail(f'unsupported summary version {v}')
        self.sections.append(dict(section='header',offset=0,end=self.pos,size=self.pos))
        for key,fn in [('continents',self.continent),('nations',self.nation),('records_at_56',self.db_record),
                       ('records_at_80',self.db_record),('stadiums',self.stadium),('records_at_128',self.db_record),
                       ('derbies',self.derby),('stage_names',self.stage_name)]:
            self.section(key,self.records,d,key,fn)
        self.observe('metrics','repeated (u32 index, IEEE-754 binary32), terminator u32 0xffffffff')
        self.section('metrics',self.metrics,d)


def decode_summary(data):
    c = Codec(data)
    result = c.record(c.file)
    if c.pos != len(data):
        c.fail(f'{len(data)-c.pos} trailing bytes')
    result['sections'] = c.sections
    result['record_counts'] = dict(sorted(c.types.items()))
    result['field_schema'] = c.schema
    result['evidence_va'] = EVIDENCE
    return result


def encode_summary(doc):
    c = Codec()
    c.record(c.file,doc)
    return bytes(c.out)


def statistics(doc):
    def fn(v):
        return struct.unpack('<f',struct.pack('<I',v))[0]
    metrics = []
    for item in doc['metrics']:
        f = fn(item['float32_bits'])
        metrics.append(dict(index=item['index'], value=f if math.isfinite(f) else repr(f)))
    def stages(entries):
        for r in entries:
            yield r
            yield from stages(r['children_at_24'])
    roots = [r for c in doc['continents'] for key in ('stage_list_at_8','stage_list_at_32') for r in c[key]]
    roots.extend(r for n in doc['nations'] for key in ('nation_gender_0','nation_gender_1')
                 for r in n.get(key,{}).get('stage_list_at_456',[]))
    all_stages = list(stages(roots))
    dates = Counter(r['date_at_184'] for r in all_stages if 'date_at_184' in r)
    return dict(section_items={s['section']:len(doc[s['section']]) for s in doc['sections'] if s['section'] in doc},
                nations=[dict(ordinal=n['nation_ordinal'], uid=n['nation_uid'], continent=n['continent_uid'],
                              club_count=len(n['clubs']),city_count=len(n['cities']),
                              entries_with_player_summaries=sum('club_data' in r for r in n['clubs'])) for n in doc['nations']],
                stage_u16_values=dict(sorted(Counter(y for r in all_stages for y in r.get('values_at_72',[])).items())),
                stage_packed_dates=[dict(bits=bits, year=bits>>16, day_of_year=bits&0xffff, count=n)
                                    for bits,n in sorted(dates.items())],
                metric_values=metrics)


def selftest(doc, raw):
    # An edit must change only its emitted field bytes, ruling out a verbatim
    # original-buffer or record-blob shortcut.
    metric = doc['metrics'][0]
    old = metric['float32_bits']
    try:
        metric['float32_bits'] ^= 1
        mutated = encode_summary(doc)
        n = doc['sections'][-1]['offset'] + 4
        if (mutated[:n] != raw[:n] or mutated[n+4:] != raw[n+4:] or
                struct.unpack_from('<I',mutated,n)[0]!=metric['float32_bits']):
            raise SummaryError('scalar edit did not land on its own wire field')
    finally:
        metric['float32_bits'] = old
    for malformed in (raw[:-1], raw+b'\0', b'\xff'+raw[1:]):
        try:
            decode_summary(malformed)
        except SummaryError:
            continue
        raise SummaryError('malformed archive accepted')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build',action='store_true')
    mode.add_argument('--selftest',action='store_true')
    args = parser.parse_args(argv)
    try:
        raw = cfg.dat_path('summary.dat').read_bytes()
        result = decode_summary(raw)
        rebuilt = encode_summary(result)
        digest = hashlib.sha256(raw).hexdigest()
        if rebuilt != raw or digest != SHA256:
            raise SummaryError('roundtrip or baseline SHA-256 mismatch')
        if args.selftest:
            selftest(result,raw)
        if args.build:
            OUT.mkdir(parents=True,exist_ok=True)
            result.update(sha256=digest,size=len(raw),diff=0,L4=0,binary='editor.exe', statistics=statistics(result))
            target = OUT/'summary_l3_full.json'
            temp = target.with_suffix('.tmp')
            with temp.open('w',encoding='utf-8') as stream:
                json.dump(result,stream,ensure_ascii=True,separators=(',',':'))
            temp.replace(target)
        print(f'{len(raw):,} B; sha256 {digest}; diff=0')
        return 0
    except (SummaryError, RecursionError) as ex:
        print(f'Validation failed: {ex}',file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError) as ex:
        print(f'Fatal: {ex}',file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
