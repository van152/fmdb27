"""Verify the FM27 W5-08 artifacts against local PE bytes and snapshots."""
import collections
import hashlib
import json
import sys
import struct
from pathlib import Path

sys.dont_write_bytecode = True
from inspect_w5_08 import Image, OUT, ROOT, SHA, TRACK, rip, rule_tables, vtable
from verify_w3_a4 import table, dynamic, require
import reimpl_morale_promises as model


def save(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    tmp.replace(path)


def wave4():
    snaps = []
    metadata = []
    for tag in ('snap_t0', 'snap_t_hook10', 'snap_t_d243'):
        p = ROOT / 'captures/wave4_fm27' / tag
        meta = json.loads((p/'meta.json').read_bytes())
        records = json.loads((p/'players_sample.json').read_bytes())
        blob = (p/'players_sample.bin').read_bytes()
        rows = {}
        for r in records:
            if r['shift'] != 0 or int(r['vt_rva'], 16) != 0x4e893d8:
                continue
            start = r['bin_offset']
            data = blob[start:start+r['bin_size']]
            require(len(data) >= 0x29c and struct.unpack_from('<Q', data)[0] == int(meta['module_base'],16)+0x4e893d8, 'W4 player layout')
            require(r['ptr'] not in rows, 'duplicate snapshot pointer')
            rows[r['ptr']] = (data[0x294:0x29c], data[0x26c], model.signed_byte(data[0x26d]))
        snaps.append(rows)
        metadata.append([tag, meta['current_date_str'], meta['pid'], meta['module_base'],len(rows)])
    require(len({(r[2],r[3]) for r in metadata})==1, 'W4 session')
    result = {}
    for j,k in [(0,1),(1,2),(0,2)]:
        a,b = snaps[j],snaps[k]
        common = a.keys() & b.keys()
        ids = [i for i in common if a[i][0]==b[i][0]]
        fields = {}
        for col,field in [(1,'+0x26C'),(2,'+0x26D')]:
            hist = collections.Counter(b[i][col]-a[i][col] for i in ids)
            fields[field] = {'n':len(ids),'changed':len(ids)-hist[0],'delta':dict(sorted(hist.items()))}
        result[metadata[j][1]+'_'+metadata[k][1]] = {'identity_excluded':len(common)-len(ids),'fields':fields}
    return {'metadata':metadata,'paired':result}


def verify(result):
    im = Image()
    try:
        result['binary'].update(sha256=hashlib.sha256(im.raw).hexdigest(),size=len(im.raw),image_base=hex(im.base))
        require((result['binary']['sha256'],len(im.raw),im.base)==(SHA,406938072,0x180000000),'build')
        checks = result['checks']
        checks['build'] = True
        signatures = {0x2515000:'0f85fafcffff',0x25150fa:'4181f851b81e05',0x251518a:'4181f8cccccc0c',0x25151c2:'4181f899999919',0x25151a9:'88936c020000',0x25151f8:'8886ba000000',0x377279f:'01c939c10f4dc8',0x37727bc:'43884ce605',0x377293f:'4869d067666666',0x377294d:'48c1fa23',0x3e2be6a:'0fb7474e',0x2b5d144:'490faff848c1ef20',0x2b5d14c:'4100bb6d020000',0x2b5d187:'4188836d020000',0x3e1f5d4:'6641b82c00',0x3e1f6c4:'6641b82b00'}
        for a,d in signatures.items():
            require(im.bytes(a,len(d)//2).hex()==d,hex(a))
        checks['instruction_signatures']={hex(a):v for a,v in signatures.items()}
        tables=rule_tables(im)
        require(tables['0x4e7e3f8']['slots'][1]=='0x3e2b2b0' and tables['0x4e7e788']['slots'][1]=='0x3e2bd80','RTTI')
        checks['blend_vtable']=vtable(im,0x5094f58,'TEAM_BLEND_MANAGER',1,0x3772130)
        save(OUT/'rule_tables.json',tables)
        base,entries=table(im,0x4186642,75)
        narrowbase,narrow=table(im,0x25c9efb,10)
        widebase,wide=table(im,0x25c9f1f,19)
        records=[]
        for i,a in enumerate(entries):
            s=None if a==0x4186a1b else rip(im.dis(a,7)[0])
            idx=i-51
            records.append(dict(reason=i,case_rva=hex(a),string_rva=hex(s) if s else None,label=im.string(s) if s else None,wide_target=hex(wide[idx] if 0<=idx<19 else 0x25ca326),narrow_target=hex(narrow[idx//2] if 0<=idx<19 and idx%2==0 else 0x25ca073),breach_threshold=None,transfer_request_penalty=None))
        require([r['reason'] for r in records if r['label'] is None]==[44] and (base,narrowbase,widebase)==(0x51d8ac0,0x4f72f38,0x4f72f60),'75 reason dispatch')
        save(OUT/'promise_reasons.json',records)
        result['samples']['reason_slots']=len(records)
        base,entries=table(im,0x3e2b482,22)
        require(base==0x5125b5c,'playing time table')
        codes=[]
        for site in entries:
            codes.append(next(int(args.split(', ')[1],0) for _,_,op,args in im.dis(site,4) if op=='mov' and args.startswith('dl,')))
        errors=collections.Counter()
        for rule in range(24):
            for code in range(256):
                ref=1+int(1<=rule<=22 and code==codes[rule-1])
                errors[model.failed_playing_time_match(rule,code)-ref]+=1
        require(errors=={0:6144},'22-way predicate')
        checks['playing_time']={'jump_table':hex(base),'codes':codes,'error_hist':dict(errors)}
        require(all(model.active_playing_time([(None,x),(None,5)],0)==1+int(x in (5,242,243)) for x in range(65536)),'first matching record')
        checks['active_kind_domain']=65536
        gates=0
        for mode in range(256):
            for current, baseline, p128, p120, threshold, dest, value in [(9,10,True,True,0xccccccc,'player+0x26C',10),(11,10,True,True,0x51eb851,'player+0x26C',10),(9,10,False,True,0x19999999,'[player+0x120]+0xBA',9)]:
                for draw in [threshold,threshold+1]:
                    expected=(dest,value) if ((mode-3)&255)<=253 and draw<=threshold else None
                    require(model.morale_candidate(current,baseline,p128,p120,draw,mode)==expected,'mode / random gate')
                    gates+=1
        checks['morale_threshold_cases']=gates
        require(model.blend_rise(1,80)==2 and model.blend_rise(40,41)==40 and model.blend_rise(40,80)==60,'blend rising branch')
        require(model.talk_modifier(0x5010,0,1,20)==(-1,-1) and model.talk_modifier(3,1,2**32-1,20)==(5,1) and model.talk_modifier(2,-25,0,9)==(-9,3),'talk signed adjustment')
        w2=dynamic(im); w4=wave4();save(OUT/'endpoint_deltas.json',{'wave2':w2,'wave4':w4})
        result['samples']['wave2_morale']={k:{s:v['0x26c'][s] for s in ('n','changed')} for k,v in w2['paired'].items()}
        result['samples']['wave4_morale']={k:{s:v['fields']['+0x26C'][s] for s in ('n','changed')} for k,v in w4['paired'].items()}
        checks['report_nonempty']=(TRACK/'REPORT.md').stat().st_size>0
        require(checks['report_nonempty'],'empty report')
        result['artifact_verification_pass']=True
    finally:
        im.close()


def main():
    OUT.mkdir(exist_ok=True)
    r=dict(all_pass=False,artifact_verification_pass=False,exact_engine_closed=False,samples={'paired_labeled_events':0,'engine_error_histogram':None},checks={},scope={'build':26797085,'engine_scope':'team talk, promises, morale, social groups, cohesion and match decisions','unresolved':['event inputs to outcomes','promise progress and penalties by type','social propagation','familiarity to pass and decision']},binary={'path':'bin/game_plugin.dll'})
    try:
        verify(r)
    except Exception as e:
        r['error']=repr(e)
        raise
    finally:
        save(TRACK/'verification.json',r)
    print(json.dumps({k:r[k] for k in ('artifact_verification_pass','exact_engine_closed','samples')},ensure_ascii=True))


if __name__=='__main__':main()
