"""Re-read FM27 code, tables and constants; check the offline path models."""
import hashlib
import json
import math
import random
import re
import struct
import sys
from contextlib import redirect_stdout
from io import StringIO

from inspect_me import DLL, HERE, HIGH, LOW, Image
import reimpl_gk_pass_duels as model
from replay_score import compile_score, replay

HASH = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
BLOCKS = {
    (0x4874650,0x48749b6): '91219807c6e43f88bb57455a45c8b7475bb895a174c38ac2ad9cbf0d48a70247',
    (0x3195a20,0x3195b74): '27e59b4e7401c3305fe987b4fcecb04010aec80a3f9b00615225ef18673b1df9',
    (0x477a818,0x477a8ec): '4f62693cd5cc6686f01fb2006f30c823e4493508c362979dd30450f9be20c6c3',
    (0x48c0fc6,0x48c1007): '050fdace6fc274cd788e026550eee7c6bc4c42035732d241d0536287d6175ab8',
    (0x486813d,0x48681f3): 'a50a6b2edc346a7f159a8e3e2f0bb126df0fec6b69c1171a5cbb5a2e22fbf313',
    (0x7da0a0,0x7da54f): '3426480d344bb176decacce43be138fff70b0a54ccbf9dc0657bbc7933ecc0ad',
}
WINDOWS = [*BLOCKS, (0x1daadac,0x1daae21),(0x1daaffa,0x1dab022),
    (0x477a8ec,0x477a9d1),(0x477a9f5,0x477aa77),(0x4866756,0x48667f6),
    (0x4868c69,0x4868c9f),(0x486c9e0,0x486c9ff),(0x486fb2d,0x486fb34),
    (0x4866990,0x48669ab),(0x489e41f,0x489e467),(0x489ec71,0x489ec80),
    (0x1873444,0x1873474),(0x47e32ee,0x47e32f8),(0x47e3a5e,0x47e3a66)]
NAMES = {0x13:'GK_SAVE_CATCH',0x14:'GK_SAVE_CATCH_DIVE',0x15:'GK_SAVE_PARRY',
    0x16:'GK_SAVE_PARRY_DIVE',0x17:'GK_SAVE_SPREAD',0x18:'GK_SAVE_KBLOCK',0x19:'GK_SAVE_BEATEN',
    0x2d:'GK_SAVE_STRETCH',0x1c:'TACKLE_STANDING',0x1d:'TACKLE_SLIDING',0x1e:'TACKLE_TWO_FOOTED_LUNGE',
    0x1f:'TACKLE_SHIRT_PULL',0x20:'TACKLE_PUSH_OPPONENT',0x2a:'REFEREE_GIVE_CARD',0x2b:'REFEREE_GIVE_CARD_QUICK'}


def main():
    im = Image()
    checks = {}
    check = lambda name, value: checks.update({name:bool(value)})
    samples = {'native_paired_match_events':0}
    digest = hashlib.sha256(im.data).hexdigest()
    h = im.pe.OPTIONAL_HEADER
    binary = dict(path='bin/game_plugin.dll', sha256=digest, size=len(im.data), image_base=hex(h.ImageBase),
                  timestamp=hex(im.pe.FILE_HEADER.TimeDateStamp), size_of_image=hex(h.SizeOfImage))
    check('python_3_14',sys.version_info[:2] == (3,14))
    truth = (HERE.parents[1]/'docs/TRUTH_TABLE.md').read_text(encoding='utf-8')
    check('truth_table_build',digest == HASH and HASH in truth and len(im.data)==406938072 and h.ImageBase==0x180000000 and h.SizeOfImage==0x1849a000 and im.pe.FILE_HEADER.TimeDateStamp==0x6aff57a2)
    cache = {}
    def instructions(rva):
        bounds = im.function(rva)
        if bounds not in cache:
            cache[bounds] = {a:(n,o,s) for a,n,o,s in im.dis(*bounds)}
        return cache[bounds]
    for (a,b), expected in BLOCKS.items():
        check(f'bytes_{a:x}',hashlib.sha256(im.bytes(a,b-a)).hexdigest()==expected)
    text = StringIO()
    with redirect_stdout(text):
        for a,b in WINDOWS:
            rows = instructions(a)
            check(f'boundaries_{a:x}',a in rows and (b in rows or im.function(a)[1]==b))
            print(f'\n[{a:#x},{b:#x}) | pdata {tuple(map(hex,im.function(a)))}')
            im.window(a,b)
    evidence = text.getvalue().encode('utf-8')
    if len(evidence)>195000:
        raise ValueError('disassembly exceeds output budget')
    (HERE/'instructions.txt').write_bytes(evidence)
    tables = {}
    for key, expected in NAMES.items():
        table=0x4ca5d30
        entry=table+struct.unpack('<i',im.bytes(table+4*key,4))[0]
        n,o,s=instructions(entry)[entry]
        target=entry+n+struct.unpack('<i',im.bytes(entry+n-4,4))[0]
        name=im.bytes(target,60).split(b'\0')[0].decode('ascii')
        check(f'action_{key:02x}',o=='lea' and s.startswith('r9, [rip') and name==expected)
        tables[hex(key)]=dict(lea=hex(entry),literal=hex(target),name=name)
    direct_calls = {0x48681c9:0x4874650,0x4868c7a:0x4874650,0x486699e:0x489dea0,0x4874927:0x475c9b0,
        0x4766c81:0x47797e0,0x4767356:0x47797e0,0x476ed9d:0x47797e0,0x4770b8e:0x47797e0,
        0x48b6ac4:0x48bc3f0,0x48d74bf:0x48bc3f0,0x4908aad:0x48bc3f0,0x490a3cb:0x48bc3f0,0x187344c:0x3195a20}
    for site,dest in direct_calls.items():
        check(f'call_{site:x}',instructions(site).get(site)==(5,'call',hex(dest)))
    constants={0x4874731:20,0x48747b7:-10,0x4874853:20,0x48748c0:-20,0x48748f7:-15,0x4874941:-0.1,
        0x477a82f:3,0x477a843:-100,0x477a854:100,0x477a8be:100,0x477a8d1:10,0x477a9b3:-2,0x477a9bb:2,0x48c0fcf:3.66,0x48c0fdf:-3.66}
    for site,value in constants.items():
        n,o,s=instructions(site)[site]
        target=site+n+struct.unpack('<i',im.bytes(site+n-4,4))[0]
        check(f'rip_{site:x}','[rip' in s and im.bytes(target,4)==struct.pack('<f',value))
    hits=[]
    raw=im.bytes(LOW,HIGH-LOW)
    for m in re.finditer(re.escape(bytes.fromhex('2e020000')),raw):
        r=LOW+m.start(); f=im.function(r)
        row=next(((hex(a),o,s) for a,(n,o,s) in instructions(r).items() if a<=r<a+n),None) if f else None
        hits.append(dict(operand_at=hex(r), instruction=row))
    operands=[row['instruction'][0] for row in hits if row['instruction'] and ' + 0x22e]' in row['instruction'][2]]
    check('literal_height_operands',len(hits)==20 and operands==['0x47e32ee','0x47e3a5e'])
    rng=random.Random(522)
    draws_ok=True
    for _ in range(512):
        state=rng.getrandbits(64); inc=rng.getrandbits(64); dy=rng.randrange(-200,201)
        value,new=model.component_draw(dy,0,state,inc)
        mixed=(((state>>18)^state)>>27)&0xffffffff
        rot=state>>59
        u=((mixed|(mixed<<32))>>rot)&0xffffffff
        b=abs(dy)*300
        expected=model.f32(model.f32((-b+(u*2*b//2**32))/100)/10)
        draws_ok &= value==expected and new==((state*6364136223846793005+inc)%2**64 if b else state)
    samples['pcg_integer_coordinate_vectors']=512
    check('pcg_reference',draws_ok and model.component_draw(0,0,73,55)==(0,73) and model.component_draw(0.00001,0,73,55)[1]!=73)
    data=bytearray(0x180)
    for i in [0x16b,0x16c,0x16a,0x16e,0x172,0x174,0x17f,0x16f]:data[i]=15
    data[0x16f]=13
    check('gk_equal_118',model.gk_aggregate_gate(data,7250) and not model.gk_aggregate_gate(data,7249))
    data[0x16f]=12
    check('gk_117',not model.gk_aggregate_gate(data,7250))
    check('projection', [model.goal_projection(x,2) for x in [-4,0,1,4]]==list(map(model.f32,[-3.66,0,1.83,3.66])))
    check('component_saturation',[model.component_store(5,2,x) for x in [-3,0,3]]==[1,3,5])
    check('xy_only',model.candidate_distance((3,4,100),(0,0,-3))==5)
    score_vectors=[(0,0,0,False,0,0,5,-5),(0,0,0,True,0,0,5,5),
        (0,0,0x10,False,0,100,5,45),(0,0,0x80,False,0,100,5,25),
        (0x800000,0,0,True,0,100,5,-15),(0x800000,0,4,True,100,3,5,-20),
        (0,0,0x60,False,0,23,20,5),(0,0,0x60,False,0,24,20,25),
        (1<<34,1,1,False,0,0,5,25),(0,0,0x60,True,0,22,5,-10)]
    for i,(state,code,flags,sel,helper,x,width,out) in enumerate(score_vectors):
        check(f'score_vector_{i}',model.candidate_score((3,4),(0,0),state,code,flags,sel,helper,x,width)==out)
    samples['candidate_score_vectors']=len(score_vectors)
    score_code=compile_score(im)
    replay_errors=0
    for i in range(4096):
        flags=rng.randrange(256) | rng.choice([0,0,0,0x100,0x400,0x800,0x2000])
        pos=tuple(model.f32(rng.uniform(-55,55)) for _ in range(2))
        ref=tuple(model.f32(rng.uniform(-55,55)) for _ in range(2))
        args=(pos,ref,rng.choice([0,1<<34,0x800000,0x6200000]),rng.randrange(10),flags,
              bool(i&1),rng.randrange(-75,101),rng.choice([3,8,23,30,50]),rng.choice([5,25]))
        decoded=replay(im,score_code,*args,i%2,(i>>1)%2,(i>>2)%2)
        replay_errors+=struct.pack('<f',decoded)!=struct.pack('<f',model.candidate_score(*args))
    samples.update(candidate_instruction_replays=4096,candidate_f32_mismatches=replay_errors)
    check('score_against_decoded_instructions',replay_errors==0)
    check('rank_ties_unordered',model.rank_gate(2,2,2,5,[5,6,math.nan])==(2,2,True) and model.rank_gate(0,2,2,5,[])==(1,None,False))
    check('rank_cutoff',model.rank_gate(2,2,2,0,[1,2])==(2,3,False))
    masks=[((11,13,12,10,10,0,0,0,0),64),((11,15,13,15,5,15,15,0,0),18),
        ((11,15,13,15,5,15,14,0,0),130),((11,15,13,16,15,15,15,0,0),17),
        ((11,13,7,2,10,0,0,0,0),768),((11,13,7,2,10,0,0,1,0),1),
        ((11,13,7,2,10,0,0,1,1),768),((10,13,13,10,10,0,0,0,0),32)]
    check('official_threshold_vectors',all(model.official_mask(*a)==b for a,b in masks))
    samples['official_mask_vectors']=len(masks)
    report=HERE/'REPORT.md'
    check('report_present',report.is_file() and 0<report.stat().st_size<200000 and all(x in report.read_text(encoding='utf-8') for x in ['0x4874650','0x3195A20','0x48C0FC6','DOGSO','[待进一步动态验证]']))
    scope={'region':[hex(LOW),hex(HIGH)],'end_exclusive':True,'build':26797085,'action_outcomes':{'gk_save_rush':False,'pass_selection_and_error':False,'dribble_tackle_intercept':False,'foul_card':False},'evidence':'static code and synthetic branch vectors', 'disassembly':'instructions.txt','instruction_sha256':hashlib.sha256(evidence).hexdigest()}
    scope['report_sha256']=hashlib.sha256(report.read_bytes()).hexdigest() if report.is_file() else None
    passed=all(checks.values()); closed=all(scope['action_outcomes'].values())
    result=dict(all_pass=passed and closed,artifact_verification_pass=passed,exact_engine_closed=closed,samples=samples,checks=checks,scope=scope,binary=binary,action_table=tables,height_search=hits)
    out=HERE/'verification.json'; serialized=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    out.write_text(serialized,encoding='utf-8'); assert json.loads(out.read_text(encoding='utf-8'))==json.loads(serialized)
    print(f'{sum(checks.values())}/{len(checks)} artifact checks; exact_engine_closed={closed}; {out.stat().st_size} bytes')
    if not passed: print([name for name,ok in checks.items() if not ok]); return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
