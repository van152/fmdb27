"""Offline FM24/FM27 comparison. All image reads use whitelisted file-backed sections."""
from collections import Counter
from pathlib import Path
import json
import struct
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures'
F24 = CAP / 'wave4_fm24'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'wave2/w2_d4_native_14x54_ca_matrix_closure'))
import fm27_exact_ca_engine as model


def load(path):
    return json.loads(path.read_bytes())


class Image:
    def __init__(self, year):
        self.file = (ROOT / ('bin/fm24/fm.exe' if year == 24 else 'bin/game_plugin.dll')).open('rb')
        f = self.file
        f.seek(0x3c)
        f.seek(struct.unpack('<I', f.read(4))[0])
        assert f.read(4) == b'PE\0\0'
        _, n, _, _, _, opt, _ = struct.unpack('<HHIIIHH', f.read(20))
        header = f.read(opt)
        assert struct.unpack_from('<H', header)[0] == 0x20b
        self.base = struct.unpack_from('<Q', header, 24)[0]
        self.sections = {}
        for _ in range(n):
            name, virt, va, size, raw = struct.unpack_from('<8sIIII', f.read(40))
            name = name.rstrip(b'\0').decode('ascii')
            if name in ({'.sdata','.idata','.xtls','.udata'} if year == 24 else {'.xtext','.text','.xdata'}):
                self.sections[name] = (va, min(virt,size), raw)

    def read(self, rva, size):
        for va, span, raw in self.sections.values():
            if va <= rva and rva + size <= va + span:
                self.file.seek(raw + rva - va)
                data = self.file.read(size)
                assert len(data) == size
                return data
        raise ValueError(f'outside permitted sections: {rva:#x}+{size:#x}')

    def asm(self, rva, size):
        return list(Cs(CS_ARCH_X86, CS_MODE_64).disasm(self.read(rva,size), rva))

    def rtti(self, vt):
        col = struct.unpack('<Q', self.read(vt-8,8))[0] - self.base
        sig, off, _, td, _, self_rva = struct.unpack('<6I',self.read(col,24))
        assert sig == 1 and self_rva == col
        return self.read(td+16,150).split(b'\0')[0].decode(),off


def metrics(values):
    ds = list(values)
    return dict(n=len(ds), exact=ds.count(0), exact_rate=ds.count(0)/len(ds),
                min_delta=min(ds), max_delta=max(ds), max_abs=max(map(abs,ds)),
                mae=sum(map(abs,ds))/len(ds), rmse=(sum(d*d for d in ds)/len(ds))**0.5)


def block(mode, base, left=50, right=100, positions=None, bump=-1):
    pos = [1]*15
    for i in positions if positions is not None else [mode]:
        pos[i] = 20
    attrs = [base]*54
    attrs[24:26] = left, right
    if bump >= 0:
        attrs[bump] = 90
    return bytes(pos + attrs)


def misaligned(data, mode, alternate=False):
    # RCX supplied by the collector starts eight bytes before intended pos[0].
    raw = bytes(8) + data[:61]
    pos, attrs = raw[:15], raw[15:]
    mask = sum(bit for bit,r in zip(model.BITS,pos) if r >= 15)
    total = sum(max(0,r-10) for r in pos)
    w = model.effective_weights(mode, attrs[24], attrs[25])
    if alternate and mode == 2:
        w[0] += 1
    dx = model._solve(attrs, w, model.pos_slot_penalty(mask,total)//3)
    return min(200, max(1, int(dx * model.pos_factor(pos[mode]) / 100 + 0.5)))


def matrix():
    m24 = load(F24/'fm24_native_14x54_ca_matrix.json')
    m27 = load(CAP/'wave2_dynamic/native_14x54_ca_matrix.json')
    points = []
    expected = {model.POSITIONS[k] for k in model.ORDER}
    assert set(m24) == set(m27) == {'base_50_bump_90','base_70_bump_90'}
    for base in (50,70):
        key = f'base_{base}_bump_90'
        assert set(m24[key]) == set(m27[key]) == expected
        for name, a in m24[key].items():
            b = m27[key][name]
            k = model.POSITIONS.index(name)
            for r in (a,b):
                assert r['pos_idx'] == k and len(r['rcas_at_90']) == 54
                assert [v-r['base_rca'] for v in r['rcas_at_90']] == r['deltas_to_90']
            for i in range(-1,54):
                raw = block(k,base,bump=i)
                x,y = (r['base_rca'] if i < 0 else r['rcas_at_90'][i] for r in (a,b))
                points.append(dict(base=base, position=name, attr=i, fm24=x, fm27=y, diff24_minus27=x-y,
                                   sensitivity_diff=None if i<0 else a['deltas_to_90'][i]-b['deltas_to_90'][i],
                                   model27=model.ca_for_position(raw[:15],raw[15:],150,k),
                                   model_shifted=misaligned(raw,k), alternate_shifted=misaligned(raw,k,True)))
    return points


def feet():
    rows = []
    for r in load(F24/'fm24_native_weakfoot_205.json'):
        k = 7 if r['kind']=='mc_grid' else 12
        raw = block(k,60,r.get('lf',50),r.get('rf',100),r.get('pbits'))
        rows.append(dict(**r, model27=model.ca_for_position(raw[:15],raw[15:],150,k),
                         model_shifted=misaligned(raw,k), key=(k,raw.hex())))
    wave1 = []
    for r in load(CAP/'wave1/native_oracles_wave1.json')['ca_solver_0x017590D0_synthetic']:
        k = 12 if r['suite']=='multi_pos_sweep' else r['pos_idx']
        if r['suite']=='weak_foot_sweep':
            raw = block(k,r['base_attr'],r['left_foot'],r['right_foot'])
        elif r['suite']=='multi_pos_sweep':
            raw = bytes(r['pos15']) + block(k,70,60,100)[15:]
        else:
            assert r['suite']=='st_single_attr_bump' and r['val']==90
            raw = block(k,r['base'],bump=r['attr_idx'])
        wave1.append(dict(key=(k,raw.hex()), native=r['native_rca'],
                          model=model.ca_for_position(raw[:15],raw[15:],150,k)))
    return rows, wave1


def outputs(mask):
    return [sum(bool(mask & group) for group in groups) for groups in
            [(1,0x1c,0xe0,0x700,0x3800,0x1c000),(0x11248,0x8924,0x6490)]]


def penalties():
    p27 = load(CAP/'wave1/native_oracles_wave1.json')['pos_slot_penalty_0x0175C030']
    by_input = {(r['mask'],r['sum_minus_10']):r['penalty'] for r in p27}
    assert len(by_input)==len(p27)
    rows=[]
    for r in load(F24/'fm24_native_pos_penalty_234.json'):
        m=r['mask']
        assert int(r['mask_hex'],16)==m
        rows.append(dict(**r, total=0, model=model.pos_slot_penalty(m,0), model_out=outputs(m),
                         fm27_same_input=by_input.get((m,0)), back_front=bool(m&0x1c and m&0x1c000)))
    return rows, metrics(model.pos_slot_penalty(m,s)-v for (m,s),v in by_input.items())


def disasm_rows(im, start, stop):
    ins = im.asm(start,stop-start)
    assert ins and ins[-1].address+ins[-1].size == stop
    return [dict(rva=hex(i.address), code=i.bytes.hex(' '), op=i.mnemonic+' '+i.op_str) for i in ins]


def binary_evidence():
    from re import fullmatch
    result={}
    for year,start,end,first,fallback,windows in [
        (24,0x2625970,0x2625d22,0x1a8,0x5a154e4,[(0x2605cef,0x2605cf9),(0x260604d,0x260606a),(0x2627040,0x2627059),(0x225d0a6,0x225d0b2),(0x225fcac,0x225fccc),(0x23676bb,0x23676c9),(0x3322630,0x332264f),(0x19ca084,0x19ca0ae),(0x19ca314,0x19ca35f),(0x19ca416,0x19ca425),(0x19ca868,0x19ca8a7),(0x19cf510,0x19cf66b),(0x19cf6e9,0x19cf700),(0x19cf78d,0x19cf84d),(0x360f47d,0x360f497),(0x360f519,0x360f547)]),
        (27,0x1407f20,0x140829a,0x1ec,0x4e98ed8,[(0x13e61c3,0x13e61cd),(0x13e6671,0x13e6694),(0x11706fa,0x117072c),(0x175916e,0x17591b4),(0x175c030,0x175c19d),(0x17582e1,0x17582e8),(0x17583d0,0x1758404),(0x1758410,0x175847d),(0x3154870,0x315488a),(0x315491d,0x315494d)])]:
        im=Image(year)
        try:
            asm=disasm_rows(im,start,end)
            slots=[]
            sources=[]
            for i in asm:
                write=fullmatch(r'mov dword ptr \[rcx \+ (0x[0-9a-f]+)\], (?:eax|r9d)',i['op'])
                read=fullmatch(r'mov (?:r9d|eax), dword ptr \[rcx \+ (0x[0-9a-f]+)\]',i['op'])
                if read:
                    sources.append((int(read[1],16),i['rva']))
                if write:
                    src,rva=sources[-1]
                    slots.append(dict(src=src,dst=int(write[1],16),load=rva,store=i['rva']))
            assert len(sources)==len(slots)==16
            assert all(s['src']==first+4*k and s['dst']==s['src']+64 for k,s in enumerate(slots))
            vt = 0x5a6cd98 if year==24 else 0x4e4e018
            result[str(year)] = dict(container_vtable=hex(vt),container_rtti=im.rtti(vt),slots=slots, updater=asm, asm=[i for a,b in windows for i in disasm_rows(im,a,b)],
                                     fallback_rva=hex(fallback), fallback=struct.unpack('<15f',im.read(fallback,60)))
        finally:
            im.file.close()
    return result


def pools():
    im=Image(24)
    vectors=load(F24/'fm24_live_vectors.json')
    result=[]
    for j,v in enumerate(vectors):
        samples=[]
        for t in (0,1):
            prefix=F24/f'fm24_pool{j}_t{t}'
            meta=load(prefix.with_suffix('.json'))
            blob=prefix.with_suffix('.bin').read_bytes()
            assert len(blob)==meta['dumped']*meta['obj_size'] and meta['obj_size']==1024
            assert meta['global_rva']==v['global_rva'] and meta['count_total']==v['count']
            rs=meta['records']
            assert [r['bin_offset'] for r in rs]==list(range(0,len(blob),1024))
            objs={r['ptr']:blob[r['bin_offset']:r['bin_offset']+1024] for r in rs}
            assert len(objs)==len(rs)
            samples.append(objs)
        a,b=samples
        counts=Counter(struct.unpack_from('<Q',x)[0]-im.base for x in a.values())
        types={hex(k):dict(count=n,rtti=im.rtti(k)) for k,n in counts.items()}
        common=sorted(a.keys()&b.keys())
        changes={k:[i for i,(x,y) in enumerate(zip(a[k],b[k])) if x!=y] for k in common}
        row=dict(vector=v, t0=len(a),t1=len(b), t0_types=types, same_ptr=len(common), same_vptr=sum(a[k][:8]==b[k][:8] for k in common),
                 changed_at_same_address=changes, differing_bytes=sum(map(len,changes.values())),
                 same_row_changed=sum(x!=y for x,y in zip(a.values(),b.values())))
        if j==1:
            fields={}
            for name,fmt,off in [('rep0','H',0x1fa),('rep1','H',0x1fc),('rep2','H',0x1fe),('ca','H',0x200),('pa','h',0x202),('valuation','i',0x1d0)]:
                data=[struct.unpack_from('<'+fmt,x,off)[0] for x in a.values()]
                fields[name]=dict(offset=hex(off),min=min(data),max=max(data),distinct=len(set(data)),zero=data.count(0))
            row.update(fields=fields, pos_valid=sum(min(x[0x208:0x217])>=1 and max(x[0x208:0x217])==20 for x in a.values()),
                       attrs_valid=sum(min(x[0x217:0x24d])>=1 and max(x[0x217:0x24d])<=100 for x in a.values()),
                       witness=next(iter(a.values()))[0x1fa:0x24d].hex())
        result.append(row)
    im.file.close()
    return result


def fm27_layout():
    base=CAP/'wave1/live_snapshot'
    rows=load(base/'players_sample.json')
    blob=(base/'players_sample.bin').read_bytes()
    corpus={r['ptr']:r for r in load(CAP/'wave1/players_corpus_all.json')['players']}
    out=Counter()
    values=[]
    for r in rows:
        c=corpus[r['ptr']]
        o=r['bin_offset']
        assert r['idx']==c['idx'] and r['uid']==c['uid']
        for name,off,size in [('pos15',0x150,15),('attrs54',0x15f,54)]:
            out[name]+=list(blob[o+off:o+off+size])==c[name]
        for name,off,fmt in [('rep_cur',0x25e,'H'),('rep_home',0x260,'H'),('rep_world',0x262,'H'),('ca',0x264,'H'),('pa',0x266,'h')]:
            out[name]+=struct.unpack_from('<'+fmt,blob,o+off)[0]==c[name]
        values.append(struct.unpack_from('<i',blob,o+0x234)[0])
    return dict(n=len(rows),exact=out,value_min=min(values),value_max=max(values),value_zero=values.count(0))


def analyze():
    m=matrix(); w,ref=feet(); p,pstats=penalties(); binary=binary_evidence()
    native_keys={r['key'] for r in ref}
    raw=load(ROOT/'legacy_mirror/fm27game/tracks/t25_ca_rca_engine/out/weights_live_raw.json')['records']
    weights={r['index']:r['weights_int8'] for r in raw}
    assert set(weights)==set(model.ORDER)
    return dict(fm27_layout=fm27_layout(),matrix=m, feet24=w, feet27=ref, penalties24=p, binary=binary, pools=pools(),
                weights27_model=metrics(x-y for k in weights for x,y in zip(weights[k],model.WEIGHTS[k],strict=True)),
                matrix_native=metrics(r['diff24_minus27'] for r in m), matrix_model=metrics(r['model27']-r['fm27'] for r in m),
                matrix_shifted=metrics(r['model_shifted']-r['fm24'] for r in m), alternate=metrics(r['alternate_shifted']-r['fm24'] for r in m),
                sensitivity=metrics(r['sensitivity_diff'] for r in m if r['attr']>=0),
                feet_native_key_overlap=sum(r['key'] in native_keys for r in w),feet_model27=metrics(r['model']-r['native'] for r in ref),
                feet_model_vs_24=metrics(r['model27']-r['rca'] for r in w),feet_shifted=metrics(r['model_shifted']-r['rca'] for r in w),
                penalty24=metrics(r['model']-r['rax'] for r in p),penalty27=pstats,
                penalty_common=metrics(r['rax']-r['fm27_same_input'] for r in p if r['fm27_same_input'] is not None),
                hooks=load(CAP/'wave4_fm27/valuation_inline_hooks.json'))


if __name__=='__main__':
    audit=analyze()
    (OUT/'comparison.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:v for k,v in audit.items() if isinstance(v,dict) and 'n' in v},indent=2))
