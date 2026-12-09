"""Verify static evidence against the installed PE files and exercise reconstructed branches."""
import hashlib
import json
import struct
import sys
from pathlib import Path

from capstone.x86 import X86_OP_MEM, X86_REG_RIP
from probe import FILES, OUT, ROOT, Image
import reimpl_intl_fifa as fm


SITES = {
    '24': {
        'ranking': {0x53f583a:'0x13db89', 0x53f57a7:'al, 6', 0x53f5d59:'mulss', 0x53f5c48:'0x4152', 0x53f5c71:'0x557ea80',0x53f5d65:'divss',0x53f5dab:'subss',0x53f5daf:'mulss',0x53f5db4:'addss',0x53f5db8:'cvttss2si',0x53f5dbf:'cmovbe',0x53f5dde:'[r12 + 0x232], ax',0x53f5f38:'[rdx + 0x232], cx'},
        'allegiance': {0x29c8a73:'0x80',0x487105f:'0x26f5bc0',0x4871072:'0x219c8f0',0x4871132:'0xd6',0x487113a:'0xfa',0x4871155:'setge',0x26f5c68:'0x2d0',0x219f820:'0x25b',0x219f827:'0x53',0x219f82c:'0x59',0x26f5c99:'0x52',0x26f5ca4:'0x58',0x26f5cac:'0x5b',0x21a51a7:'0xa'},
        'squad': {0x1d2c6c0:'0x6d787373',0x1d2c724:'[rcx + 0xa8], al',0x4c3f692:'0x470',0x2713b9d:'0x60',0x4dded99:'0x19c8f60',0x19c9029:'0xf',0x19c90d6:'0xf',0x4de07a6:'0x147b',0x4de07ec:'0x51eb851f',0x4de0878:'0x44',0x4de089c:'idiv'},
        'draw': {0x493c71d:'0x646565735f657375',0x493c739:'0x725f616669665f65',0x493c747:'0x2c73676e696b6e61'}},
    '27': {
        'ranking': {0x2be9dbe:'0xb9',0x2bea0ac:'al, 8',0x2bea20e:'0x13db89',0x2bea505:'0x12ec340',0x2bea517:'0x4152',0x2bea559:'0x4c35430',0x2bea570:'divss',0x2bea63d:'0x2beaa50',0x2bea70b:'subss',0x2bea710:'mulss',0x2bea715:'addss',0x2bea719:'cvttss2si',0x2bea71d:'cwde',0x2bea72a:'cmpltss',0x2bea746:'[r12 + 0x274], xmm0',0x2bea952:'[r15 + 0x274], xmm0'},
        'allegiance': {0x30f3958:'0x1c64ae0',0x30f396b:'0x1677ca0',0x30f3a2f:'0xda',0x30f3a37:'0xfa',0x30f3a52:'setge',0x1c64b76:'0xb9',0x1c64b99:'0x280',0x1c64c4d:'0x2f0',0x167ada0:'0x26e',0x167ada7:'0x53',0x167adac:'0x59',0x16802b0:'0xa',0x1c64cf6:'0x52',0x1c64d01:'0x58',0x1c64d09:'0x5b',0x191501e:'0x58'},
        'squad': {0x12e7010:'0x6d787373',0x12e7021:'0x17',0x12e726f:'0x40',0x233ee29:'0x399f490',0x39a061c:'0x480',0x39a0684:'cvttss2si',0x39a3218:'0x39a58b0',0x1c7e882:'0x40',0x3140936:'0x472fa10',0x314094f:'imul',0x472faac:'0xf',0x472fb5a:'0xf',0x1667814:'0x258',0x167f1e4:'0x25c',0x167f224:'0x25a',0x3142983:'0x147b',0x31429c6:'0x51eb851f',0x3142a44:'0x44',0x3142a61:'idiv'},
        'draw': {0x46c8133:'0x568',0x46c813e:'0x7fff',0x46c8143:'cmovle',0x46c80ed:'[rdi], r13w',0x46c82a2:'cmp',0x46c82de:'movsx',0x46c85f1:'xor'}}}


def main():
    if sys.version_info[:2] != (3, 14):
        raise SystemExit('Use py -3.14')
    checks, binaries, examples = [], {}, []

    def check(name, ok, detail=None):
        checks.append({'name':name, 'pass':bool(ok), 'detail':detail})

    def sample(name, result, expected):
        examples.append({'case':name,'observed':result,'expected':expected,'pass':result == expected})

    for version in ('24','27'):
        im = Image(version)
        _, a, o, n = im.text
        binaries[version] = {'file':str(FILES[version].relative_to(ROOT)), 'file_bytes':FILES[version].stat().st_size,
                             'code_section':im.text[0].decode(), 'code_rva':hex(a), 'code_bytes':n,
                             'code_section_sha256':hashlib.sha256(memoryview(im.raw)[o:o+n]).hexdigest()}
        for group, sites in SITES[version].items():
            evidence = {}
            for addr, needle in sites.items():
                ins = next(im.dis(addr, addr+15))
                evidence[hex(addr)] = ins.mnemonic + ' ' + ins.op_str
            check(f'FM{version} {group} instructions', all(s in evidence[hex(p)] for p,s in sites.items()), evidence)

        def rip(addr):
            ins = next(im.dis(addr,addr+15))
            return ins.address + ins.size + next(op.mem.disp for op in ins.operands if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP)

        old = version == '24'
        refs = ({0x53f586e:(6,6,5,6),0x53f5904:(4,4,3.5,4),0x53f5d85:(1,.75),0x53f5c61:(600,),0x53f5d59:(10,),0x4871145:(8,)} if old else
                {0x2bea242:(60,60,50,60),0x2bea2b4:(40,40,35,40),0x2beab85:(1,.75),0x2bea529:(600,),0x2bea534:(400,),0x2bea4b6:(100,),0x30f3a42:(8,),0x2beac3f:tuple(fm.f32(x) for row in fm.WOMEN_TABLE for x in row)})
        for addr, expected in refs.items():
            actual = struct.unpack('<'+'f'*len(expected),im.data(rip(addr),4*len(expected)))
            check(f'FM{version} float table from {addr:x}', actual == expected, {'rva':hex(rip(addr)), 'values':actual})
        table = rip(0x1d74cf1 if old else 0x12ec351)
        yes, no = (0x1d74d01,0x1d74d02) if old else (0x12ec361,0x12ec362)
        targets = [table + x for x in struct.unpack('<117i',im.data(table,468))]
        accepted = {i+6 for i,t in enumerate(targets) if t == yes}
        check(f'FM{version} competition-type jump table', set(targets)=={yes,no} and accepted==fm.PROTECTED_TYPES, sorted(accepted))
        name_rva = int.from_bytes(im.data(rip(0x557ea80 if old else 0x4c35430),8),'little')
        check(f'FM{version} power import', im.data(name_rva+2,5)==b'powf\0',hex(name_rva))
        vtables = [(0x5a82aa8,0x80,0x4870f60),(0x5a4e958,0x2d0,0x219f820),(0x5a4e958,0x470,0x2713ae0),(0x5ac9158,0x60,0x4ddec00)] if old else [(0x5204098,0x98,0x30f3810),(0x4e893d8,0x2f0,0x167ada0),(0x4e893d8,0x480,0x1c7e7c0),(0x4e12ab8,0x40,0x31407a0)]
        for vt,slot,target in vtables:
            check(f'FM{version} virtual dispatch {vt:x}+{slot:x}', int.from_bytes(im.data(vt+slot,8),'little')==im.base+target,hex(target))
        match = 0x475538e if old else 0x23f0bcf
        check(f'FM{version} national-squad fixture diagnostic',im.data(rip(match),34).startswith(b'NATIONAL_TEAMS::pick_national_squad'[:34]), hex(rip(match)))
        im.raw.close()
        im.file.close()
        for name,home,away,weight,w,guard,expect in [('draw',1500,1500,25,(.5,.5),False,(1500,1500)),('win',1500,1500,25,(1,0),False,(1512,1487)),('shootout',1500,1500,50,(.75,.5),False,(1512,1500)),('underdog draw',1700,1400,25,(.5,.5),False,(1693,1406)),('protected draw',1700,1400,25,(.5,.5),True,(1700,1406)),('zero floor',0,0,25,(0,1),False,(0,12)),('signed overflow',32767,32767,10,(1,0),False,(0,32762))]:
            sample(f'FM{version} {name}',fm.ranking_pair(version,home,away,weight,w,protect=guard),expect)
        for stage,w in [(16,50),(17,60),(18,60),(19,50),(20,60),(21,50)]:
            sample(f'FM{version} cup stage {stage}',fm.mens_importance(version,0,0,0x13db89,stage=stage),w)
        sample(f'FM{version} window input 7',fm.mens_importance(version,7,7),5 if old else 10)
        sample(f'FM{version} position scoring',fm.selection_score(version,101,True,3,1,True),20 if old else 10)
    for codes,w in [((10,3),.75),((3,10),.5),((10,1),1),((1,10),0),((9,9),.5)]:
        sample(f'result {codes}',fm.mens_result(*codes),w)
    sample('women home adjustment',fm.ranking_pair('27',1500,1500,25,(1,0),women=True,home_flag=True),(1508,1491))
    sample('women win 2:0',fm.womens_result(1,2,0),fm.f32(1-fm.f32(.08)))
    sample('women lose 0:2',fm.womens_result(10,0,2),fm.f32(.08))
    sample('women top ten',fm.womens_importance(rank_a=10,rank_b=10),30)
    sample('women outside top ten',fm.womens_importance(rank_a=10,rank_b=11),15)
    sample('mask without stage',fm.loss_protection(11,0x4152),False)
    sample('type and stage',fm.loss_protection(10,2),True)
    sample('type without stage',fm.loss_protection(10,1),False)
    sample('willing at equality',fm.willing_tail(10,10,8,249),True)
    sample('willing one below',fm.willing_tail(9,10,8,249),False)
    sample('same nation blocked codes',[s for s in range(256) if not fm.same_nation_status_allowed(s)],[82,86,88,90,91])
    sample('different nation blockers',[s for s in range(256) if fm.other_nation_status_blocks(s)],[83,89])
    for x,expected in [((9000,7000,200),206),((10000,10000,0),255),((0,0,0),1)]:
        sample(f'physical {x}',fm.physical_component27(*x),expected)
    for case, result, expected in [('position at threshold',fm.position_mask([15,20,15]+[14]*12),9),('position below',fm.position_mask([14]*15),0),('default size',fm.max_squad27(),23),('configured size',fm.max_squad27(26),26),('unknown rank',fm.stored_rank_key27(-1),32767),('positive rank',fm.stored_rank_key27(9),9)]:
        sample(case,result,expected)
    check('controlled arithmetic',all(s['pass'] for s in examples),len(examples))
    outputs = ['REPORT.md','probe.py','reimpl_intl_fifa.py','verify_w5_26.py','rank24.asm','rank27.asm','candidate24.asm','candidate27.asm']
    sizes = {f:(OUT/f).stat().st_size if (OUT/f).is_file() else 0 for f in outputs}
    artifacts = all(0<s<200000 for s in sizes.values())
    check('required sources, report and disassemblies present',artifacts,sizes)
    data = {'all_pass':all(c['pass'] for c in checks),'artifact_verification_pass':artifacts,'exact_engine_closed':False,
            'samples':{'synthetic_count':len(examples),'matched_game_events':0,'cases':examples},'checks':checks,
            'scope':{'static':'decoded branches and arithmetic only','open':['nationality acquisition and binding senior appearances / age','final invitation and response','squad and XI membership and all coefficients','named competition and round mapping beyond World Cup','continental pot allocation and ties'],'python':sys.version.split()[0]},'binary':binaries}
    path = OUT/'verification.json'
    encoded = json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if len(encoded.encode())>=200000:
        raise ValueError('verification output too large')
    temp = path.with_suffix('.tmp')
    temp.write_text(encoded,encoding='utf-8'); temp.replace(path)
    reread = json.loads(path.read_text(encoding='utf-8'))
    failed = [c['name'] for c in checks if not c['pass']]
    print({'all_pass':reread['all_pass'],'checks':len(checks),'samples':len(examples),'bytes':path.stat().st_size,'failed':failed})
    return int(bool(failed))


if __name__=='__main__':
    sys.exit(main())
