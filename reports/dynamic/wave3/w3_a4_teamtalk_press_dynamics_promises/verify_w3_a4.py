"""离线复核 FM27 build 26797085。默认只读输入，报告输出限本目录。"""
import argparse
import bisect
import collections
import functools
import hashlib
import json
import mmap
import re
import struct
import sys
from pathlib import Path

import capstone
import numpy as np
import pefile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures/wave2_dynamic'
TRACKS = ROOT / 'legacy_mirror/fm27game/tracks'
DLL = ROOT / 'bin/game_plugin.dll'


def load(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Image:
    def __init__(self):
        self.file = DLL.open('rb')
        self.raw = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.bounds = [(lo, hi) for lo, hi, _ in struct.iter_unpack('<III', self.bytes(directory.VirtualAddress, directory.Size)) if lo < hi]
        self.bounds.sort()
        self.starts = [lo for lo, _ in self.bounds]

    def bytes(self, rva, size):
        sec = self.pe.get_section_by_rva(rva)
        require(sec is not None and rva - sec.VirtualAddress + size <= sec.SizeOfRawData, f'RVA 无文件映射 {rva:#x}')
        start = rva - sec.VirtualAddress + sec.PointerToRawData
        return self.raw[start:start + size]

    def unpack(self, fmt, rva):
        return struct.unpack(fmt, self.bytes(rva, struct.calcsize(fmt)))[0]

    def string(self, rva):
        return self.bytes(rva, 512).split(b'\0', 1)[0].decode('ascii')

    def bound(self, rva):
        i = bisect.bisect_right(self.starts, rva) - 1
        if i >= 0 and rva < self.bounds[i][1]:
            return self.bounds[i]
        return None

    def dis(self, rva, size):
        return list(self.md.disasm_lite(self.bytes(rva, size), rva))

    @functools.lru_cache(maxsize=2048)
    def function(self, rva):
        lo, hi = self.bound(rva)
        return self.dis(lo, hi - lo)

    def close(self):
        self.pe.close()
        self.raw.close()
        self.file.close()


def target(ins):
    return int(ins[3], 16) if ins[3].startswith('0x') else None


def rip(ins):
    match = re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]', ins[3])
    if match:
        return ins[0] + ins[1] + int(match[1] + match[2], 16)
    return None


def rows(im, rva, size):
    return [[hex(a), im.bytes(a, n).hex(), op + (' ' + args if args else '')] for a, n, op, args in im.dis(rva, size)]


L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
OPEN = '[待后续定向Hook]'
MATRIX = OUT / 'teamtalk_promises_matrix.json'


def table(im, site, count):
    base = rip(im.dis(site, 7)[0])
    return base, [base + im.unpack('<i', base + 4*j) for j in range(count)]


def vtable(im, vt, name, slot, expected):
    col = im.unpack('<Q', vt-8) - im.base
    sig, offset, _, td, _, self_rva = struct.unpack('<6I', im.bytes(col, 24))
    fn = im.unpack('<Q', vt+8*slot) - im.base
    require(sig == 1 and self_rva == col and im.string(td+16) == '.?AV'+name+'@@' and fn == expected, name)
    return dict(name=name, td=hex(td), col=hex(col), subobject_offset=offset, vtable=hex(vt), slot=slot, function=hex(fn))


def chain(im, path):
    result = []
    for caller, callee in zip(path, path[1:]):
        hits = [v for v in im.function(caller) if v[2]=='call' and target(v)==callee]
        require(hits, f'缺调用边 {caller:x}->{callee:x}')
        result.append(dict(caller=hex(caller), target=hex(callee), sites=[rows(im,v[0],v[1])[0] for v in hits]))
    return result


def static(im):
    digest = hashlib.sha256(im.raw).hexdigest()
    require(digest=='4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee' and im.base==0x180000000, 'DLL 构建不匹配')
    tables = [vtable(im,*spec) for spec in [
        (0x4fa5b28,'TEAM_TALK_MANAGER',0,0x2baf5d0),(0x4fa5b38,'TEAM_TALK_MANAGER',1,0x2b58450),
        (0x4f97560,'PRESS_CONFERENCE_MANAGER',0,0x2a60b70),(0x4f97578,'PRESS_CONFERENCE_MANAGER',1,0x2956500),
        (0x4e6d2f0,'INTERACTION_MANAGER',0,0x15ef320),(0x4e6d308,'INTERACTION_MANAGER',1,0x159a570),
        (0x4f6cbc8,'MORALE_MANAGER',1,0x2511cf0),(0x4f3f2b8,'MEDIA_MANAGER',1,0x2131cc0),
        (0x4e7a288,'PLAYER_IS_TEAM_LEADER_IN_SQUAD',1,0x3e21680),(0x4e7a308,'PLAYER_IS_INFLUENTIAL_MEMBER_OF_SQUAD',1,0x3e21830),
        (0x4e7a408,'PLAYER_SOCIAL_GROUP_IS_INFLUENTIAL',1,0x3e21b90),(0x4e7a488,'PLAYER_IS_INFLUENTIAL_MEMBER_OF_SOCIAL_GROUP',1,0x3e21df0),
        (0x4e7a508,'PLAYER_IN_MAIN_SOCIAL_GROUP',1,0x3e22070)]]
    paths = {k:chain(im,p) for k,p in {
        'teamtalk_entry':[0x2b5b1a0,0x1683640,0x1254810,0x11c7c40],
        'press':[0x2956500,0x2972240,0x2973f80,0x1d25ba0,0x12a70c0,0x3d20a0],
        'interaction':[0x159a570,0x25fdc90,0x25c9d80,0x1af61f0,0x10f00c0],
        'morale':[0x2511cf0,0x16585c0,0x10f05c0]}.items()}
    names = {hex(a): im.string(rip(im.dis(a,7)[0])) for a in [0x2b5b6b9,0x2b5bbaa,0x1af65c9,0x111d889,0x159ce18]}
    require(list(names.values())==['PLAYER_TEAM_TALK_ENTRY','TEAM_TALK','PLAYER_HAPPINESS','club_morale','PRESS_CONFERENCE_QUESTION'],'名字引用')
    enum_base,labels=table(im,0x4186642,75)
    b1,narrow=table(im,0x25c9efb,10)
    b2,wide=table(im,0x25c9f1f,19)
    require((enum_base,b1,b2)==(0x51d8ac0,0x4f72f38,0x4f72f60),'跳表')
    records=[]
    import reimpl_teamtalk_dynamics_v2 as model
    for reason,case in enumerate(labels):
        target_string=None if case==0x4186a1b else rip(im.dis(case,7)[0])
        label=im.string(target_string) if target_string else None
        idx=reason-51
        w=wide[idx] if 0<=idx<len(wide) else 0x25ca326
        n=narrow[idx//2] if 0<=idx<19 and idx%2==0 else 0x25ca073
        slot=model.promise_slot_init(reason) if reason in (51,63,69) else None
        records.append(dict(reason=reason,label=label,label_case=hex(case),string_rva=hex(target_string) if target_string else None,
            target_if_vd0_2_or_4=hex(w),target_other_vd0=hex(n),conditional_created_slot=slot,
            breach_coefficient=None,trigger_threshold=None,hierarchy_multiplier=None))
    require([r['reason'] for r in records if r['label'] is None]==[44],'默认枚举')
    require([j+51 for j,x in enumerate(wide) if x!=0x25ca073]==[51,61,63,69],'19项分派')
    caps={}
    for site in (0x16589d3,0x1658a12):
        base,entries=table(im,site,6);caps[hex(base)]=[hex(x) for x in entries]
    constants={hex(v[0]):{'rva':hex(rip(v)),'f64':im.unpack('<d',rip(v))} for v in im.function(0x1683640) if v[2]=='mulsd' and rip(v)}
    threshold=im.unpack('<f',rip(im.dis(0x15c1f0e7,7)[0]));require(threshold==model.f32(0.66),'社交圈阈值')
    ranges=[(0x4186631,0x4186652),(0x25c9e16,0x25c9e49),(0x25c9ecd,0x25ca073),(0x1af620d,0x1af6219),(0x1af6256,0x1af62b2),
        (0x165883a,0x1658885),(0x165899e,0x1658ac9),(0x1658ada,0x1658b1e),(0x2b58553,0x2b5858e),(0x2b58616,0x2b58620),
        (0x2b5d054,0x2b5d0e5),(0x2b5d144,0x2b5d1a7),(0x2b5d1d6,0x2b5d255),(0x2b5ee01,0x2b5eec7),(0x2b5fa89,0x2b5fb65),
        (0x1683653,0x16836ed),(0x168376a,0x16837b7),(0x16838ed,0x168391e),(0x2515118,0x2515126),(0x2515193,0x25151c2),
        (0x29741b1,0x2974203),(0x3e217ed,0x3e217f5),(0x3e21830,0x3e21835),(0x3e21b90,0x3e21b95),(0x3e21f04,0x3e21fc9),
        (0x3e221c1,0x3e221d5),(0x15c1f0a7,0x15c1f0f5),(0x15393fd,0x1539437),(0x1254958,0x1254983),(0x12549f1,0x1254a1e)]
    ranges.extend([(0x2b5d2c7,0x2b5d2d7),(0x2b5d336,0x2b5d36a),(0x2b5ed19,0x2b5ed54),(0x16588ce,0x165899e),(0x16585d0,0x165862f)])
    for site,label in [(0x4f97fae,'response_tone_id'),(0x4f97f8c,'asker_body_language_id')]:
        require(im.string(site)==label,'发布会字段名');names[hex(site)]=label
    profile=load(TRACKS/'t21b_attr_space/out/attr_space_full.json')['personality']
    for name,info in profile.items():
        site=int(info['name_rva'],16); write=int(info['write_rva'],16)
        require(im.string(rip(im.dis(site,7)[0]))==name,'人格字段名 '+name)
        ins=im.dis(write,15)[0]
        require(ins[2]=='mov' and hex(-info['offset_displacement']) in ins[3],name+' 写点')
        names[hex(site)]=name;ranges.append((write,write+ins[1]))
    evidence={hex(a):rows(im,a,b-a) for a,b in ranges}
    return dict(dll_sha256=digest,vtable=tables,chains=paths,strings=names,code=evidence,cap_tables=caps,cap_factors=constants,group_cutoff_f32=threshold),records


def histogram(values):
    return dict(sorted(collections.Counter(int(v) for v in values).items()))


def dynamic(im):
    exclusions={v['ptr'] for name in ('perturbations_clean_results.json','perturbations_t30_results.json') for v in load(CAP/name)}
    snapshots=[];meta=[];manifest={};vb=set()
    offsets={'0x26c':(0x26c,False),'0x26d':(0x26d,True),'0x2fb':(0x2fb,False),'0x2fc':(0x2fc,False)}
    for tag in ('t0','t1','t30'):
        p=CAP/('clean_snap_'+tag);info=load(p/'meta.json');entries=load(p/'players_sample.json');data=(p/'players_sample.bin').read_bytes()
        for fname in ('meta.json','players_sample.bin','players_sample.json'):
            manifest[f'{p.name}/{fname}']=hashlib.sha256((p/fname).read_bytes()).hexdigest()
        selected={};uid=set();all_addrs=set();count=0
        for x in entries:
            require(x['ptr'] not in all_addrs,'重复地址');all_addrs.add(x['ptr'])
            if x['shift']!=0:continue
            count+=1;uid.add(x['uid']);a=x['bin_offset'];b=data[a:a+x['bin_size']]
            require(len(b)==x['bin_size'] and len(b)>0x2ff,'缺记录')
            base=int(info['module_base'],16);require(struct.unpack_from('<Q',b)[0]-base==int(x['vt_rva'],16),'快照 vptr')
            vb.add(struct.unpack_from('<Q',b,8)[0]-base)
            if x['ptr'] not in exclusions:selected[x['ptr']]=b
        snapshots.append(selected);meta.append(dict(tag=tag,pid=info['pid'],base=info['module_base'],date=info['current_date_str'],sampled=len(entries),shift0=count,unique_metadata_uids=len(uid),excluded=count-len(selected)))
    require(len({(m['pid'],m['base']) for m in meta})==1,'会话变更');require(vb=={0x4e893bc} and im.unpack('<i',next(iter(vb))+8)==680,'虚基址布局')
    short=load(CAP/'clean_7day_players_diff.json');long=load(CAP/'clean_30day_players_diff.json');daily={}; adjusted={}
    for m,s in zip(meta,snapshots):
        daily[m['tag']]={key:histogram((model_byte(b[o],sgn) for b in s.values())) for key,(o,sgn) in offsets.items()}
    for j,k in [(0,1),(0,2),(1,2)]:
        a,b=snapshots[j],snapshots[k];keys=a.keys() & b.keys(); ids=[x for x in keys if a[x][0x294:0x29c]==b[x][0x294:0x29c]]
        require(len(ids)==len(keys),'身份字段漂移');out={}
        for key,(o,sgn) in offsets.items():
            pairs=[(model_byte(a[x][o],sgn),model_byte(b[x][o],sgn)) for x in ids];d=[y-x for x,y in pairs]
            out[key]=dict(n=len(d),changed=sum(v!=0 for v in d),up=sum(v>0 for v in d),down=sum(v<0 for v in d),delta=histogram(d),before=histogram(x for x,y in pairs),after=histogram(y for x,y in pairs))
        adjusted[meta[j]['tag']+'_'+meta[k]['tag']]=out
    early=adjusted['t0_t1']['0x26c'];late=adjusted['t0_t30']['0x26c']; hit=next(v for v in short['top_mutated_offsets'] if int(v['offset'],16)==0x26c)
    require(early['n']==short['matched_unperturbed_shift0_players'] and early['changed']==hit['players_changed'],'8日差分不符')
    require(len(snapshots[0].keys() & snapshots[2].keys())+len(exclusions)==long['matched_shift0_players'],'46日差分不符')
    require([m['date'] for m in meta]==[short['date_t0'],short['date_t1'],long['date_t30']] and long['date_t0']==short['date_t0'],'日期不符')
    hot=load(CAP/'rip_active_vs_idle_diff.json')['active_only_hot_rvas'];intervals=[im.bound(r) for r in [0x2b5b1a0,0x2b58450,0x2956500,0x159a570,0x25c9d80,0x16585c0,0x2511cf0]]
    return dict(grade=L4,meta=meta,excluded_ptrs=len(exclusions),source_sha256=manifest,vbtable=hex(next(iter(vb))),vbdisp=680,endpoint_hist=daily,paired=adjusted,
        source_46day_all_shift0=long['matched_shift0_players'],active_only_rips=len(hot),overlaps=[v['rva'] for v in hot if any(a<=int(v['rva'],16)<b for a,b in intervals)],event_labeled_samples=0)


def model_byte(value,signed):
    return value-256 if signed and value>=128 else value


def selftest():
    import reimpl_teamtalk_dynamics_v2 as m
    require([v for v in range(256) if m.kind_selected(v)]==[4,5,6,7,8,20],'kind')
    require([m.slot_grade(x) for x in range(256)]==[1,1,2,3,4,5]+[6]*122+list(range(128,256)),'grade')
    require([m.member_rule(x) for x in [[],[149,150],[150,151]]]==[1,1,2] and m.member_rule([],False)==0,'member')
    require([m.main_group_rule(x) for x in [0,1,2,255]]==[2,1,1,1],'main')
    require([m.group_rule([v,0,0,0],[100,0,0,0],0xff) for v in [65,66,67]]==[1,2,2],'group cutoff')
    for score in range(1,21):
        first=(2**32+99+score**2)//(100+score**2)
        require(m.entry_pressure(64,score,9,first-1)==8 and m.entry_pressure(64,score,9,first)==9,'pressure')
    require(m.personality_gate(10,10,9,10,0,0,-1,0) and not m.personality_gate(10,10,10,10,0,0,-1,0),'personality gate')
    for mode,expected in [(True,[14,12,10,8,8,6]),(False,[12,8,6,4,2,1])]:
        require([m.morale_cap_for_record(x,30,mode,1)[1] for x in range(1,7)]==expected,'cap table')
        require(m.morale_cap_for_record(255,30,mode,1)[1]==(14 if mode else 12),'sentinel cap')
    try:m.effect(tone='冷静')
    except m.UnresolvedModel:return True
    raise ValueError('未知项必须拒绝预测')


def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--build',action='store_true');args=parser.parse_args()
    im=Image()
    try:
        facts,records=static(im);dyn=dynamic(im);selftest()
        matrix=dict(build=26797085,evidence=L3,promises=records,grade_tables=facts['cap_tables'],group_cutoff=facts['group_cutoff_f32'],
            teamtalk={'numeric_kind':[4,5,6,7,8,20],'numeric_entry_flags':[1,2,0x40,0x5010], 'local_checks':['0x2b5d194','0x2b5ee26','0x2b5fab6'],
            'axes':{'tone':['鼓励','冷静','愤怒','扔水瓶'],'personality':['Professionalism','Determination','Pressure','Temperament','Ambition','Controversy'],
            'phase':['赛中','半场','赛后'],'score':['领先','平局','落后'],'relative_strength':['强','相当','弱'],'hierarchy':['Team Leader','Highly Influential','Core Social Group']},
            'unresolved_default':{'grade':OPEN,'morale_delta':None,'focus_delta':None,'tension_delta':None,'propagation_weight':None}},
            hierarchy={'member_rule':{'site':'0x3e21fba','nonempty_pair_average_cutoff':150,'at_or_above':2,'below':1},'group_rule':{'site':'0x15c1f0e7','f32_cutoff':facts['group_cutoff_f32'],'at_or_above':2,'below':1},'main_group_matched':{'site':'0x3e221c9','group_byte_zero':2,'group_byte_nonzero':1},'propagation_weight':None},
            branch_formulas=[{'site':'0x2b5d1d6','condition':'entry.flags & 0x40; high32(draw_u32 * (100 + signed_morale**2)) == 0','output':'decrement adjusted byte +0x53, bounded to 1..20 on normal inputs'}, {'site':'0x2b5fab6','condition':'signed(field52) + signed(field54) - signed(record_value) >= 11','continuation':'personality_gate in reimplementation'}, {'site':'0x2b5ee26','condition':'signed(context5a) >= 51 and signed(morale) >= 16 and high32(draw_u32 * 20) < signed(field52)','output':'conditional jump 0x2b5f4e7'}],
            press={'response_tone_id_string':'0x4f97fae','record_filter_site':'0x29741cf','accepted_raw_2f4':[2,3],'response_tone_relation_delta':None,'status':OPEN},dynamic_summary={k:{o:{q:t[q] for q in ('n','changed','up','down')} for o,t in fields.items()} for k,fields in dyn['paired'].items()})
        if args.build:dump(MATRIX,matrix)
        require(load(MATRIX)==matrix,'落盘矩阵与重算不一致')
        verification=dict(artifact_verification_pass=True,all_pass=False,exact_engine_closed=False,static=facts,dynamic=dyn,model_selftest=True,matrix_sha256=hashlib.sha256(MATRIX.read_bytes()).hexdigest(),event_backtest={'n':0,'mae':None})
        dump(OUT/'verification.json',verification)
        print('verified',len(records),'reasons',matrix['dynamic_summary']);print('artifact_verification_pass=True exact_engine_closed=False')
    except Exception as exc:
        dump(OUT/'verification.json',dict(artifact_verification_pass=False,all_pass=False,error=str(exc)));raise
    finally:im.close()


if __name__=='__main__':main()
