"""Validate W5-02 against the original DLL and capture. Run with py -3.14."""
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
from inspect_bridge import DLL, HERE, ROOT, PEImage, Cs, CS_ARCH_X86, CS_MODE_64
from reimpl_tactics_me_bridge import change_header, project_team_change, instruction_difference, changed_positions, named_five_band, registry_lookup


def verify():
    p = PEImage(str(DLL))
    checks = {}
    samples = {}
    ins = {}
    def check(name, value):
        checks[name] = bool(value)
    def code(addr, mnem, operand):
        got = next(Cs(CS_ARCH_X86, CS_MODE_64).disasm(p.read(addr, 15), addr))
        ins[hex(addr)] = [got.bytes.hex(), got.mnemonic, got.op_str]
        check('ins_' + hex(addr), got.mnemonic == mnem and operand in got.op_str)
    with DLL.open('rb') as f:
        sha = hashlib.file_digest(f, 'sha256').hexdigest()
    binary = dict(file='bin/game_plugin.dll', size=DLL.stat().st_size, image_base=hex(p.base), sha256=sha)
    check('python314', sys.version_info[:2] == (3,14))
    check('baseline', binary['size'] == 406938072 and p.base == 0x180000000 and sha == '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee')
    for addr, op, arg in [
        (0x2af2a70,'mov','rip + 0x2d7cec9'), (0x2af2a77,'add','rax, 0x50'),(0x2af2ab6,'call','0x42cf450'), (0x2af2e22,'call','0x2af18c0'), (0x2af1936,'call','0x1bb5620'), (0x2af194f,'mov','0x15380'), (0x2af1957,'mov','0x630'), (0x2af1d6b,'movdqu','0x2850'), (0x2af1e1e,'mov','0xd00'), (0x2af1e61,'movdqu','[r15 + 0x10]'), (0x2af1eb8,'mov','[r15 + 0x34]'), (0x2af1ed1,'mov','[rdx], r15'), (0x42f638b,'call','0x270ba80'), (0x270baa9,'movups','0x2850'), (0x270ba9f,'mov','0x2860'),(0x270baef,'lock inc','[rbx - 4]'), (0x270baf3,'mov','[rdi], rbx'),(0x270bafa,'mov','0x2874'),(0x270bb04,'mov','0x2870'), (0x42f8b49,'call','0x1028a40'), (0x42f50a9,'call','0x72b20'), (0x42f5b1c,'call','0x72b20'), (0x72c37,'call','0x492ed70'), (0x4c03dfb,'call','0x4c040c0'), (0x4c03e0f,'call','0x42dff70'), (0x4c03e2a,'call','[rax + 0x10]'), (0x4c03e5d,'mov','[rdx], rax'),(0x2707ee3,'cmp','rcx, 0x54'),(0x2707efe,'bt','rdx, rcx'), (0x4970419,'movzx','[rax + 1]'),(0x4970425,'je','0x4972876'), (0x4972891,'mulss','rip'), (0x4973061,'mulss','rip'), (0xf3850f,'imul','0x58'),(0xf38513,'cmp','[rbx + r9]')]:
        code(addr, op, arg)
    def rtti(vt):
        col = p.u64(vt-8)-p.base
        assert p.u32(col)==1 and p.u32(col+20)==col
        return p.read(p.u32(col+12)+16, 128).split(b'\0')[0].decode('ascii')
    types = [(1,0x520fb78,'PLAYER_TACTICS_CREATOR_POSITION_CHANGE',0x42f4f90,0x42e021b),(4,0x520ff38,'SUBSTITUTION_TACTIC_CHANGE',0x42f72a0,0x42e026d),(5,0x5210268,'TACTIC_ROLES_CHANGE',0x42f8a40,0x42e0170),(13,0x520fc98,'TEAM_TACTIC_CREATOR_CHANGE',0x42f62a0,0x42e013a),(24,0x520fae8,'IP_TO_OOP_MAPPING_CHANGE',0x42f4b00,0x42e00be),(25,0x520fc08,'TACTICS_CREATOR_OOP_POSITION_CHANGE',0x42f59f0,0x42e0362)]
    for k,vt,name,proc,arm in types:
        table=0x520efe4
        check('change_type_'+str(k),rtti(vt)=='.?AV'+name+'@simatch@@' and p.u64(vt+24)==p.base+proc and table+struct.unpack('<i',p.read(table+(k-1)*4,4))[0]==arm)
    check('symbol_manager', rtti(0x4c582f8)=='.?AVSYMBOL_MANAGER@sicore@@')
    check('manager_type', rtti(0x50369f8)=='.?AVTACTICS_MANAGER@@')
    check('weak_foot_owner',all((p.func_at(a).begin,p.func_at(a).end)==(0x496f840,0x497c723) for a in (0x4970419,0x49704b3,0x4972891,0x4973061,0x497307a)))
    check('quarter_f32',p.read(0x4ca58e0,4)==bytes.fromhex('0000803e') and all(a+8+struct.unpack('<i',p.read(a+4,4))[0]==0x4ca58e0 for a in (0x4972891,0x4973061)))
    cap=ROOT/'captures/wave1'
    raw=(cap/'role_registry_raw.bin').read_bytes()
    live=json.loads((cap/'role_registry_live.json').read_text())
    rows=list(struct.iter_unpack('<11Q',raw))
    errors=[]; tags=Counter(); nonzero_links=0; lengths=Counter()
    for row,rec in zip(rows,live['records'],strict=True):
        check('row_'+str(rec['index']),list(row)==[int(v,16) for v in rec['u64']])
        for slot in range(1,11):
            errors.append(abs(registry_lookup(raw,row[0],slot)-int(rec['u64'][slot],16)))
            body=bytes.fromhex(rec['derefs_64b'][f'+0x{slot*8:x}'])
            tags[body[12:16].hex()]+=1; lengths[len(body)]+=1
            nonzero_links+=bool(int.from_bytes(body[16:24],'little'))
    samples.update(registry_rows=len(rows), unique_qwords=len(set(x for row in rows for x in row)), child_lookup_abs_errors=dict(Counter(errors)), child_window_bytes=dict(lengths),child_tag_bytes=dict(tags),child_nonzero_qword_0x10=nonzero_links)
    check('registry',len(rows)==19 and samples['unique_qwords']==209 and errors==[0]*190 and tags=={'4c4c554e':190})
    expected=[v for v in range(5) for _ in range(4)]
    check('five_band',list(map(named_five_band,range(1,21)))==expected)
    for a,off,name,ref in [(0x380f2af,0x18dc,b'ip_passing_directness_id',0x380f327),(0x380f3a8,0x18da,b'ip_team_width_id',0x380f415),(0x380f58f,0x18d7,b'oop_line_of_engagement_id',0x380f607),(0x380f777,0x18d8,b'oop_backline_depth',0x380f7e5),(0x380f96e,0x18d6,b'oop_pressing_intensity',0x380f9dc)]:
        code(a,'movzx',hex(off)); target=ref+7+struct.unpack('<i',p.read(ref+3,4))[0]; check(name.decode(),p.read(target,len(name)+1)==name+b'\0')
    msg=bytes.fromhex('0d785634120104'); check('wire_header',change_header(msg)=={13:13,8:0x12345678,14:1,12:4})
    event=bytearray(range(56)); event[13]=13
    check('team_projection',project_team_change(event)==dict(zip(range(0x2850,0x2876),range(16,54))))
    errs=[]
    for i in range(128):
        mask=1<<i
        for a,b in ((0,0),(mask,0),(0,mask),(mask,mask)):
            expected_masks=(0,0) if a==b and 1<=i<=83 else (a,b)
            errs.append(int(instruction_difference(a,b)!=expected_masks))
    samples.update(mask_synthetic_errors=dict(Counter(errs)),engine_AB_pairs=0,engine_effect_errors=None,change_classes_checked=len(types))
    check('mask_cases',not any(errs)); check('slot_identity',changed_positions(bytes([255]*11),bytes(range(11)))==[] and changed_positions(bytes(range(11)),bytes([255]*10+[0]))==[(10,0)])
    for filename in ('REPORT.md','verify_w5_02.py','reimpl_tactics_me_bridge.py'):
        check(filename,(HERE/filename).stat().st_size>0)
    passed=all(checks.values())
    return dict(all_pass=passed,artifact_verification_pass=passed,exact_engine_closed=False,samples=samples,checks=checks,scope='Static producer, stream reader, event destination and named export. Archived registry. No per-instruction gameplay effect oracle.',binary=binary,instruction_evidence=ins)


if __name__=='__main__':
    result=verify(); path=HERE/'verification.json'; tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(path)
    print('PASS' if result['all_pass'] else 'FAIL', len(result['checks']), {k:v for k,v in result['checks'].items() if not v},result['samples']); print('REPORT.md', (HERE/'REPORT.md').stat().st_size, 'verification.json',path.stat().st_size); sys.exit(0 if result['all_pass'] else 1)
