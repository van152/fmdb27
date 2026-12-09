"""Verify W5-23 against both PE files and the FM24 English localisation."""
import hashlib
import json
import os
import struct
import sys
from compression import zstd
from pathlib import Path
from inspect_pe import Game, HERE, ROOT, FILES
import reimpl_scouting_recruitment as model

L3 = '[L3-静态反汇编确认]'
OPEN = '[待进一步动态验证]'


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def jump_table(g, table, index):
    return table + struct.unpack_from('<i', g.m, g.off(table) + index * 4)[0]


def labels_from_game():
    path = Path(os.environ.get('FM24_SHARED_FMF', 'D:/SteamLibrary/steamapps/common/Football Manager 2024/data/shared.fmf'))
    with path.open('rb') as f:
        header = f.read(26)
        require(header[2:6] == b'fmf.', 'FMF header')
        f.seek(struct.unpack_from('<Q', header, 9)[0])
        tail = f.read()
        toc = zstd.decompress(tail[tail.index(bytes.fromhex('28b52ffd')):])
        name = b'\x07\0\0\0english\x04\0\0\0.ltc'
        pos = toc.index(name) + len(name)
        off, size, unpacked = struct.unpack_from('<QQQ', toc, pos)
        f.seek(26 + off)
        data = zstd.decompress(f.read(size))
    require(len(data) == unpacked and data[2:6] == b'ctl.', 'English member')
    at = 8 + struct.unpack_from('<I', data, 8)[0]
    count = struct.unpack_from('<I', data, at)[0]
    labels = {}
    for key, offset in struct.iter_unpack('<II', data[at+4:at+4+8*count]):
        if 0x100770eb <= key <= 0x100770f6:
            p = 9 + (offset & 0x7fffffff)
            n = struct.unpack_from('<I', data, p)[0]
            labels[key & 0xffffff] = data[p+4:p+4+n].decode()
    require(len(labels) == 12, 'twelve distinct localisation keys')
    return labels, dict(path=str(path), member='languages/english.ltc', sha256=hashlib.sha256(data).hexdigest())


def replay_band(ops, score):
    result = None
    for ins in ops:
        op, args = ins.mnemonic, ins.op_str.split(', ')
        if op == 'mov':
            result = int(args[1], 0)
        elif op == 'cmp':
            diff = score - int(args[1], 0)
        elif op == 'jg':
            require(int(args[0], 0) == ops[-1].address + ops[-1].size, 'band jump target')
            if diff > 0:
                break
        elif op == 'cmovl':
            if diff < 0:
                result = 0
        else:
            require(op == 'xor' and args == ['ecx', 'ecx'], 'unexpected band instruction')
    return result


def verify():
    require(sys.version_info[:2] == (3, 14), 'requires Python 3.14')
    labels, language = labels_from_game()
    checks, binary, evidence, samples = {}, {}, {}, {}
    def check(name, ok):
        checks[name] = bool(ok)
    builds = {
        '24': (23,37,0x29ce63c,0x29ce695,0x27fc4b8,0x27fc207,0x26e3294,0x26e31c0,0x26e31ca),
        '27': (33,29,0x42a8d1d,0x42a8d76,0x4f8d2a0,0x27d1642,0x4f1c42c,0x1c4edf7,0x1c4ee04)}
    sites = {'24': {0x29ce636:'call qword ptr [rbp + 0x128]',0x29ce75d:'cmp al, 0xa',0x29ce763:'or dil, cl',0x4b53086:'add al, bl',0x4b53088:'shr al, 1',0x4b52c20:'movzx esi, byte ptr [rax + 0x3c]',0x4b531f1:'movzx eax, byte ptr [rax + 0xcb]',0x4a1c636:'dec byte ptr [rdi + 8]',0x4a1c640:'call 0x4a1c860',0x4a1c64f:'jge 0x4a1c5b0',0x25ca6c2:'mov dword ptr [rax + 0x20], ecx',0x25ca6e7:'mov byte ptr [rax + 0x24], dl',0x25ca6ef:'add dl, byte ptr [rax + 0x25]',0x25ca6f8:'cmovge ecx, edx',0x25ca701:'mov byte ptr [rax + 0x25], bpl',0x368b041:'cmp eax, 0xb4',0x368b116:'idiv ebx',0x368b13f:'dec dl',0x368b149:'cmovg eax, edx',0x368afbe:'mov byte ptr [rcx + 0x24], dl',0x4a1d824:'movzx eax, byte ptr [rax + 0x3f]',0x26e31d2:'mov eax, 0x15'},
    '27': {0x42a8d16:'call qword ptr [r8 + 0xe8]',0x42a8e37:'cmp bpl, al',0x42a8e3a:'setge dil',0x3852c40:'movzx esi, byte ptr [r15 + 0x3c]',0x31bc1c8:'call 0x31bc4c0',0x31bc1d2:'cmp byte ptr [r14 + 8], al',0x31bc1ed:'call qword ptr [r10 + 0x328]',0x31bc1fa:'jne 0x31bc120',0x31bc205:'dec cl',0x31bc207:'mov byte ptr [r14 + 8], cl',0x31bc211:'jge 0x31bc120',0x3ba1976:'mov dword ptr [rax + 0x20], ecx',0x3ba199d:'mov byte ptr [rax + 0x24], dl',0x3ba19a9:'add dl, byte ptr [rax + 0x25]',0x3ba19b2:'cmovge ecx, edx',0x3ba19bc:'mov byte ptr [rax + 0x25], r8b',0x2764df8:'cmp r10d, 0xb4',0x2764ed4:'idiv r9d',0x2765008:'dec dl',0x2765012:'cmovg eax, edx',0x2765026:'mov byte ptr [rcx + 0x24], dl',0x31bd9cf:'movzx edx, byte ptr [rdx + 0x3f]',0x1c4ee20:'mov eax, 0x15',0x1859d60:'call 0x3ba1880',0x1859e1e:'call 0x3ba1880',0x185a1a8:'call 0x3ba1880'}}
    for build, (slot, service, start, end, table, dash, kt, ca, pa) in builds.items():
        g = Game(build)
        try:
            va, off, n, section = g.code
            binary[build] = dict(path=FILES[build], size=len(g.m), section=section.decode(), code_sha256=hashlib.sha256(memoryview(g.m)[off:off+n]).hexdigest())
            actual = {}
            for addr, expected in sites[build].items():
                ins = g.block(addr, addr+15)[0]
                actual[hex(addr)] = ins.mnemonic + ' ' + ins.op_str
                check(build+' '+hex(addr), actual[hex(addr)] == expected)
            entry = g.bounds(start)[0]
            check(build+' filter RTTI', any(len(s)>slot and s[slot]==entry for _,s in g.tables('PLAYER_RECOMMENDATION_FILTER_RULE')))
            service_entry = 0x4b53050 if build=='24' else 0x3852fa0
            check(build+' player service RTTI', any(len(s)>service and s[service]==service_entry for _,s in g.tables('GAME_ACTUAL_PLAYER')))
            ops = g.block(start,end)
            grades = {}
            for band in model.BANDS:
                case = jump_table(g,table,band)
                if band == 0:
                    ins = g.block(dash,dash+15)[0]
                    check(build+' dash',case<=dash<case+64 and ins.mnemonic=='mov' and ins.op_str.endswith(', 0x2d'))
                    grades[band] = '-'
                else:
                    ident = next(i for i in g.block(case,case+24) if i.mnemonic=='mov' and i.op_str.startswith('r8d, '))
                    grades[band] = labels[int(ident.op_str.split(', ')[1],0)]
            check(build+' grades and bands 0..100', all((k:=replay_band(ops,score))==model.recommendation_band(score) and grades[k]==model.recommendation_grade(score) for score in range(101)))
            for mode,target,full in [(0x62,ca,71),(0x63,pa,100)]:
                check(build+' knowledge '+hex(mode),jump_table(g,kt,mode-0x50)==target and any(i.op_str==f'ecx, {hex(full)}' for i in g.block(target,target+12)))
            evidence[build] = dict(instructions=actual,grade_table=hex(table),labels=grades)
        finally:
            g.m.close()
            g.file.close()
    samples.update(decoded_grade_scores=202, paired_live_reports=0, observed_assignment_events=0)
    rec = model.KnowledgeRecord(80,60,2025<<16)
    check('secondary signed byte overflow',model.delta_update(rec,0,1,True)==model.KnowledgeRecord(80,1,1))
    check('stale visit day boundary', model.stale_visit(rec,rec.date+179,0)==rec and model.stale_visit(rec,rec.date+180,0).level==79)
    check('cached floor',model.stale_visit(rec,rec.date+180,0,85).level==85)
    check('fog version difference',model.fog_visit(50,50,'FM27',True,True)==(50,False) and model.fog_visit(50,50,'FM24',True,True)==(49,True))
    check('filter version difference',model.filter_matches(9,4,10,'FM24') and not model.filter_matches(9,4,10,'FM27'))
    check('component fallback and mean', [model.fm24_recommendation_from_components(a,b) for a,b in [(0,0),(-1,72),(75,0),(75,80)]]==[0,72,75,77])
    check('report exists', (HERE/'REPORT.md').stat().st_size>0)
    ok = all(checks.values())
    return dict(all_pass=ok,artifact_verification_pass=ok,exact_engine_closed=False,samples=samples,checks=checks,scope={'verified':L3,'open':OPEN,'unresolved':['per-match and assignment deltas','adaptability, country and package rate multipliers','event dispatch cadence','raw report component weights','FM27 upstream score producer']},binary=binary,localisation=language,evidence=evidence,python=sys.version.split()[0])

if __name__=='__main__':
    result=verify()
    target=HERE/'verification.json'
    temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    temp.replace(target)
    saved=json.loads(target.read_text(encoding='utf-8'))
    print(f'{len(saved["checks"])} checks, {target.stat().st_size} bytes, all_pass={saved["all_pass"]}')
    if not saved['all_pass']:
        sys.exit(str([k for k,v in saved['checks'].items() if not v]))
