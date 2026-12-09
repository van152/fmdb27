"""离线复核。首次生成目录用 --catalog；常规运行独立重建并比较已交付目录。"""
import argparse
import bisect
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

sys.dont_write_bytecode = True
import capstone
from capstone.x86 import X86_REG_RIP, X86_OP_MEM
import pefile
import reimpl_match_duels_v2 as model

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures' / 'wave2_dynamic'
LEGACY = ROOT / 'legacy_mirror/fm27game/tracks'
DLL = ROOT / 'bin/game_plugin.dll'
PIN = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
CAT = OUT / 'match_duels_gk_rvas.json'
VER = OUT / 'verification.json'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


class Image:
    def __init__(self):
        self.pe = pefile.PE(str(DLL), fast_load=True)
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.rows = sorted(struct.iter_unpack('<III', self.bytes(directory.VirtualAddress, directory.Size)))
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def bytes(self, r, size):
        data = self.pe.get_data(r, size)
        if len(data) != size:
            raise ValueError(f'short PE read {r:#x}')
        return data

    def bounds(self, r):
        idx = bisect.bisect_right(self.rows, (r, 2**32, 2**32)) - 1
        a, e, _ = self.rows[idx]
        return (a, e) if idx >= 0 and a <= r < e else None

    def block(self, a, end):
        result = [self.record(i) for i in self.md.disasm(self.bytes(a, end-a), a)]
        if sum(len(bytes.fromhex(x['bytes'])) for x in result) != end-a:
            raise ValueError(f'incomplete block {a:#x}')
        return result

    @staticmethod
    def record(i):
        return dict(rva=hex(i.address), bytes=i.bytes.hex(), asm=(i.mnemonic+' '+i.op_str).strip())

    def one(self, r):
        return next(self.md.disasm(self.bytes(r, 15), r, count=1))

    def data(self, r, n):
        sec = self.pe.get_section_by_rva(r)
        return dict(rva=hex(r), section=sec.Name.rstrip(b'\x00').decode(), bytes=self.bytes(r,n).hex())

    def rip(self, r):
        ins = self.one(r)
        mem = next(x.mem for x in ins.operands if x.type == X86_OP_MEM and x.mem.base == X86_REG_RIP)
        return r + ins.size + mem.disp


BLOCKS = {
    'candidate': (0x126d360,0x126d661), 'position_mask': (0x4c1a150,0x4c1a196),
    'caller_A': (0x3c202d1,0x3c202f8), 'positive_A': (0x3c201d0,0x3c201e8),
    'caller_B': (0x3c20882,0x3c208bd), 'position_noise': (0x477a7f3,0x477a901+3),
    'position_result': (0x477a9b3,0x477a9d1), 'position_noise_alt': (0x477eb46,0x477eb4e),
    'xy_distance': (0x1b6640,0x1b66c5), 'direction': (0x492d09b,0x492d197),
    'goalkeeper_raw_sum': (0x1daadac,0x1daae26), 'goalkeeper_flag': (0x1daaffa,0x1dab022),
    'legacy_gk_predicate': (0x285b4c3,0x285b55d), 'hot_clamp': (0x48667bc,0x48667e1),
    'hot_threshold': (0x4885672,0x48856b1), 'key_consumer': (0x348b31,0x348b63),
    'pass_event_call': (0x457b7bd,0x457b7e4), 'routine_add': (0x323d86b,0x323d880),
    'shot_key': (0x42fdcfa,0x42fdd12), 'height_index': (0x14f2863,0x14f2872),
}
HOOKS = {
    'pass': [(0x457b7d6,'传球解说事件调用；关联时钟、事件 ID、传接球员、原始目标与终点'),(0x477a9cb,'坐标扰动结果写回；配对动作类型、目标、初速度')],
    'shoot_gk': [(0x1dab001,'八字段聚合阈值；识别调用对象与返回标志'),(0x477a89c,'采样处的随机步；以射门事件筛选并复核状态前后值'),(0x7da3eb,'接球动作描述注册；仅用于解码')],
    'dribble': [(0x4268b17,'Dribble 文本分支；查上游动作编码并配对持球变化'),(0x48667ca,'记录比较两端、参与对象、前后持球方，检验是否同一事件')],
    'tackle_interception': [(0x4bfbe3f,'tackle_completion 字段名'),(0x4bfbe6d,'interceptions 字段名；仅定位统计层'),(0x477a89c,'独立记录本回合 RNG、夺球、裁判哨与后续持球方以检验关联')],
    'aerial': [(0x47e32ee,'栈上临时量对照'),(0x7da461,'HEADER 动作描述；供事件解码'),(0x492d152,'记录双方坐标与比赛对象，须同时证明数据库身高到比赛对象的数据流')],
    'set_piece': [(0x323d87b,'套路添加器调用，采集 kind/index 与接应者'),(0x126d5d4,'候选整数分返回'),(0x3c20898,'正分门控；配对实际主罚者、站位、第一触球及结果')],
}
STRINGS = {0xa1572a:'simatch::COMMENTARY_EVENT_HANDLER::add_pass_match_event',0x2861d55:'PRESS_CONFERENCE_QUESTION',0x7da3eb:'GK_SAVE_CATCH',0x7da1a5:'GK_SAVE_PARRY',0x7da461:'HEADER',0x4268b17:'Dribble',0x4bfbe3f:'tackle_completion',0x4bfbe6d:'interceptions',0x4bfbf14:'dribbles',0x42fdcfa:'was_shot_a_goal'}
FLOATS = {0x477a82f:3,0x477a843:-100,0x477a854:100,0x477a8be:100,0x477a8d1:10,0x477a9b3:-2,0x477a9bb:2,0x4885687:15,0x49796d7:6,0x3c201b0:19,0x3c201b9:320,0x3c201c2:1,0x3c2073a:19,0x3c20743:320,0x3c2074c:1,0x492d0d9:0.5,0x492d10a:999999,0x492d152:0.1,0x492d1d9:0.01,0x492d1e9:1}


def hotpaths(im, cap):
    hot = cap['active_only_hot_rvas']
    limits = [im.bounds(int(h['rva'],16)) for h in hot]
    starts = {pair[0] for pair in limits if pair}
    decoded, edges = {}, []
    for a,e in sorted(set(p for p in limits if p)):
        decoded[a] = set()
        for r,n,op,arg in im.md.disasm_lite(im.bytes(a,e-a),a):
            decoded[a].add(r)
            if op=='call' and arg.startswith('0x') and int(arg,16) in starts:
                edges.append(dict(caller=hex(a), target=arg, **im.record(im.one(r))))
    rows=[]
    for h,pair in zip(hot,limits):
        r=int(h['rva'],16)
        rows.append(dict(**h, instruction=im.record(im.one(r)), runtime_range=[hex(x) for x in pair] if pair else None, aligned_from_begin=r in decoded[pair[0]] if pair else None, in_band=0x4700000<=r<0x4980000))
    return rows, edges


def height_scan(im):
    lo, hi = 0x4700000,0x4980000
    raw=im.bytes(lo,hi-lo)
    matches={lo+m.start() for m in re.finditer(re.escape(struct.pack('<I',558)),raw)}
    result=[]
    # Leaf 0x4707240 has no unwind row. Its direct caller establishes the entry.
    caller = im.one(0x470721b)
    assert caller.mnemonic == 'call' and caller.operands[0].imm == 0x4707240
    ranges = {im.bounds(r) or (0x4707240, 0x4707560) for r in matches}
    for a,e in sorted(ranges):
        nearby=sorted(r for r in matches if a<=r<e)
        for r,n,op,arg in im.md.disasm_lite(im.bytes(a,e-a),a):
            if any(r<=x and x+4<=r+n for x in nearby):
                i=im.one(r)
                result.append(dict(**im.record(i),disp_22e=any(x.type==X86_OP_MEM and x.mem.disp==558 for x in i.operands)))
    assert len(result)==len(matches)
    return result


def attribute_names(im):
    reference = load(LEGACY/'t21b_attr_space/out/attr_space_full.json')
    result = {}
    last_string = None
    for r,k,op,arg in im.md.disasm_lite(im.bytes(0x35e12c0,0x1330),0x35e12c0):
        if op == 'lea' and arg.startswith('rdx, [rip'):
            last_string = r
        if op != 'mov' or not arg.startswith('bpl, 0x'):
            continue
        index = int(arg.split(', ')[1],16)
        key = f'0x{index:02X}'
        name = reference['attributes'][key]
        assert r == int(reference['verification']['known_attribute_instruction_sites'][key],16)
        address = im.rip(last_string)
        assert im.bytes(address,len(name)+1) == name.encode()+b'\0'
        result[name] = dict(id=hex(index), player_layout_offset=hex(0x150+index), name_load=im.record(im.one(last_string)), id_instruction=im.record(im.one(r)), name_data=im.data(address,len(name)+1))
    assert len(result) == 51
    return result


def catalog(im):
    cap=load(CAP/'rip_active_vs_idle_diff.json')
    rows,edges=hotpaths(im,cap)
    floats=[]
    for r,value in FLOATS.items():
        ref=im.rip(r)
        assert im.bytes(ref,4)==struct.pack('<f',value), (hex(r),hex(ref),value)
        floats.append(dict(use=im.record(im.one(r)),value=struct.unpack('<f',im.bytes(ref,4))[0],**im.data(ref,4)))
    strings=[]
    for r,s in STRINGS.items():
        t=im.rip(r)
        assert im.bytes(t,len(s)+1)==s.encode()+b'\0'
        strings.append(dict(use=im.record(im.one(r)),text=s,**im.data(t,len(s)+1)))
    tables={}
    for title,src,count in [('candidate',0x126d41c,5),('geometry',0x492d0ad,10)]:
        base=im.rip(src)
        tables[title]=dict(**im.data(base,count*4),use=im.record(im.one(src)),targets=[hex(base+i) for i in struct.unpack('<'+'i'*count,im.bytes(base,4*count))])
    base=im.rip(0x4c1a161)
    assert tuple(model.POSITION_BITS)==struct.unpack('<15I',im.bytes(base,60))
    tables['position_bits']=im.data(base,60)
    tables['abs_mask']=im.data(im.rip(0x477a828),16)
    assert bytes.fromhex(tables['abs_mask']['bytes'])==struct.pack('<4I',*([0x7fffffff]*4))
    # Read the complete object locator, RTTI name and actual virtual slot of each routine.
    old=load(LEGACY/'t32_setpiece_routine_ai/out/setpiece_routine_ai_catalog.json')['routines']
    routines={}
    imagebase=im.pe.OPTIONAL_HEADER.ImageBase
    for name,hint in old.items():
        if hint['is_abstract_base']:
            continue
        v=int(hint['vtable_rva'],16)
        col=struct.unpack('<Q',im.bytes(v-8,8))[0]-imagebase
        sig,_,_,td,_,self_rva=struct.unpack('<6I',im.bytes(col,24))
        assert sig==1 and self_rva==col
        typename=im.bytes(td+16,len(hint['rtti_class'])+1)
        assert typename==hint['rtti_class'].encode()+b'\0'
        slot=struct.unpack('<Q',im.bytes(v+48,8))[0]-imagebase
        code=im.bytes(slot,3)
        assert code==b'\x31\xc0\xc3' or code[0]==176 and code[2]==195
        routines[name]=dict(id=0 if code[0]==49 else code[1],type_name=im.data(td+16,len(typename)),slot6=im.data(v+48,8),code=im.data(slot,3))
    assert sorted(x['id'] for x in routines.values())==list(range(10))
    anchors=[0x492d060,0x348b00,0x35d890,0x1b6640,0x126d360,0x2858270,0x2867960,0x287d990,0x1daa810,0x323d6d0,0x8a910,0x17c050,0xa15510]
    xrefs={0x48c8959:0x492d060,0x492cff1:0x492d060,0x4993316:0x492d060,0x3c202e2:0x126d360,0x3c20893:0x126d360,0x285b428:0x287d990,0x285e7d1:0x2867960,0x323d87b:0x8a910,0x457b7d6:0xa15510}
    for r,t in xrefs.items():
        i=im.one(r)
        assert i.mnemonic=='call' and i.operands[0].imm==t
    return dict(build=26797085,sha256=PIN,imagebase=hex(imagebase),attribute_dictionary=attribute_names(im),hot=rows,hot_direct_edges=edges,anchors={hex(r):dict(entry=im.record(im.one(r)),unwind_bounds=list(map(hex,im.bounds(r))) if im.bounds(r) else None) for r in anchors},blocks={k:im.block(*v) for k,v in BLOCKS.items()},floats=floats,tables=tables,strings=strings,routine_types=routines,call_sites=[im.record(im.one(r)) for r in xrefs],height_disp_scan=height_scan(im),old_play_boundary=im.record(im.one(0x35e640)),match_player_slot1=im.data(0x4f9fd10,8),hooks={k:[dict(**im.record(im.one(r)),purpose=s) for r,s in v] for k,v in HOOKS.items()})


def captures():
    c=load(CAP/'rip_active_vs_idle_diff.json'); g=load(CAP/'rip_gentle_active.json')
    bp=load(CAP/'breakpoint_traces_live.json'); later=load(CAP/'live_breakpoints_passb.json')
    hot=c['active_only_hot_rvas']; hs={x['rva'] for x in hot}; gs={x['rva'] for x in g['top']}
    assert len(hs)==22 and all(x['active_hits']==67 and x['idle_hits']==0 for x in hot)
    assert sum(0x4700000<=int(r,16)<0x4980000 for r in hs)==19
    assert not hs & gs and bp['total_debug_events']==0 and all('bp_err' in v for v in bp['hits']['match_xg_0x348B00']) and later['match_xg_0x348B00']==[]
    stats={}
    for name,folder in [('wave1',ROOT/'captures/wave1/live_snapshot')]+[(k,CAP/('clean_snap_'+k)) for k in ['t0','t1','t30']]:
        rows=load(folder/'players_sample.json'); raw=(folder/'players_sample.bin').read_bytes(); heights=[]
        for r in rows:
            off,size=r['bin_offset'],r['bin_size']; assert off>=0 and size>=560 and off+size<=len(raw)
            heights.append(struct.unpack_from('<H',raw,off+558)[0])
        stats[name]=dict(records=len(rows),unique_pointers=len({r['ptr'] for r in rows}),min=min(heights),max=max(heights),histogram=dict(sorted(Counter(heights).items())))
    return dict(active={k:v for k,v in c['active'].items() if k!='top'},idle={k:v for k,v in c['idle'].items() if k!='top'},hot_count=len(hs),in_band=19,gentle={k:v for k,v in g.items() if k!='top'},gentle_hot_overlap=sorted(hs & gs),bp_events=bp['total_debug_events'],xg_errors=bp['hits']['match_xg_0x348B00'],passb_xg=later['match_xg_0x348B00'],snapshot_height=stats,source_sha256={x:digest(CAP/x) for x in ['rip_active_vs_idle_diff.json','rip_gentle_active.json','breakpoint_traces_live.json','live_breakpoints_passb.json']})


def tests():
    # Literal bit operations independently exercise the two compiler division idioms.
    for byte in range(256):
        val=model.s8(byte); n=val*0x6667+0xccce
        assert model.rating20(byte,True)==min(20,max(1,(n>>17)+int(n<0)))
        t=val*0x67; divided=model.s8(((t&0xffff)>>15)+((t&0xffffffff)>>9))
        obj=bytearray(0x280);obj[0x176]=byte
        assert model.candidate_score(6,obj,0,0)==divided
    obj=bytearray(0x280);obj[0x17d]=15
    assert model.candidate_score(9,obj,0,0)==20
    assert model.candidate_score(9,obj,0,0,True)==220
    obj[0x17d]=14
    assert model.candidate_score(9,obj,0,0)==struct.unpack('<i',bytes.fromhex('51bdf0ff'))[0]
    for i,bit in enumerate(model.POSITION_BITS):
        obj=bytearray(0x280);obj[0x150+i]=18
        assert model.position_mask(obj,18)==(0 if i==1 else bit)
    assert model.position_noise(1,1,17,1)==(0,17)
    assert model.position_noise(1,0,0,7)==(model.f32(-0.3),7)
    assert model.candidate_weight(320)==20 and model.candidate_weight(-1)==0
    assert model.add_xy_distance(4,(3,4,999),(0,0,-999))==9
    assert model.direction_prefix((0,0,1),(0,0,0)) is None
    assert model.direction_prefix((3,0,4),(0,0,0))==(model.f32(.6),0.0,model.f32(.8))
    return dict(all_byte_encodings=256,position_slots=15,kind='software arithmetic and boundary tests')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--catalog',action='store_true');args=parser.parse_args()
    result=dict(evidence_checks_pass=False,action_formulas_closed=False,native_match_event_pairs=0,native_outcome_accuracy=None)
    try:
        if not __debug__: raise ValueError('run without -O')
        assert digest(DLL)==PIN
        im=Image(); expected=catalog(im)
        assert expected['tables']['candidate']['targets']==list(map(hex,[0x126d42c,0x126d579,0x126d569,0x126d571,0x126d45e]))
        assert struct.unpack('<Q',im.bytes(0x4f9fd10,8))[0]-im.pe.OPTIONAL_HEADER.ImageBase==0x1b6640
        assert im.one(0x35e640).size==7
        assert [x['rva'] for x in expected['height_disp_scan'] if x['disp_22e']]==['0x47e32ee','0x47e3a5e']
        result['captures']=captures();result['reimplementation']=tests()
        if args.catalog: save(CAT,expected)
        assert load(CAT)==expected,'catalog differs from freshly decoded DLL and captures'
        old=load(LEGACY/'t37_match_duels_math/out/verify_result.json')['summary']
        result.update(evidence_checks_pass=True,dll_sha256=PIN,catalog_sha256=digest(CAT),reimpl_sha256=digest(OUT/'reimpl_match_duels_v2.py'),legacy_t37=old,hot_edges=len(expected['hot_direct_edges']),float_use_sites=len(expected['floats']),height_scan_occurrences=len(expected['height_disp_scan']),domains={k:'待后续定向Hook' for k in HOOKS})
    except Exception as exc:
        result['error']=repr(exc);save(VER,result);raise
    save(VER,result);print(json.dumps({k:result[k] for k in ['evidence_checks_pass','action_formulas_closed','native_match_event_pairs','hot_edges','float_use_sites']},ensure_ascii=False))


if __name__=='__main__': main()
