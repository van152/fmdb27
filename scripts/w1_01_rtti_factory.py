"""FM27 Microsoft x64 RTTI and database factory census (read-only PE)."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import defaultdict

import fm27_config as cfg
import pefile
import capstone

FACTORY = 0x1406FCAB0
POOL = 0x140817EA0
DB_LOADED = (0x1420CDBC8, 0x1420CDD35)
DB_VERSION_VAS = (0x1420CDBD8, 0x1420CDBE0)
SETTINGS_VAS = (0x1420CD4C8, 0x1420CD518, 0x1420CD550)
STRING_READER = 0x140001A00
STRING_EXISTING_BUFFER_READER = 0x140F33050
ARCHIVE_READER_SLOT = 17
OUT = cfg.SCRATCH_DIR / 'w1_01_unicorn' / 'out'


class Image:
    def __init__(self):
        self.raw = cfg.EDITOR_EXE.read_bytes()
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = [(s, self.base + s.VirtualAddress) for s in self.pe.sections]
        self.mapped = self.pe.get_memory_mapped_image()

    def code(self, va):
        return any(s.Characteristics & 0x20000000 and start <= va < start + min(s.SizeOfRawData, s.Misc_VirtualSize)
                   for s, start in self.sections)

    def data(self, va, n):
        off = va - self.base
        if not 0 <= off <= len(self.mapped) - n:
            raise ValueError(f'VA out of image: {va:#x}')
        return self.mapped[off:off+n]

    def rtti(self):
        names = {m.start()-16: m.group(1).decode('ascii') for m in
                 re.finditer(rb'\.\?AV([^@\x00]+)@db@@\x00', self.mapped)}
        cols = {}
        for m in re.finditer(rb'\x01(?=\x00\x00\x00....\x00\x00\x00\x00............)', self.mapped, re.S):
            pos = m.start()
            td, hierarchy, own = struct.unpack_from('<III', self.mapped, pos+12)
            if pos == own and td in names and 0 < hierarchy < len(self.mapped)-16:
                cols[self.base+pos] = (td, struct.unpack_from('<I', self.mapped, pos+4)[0])
        tables = defaultdict(list)
        # Scan absolute VA references; adjacent code pointers distinguish the vftable reference.
        # A sliding byte search would miss aligned pointers in overlapping runs.
        for m in re.finditer(rb'(?='+re.escape(struct.pack('<Q', self.base)[4:])+rb')(?=.)', self.mapped, re.S):
            pos = m.start()-4
            if pos < 0 or pos % 8 or pos+264 > len(self.mapped):
                continue
            col, first = struct.unpack_from('<QQ', self.mapped, pos)
            if col not in cols or not self.code(first):
                continue
            td, displacement = cols[col]
            slots = []
            for entry in struct.unpack_from('<32Q', self.mapped, pos+8):
                if not self.code(entry):
                    break
                slots.append(entry)
            tables[td].append(dict(col_va=col, vtable_va=self.base+pos+8, this_adjustment=displacement,
                                   slots=slots + [None]*(32-len(slots))))
        return [dict(class_name=name, type_descriptor_va=self.base+td, vtables=tables[td],
                     vtable_status='found' if tables[td] else 'no_validated_col_reference')
                for td,name in sorted(names.items())]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest', action='store_true', help='validate RTTI and factory coverage')
    p.parse_args(argv)
    try:
        image = Image()
        classes = image.rtti()
        result = dict(binary=cfg.EDITOR_EXE.name, sha256=hashlib.sha256(image.raw).hexdigest(),
                      image_base=image.base, classes=classes, class_count=len(classes),
                      classes_with_vtables=sum(bool(c['vtables']) for c in classes),
                      vtable_count=sum(len(c['vtables']) for c in classes))
        result.update(factory_census(image, classes))
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / 'fm27_rtti_factory.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(f"RTTI {len(classes)}; mapped factory classes {sum(t['status']=='mapped' for t in result['tables'])}")
        return int(len(classes) != 266 or not result['complete'])
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        print(exc, file=sys.stderr)
        return 2


def factory_census(image, classes):
    switch = 0x1406FCAD5
    if image.data(switch,3) != b'\x48\x8d\x0d' or image.data(switch-11,3) != b'\x83\xf9\x49':
        raise ValueError('factory switch signature mismatch')
    jump_table = switch+7+struct.unpack('<i',image.data(switch+3,4))[0]
    targets = [jump_table+x for x in struct.unpack('<74i',image.data(jump_table,296))]
    default = 0x1406FE911
    bounds = sorted(set(targets))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    keyed = {t['vtable_va']:(c['class_name'],t['slots']) for c in classes for t in c['vtables'] if not t['this_adjustment']}
    result = []
    for tid, start in enumerate(targets):
        rec = dict(table_id=tid, handler_va=start, status='default' if start==default else 'held', variants=[])
        if start != default:
            stop = min(x for x in bounds if x>start)
            ctor = None
            for ins in md.disasm(image.data(start,stop-start),start):
                if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
                    dest = ins.operands[0].imm
                    if dest==POOL:
                        ctor = None
                    else:
                        ctor = dest
                elif ins.mnemonic=='lea' and ins.operands[1].type==capstone.CS_OP_MEM and ins.operands[1].mem.base==capstone.x86_const.X86_REG_RIP:
                    va = ins.address+ins.size+ins.disp
                    if va in keyed:
                        name, slots = keyed[va]
                        rec['variants'].append(dict(class_name=name,ctor_va=ctor,vtable_va=va,anchor_va=ins.address,
                                                    slots={str(i):slots[i] for i in (2,3,5,17,19,20,21)}))
            if rec['variants']:
                rec.update(rec['variants'][-1],status='mapped')
        result.append(rec)
    # The static switch walk can miss constructors reached through calls or tail jumps.
    # Resolve the final dynamic vptr against its in-image COL and type descriptor.
    from w1_01_unicorn_master import EditorEmulator, Fault, ARGS, x, u
    emu = EditorEmulator(image)
    ctor_writes = []
    active_calls = []

    def observe_instruction(mu, va, size, _):
        rsp = mu.reg_read(x.UC_X86_REG_RSP)
        while active_calls and active_calls[-1][0] <= rsp:
            active_calls.pop()
        if size==5 and image.code(va):
            code = image.data(va,5)
            if code[0]==0xe8:
                arg0 = mu.reg_read(ARGS[0])
                target = va+5+struct.unpack_from('<i',code,1)[0]
                active_calls.append((rsp,target,arg0))

    def observe_write(mu, access, addr, size, value, _):
        if size!=8 or addr not in emu.allocs or value<image.base or value>=image.base+len(image.mapped):
            return
        owner = next((target for _,target,obj in active_calls if obj==addr),None)
        ctor_writes.append((addr,value,mu.reg_read(x.UC_X86_REG_RIP),owner))

    emu.mu.hook_add(u.UC_HOOK_CODE,observe_instruction)
    emu.mu.hook_add(u.UC_HOOK_MEM_WRITE,observe_write)
    for rec in result:
        rec['executed_flags'] = []
        verified = {}
        for flag in (*range(16), 255):
            try:
                ctor_writes.clear()
                active_calls.clear()
                obj = emu.construct(rec['table_id'],flag)
                if not obj:
                    rec['executed_flags'].append(dict(flag=flag, outcome='null'))
                    continue
                vt = emu.qread(obj)
                col = emu.qread(vt-8)
                sig, adjustment, _, td, _, rel = struct.unpack('<6I',image.data(col,24))
                if sig!=1 or adjustment or image.base+rel!=col:
                    raise Fault(FACTORY,f'invalid primary locator for {vt:#x}')
                name = image.data(image.base+td+16,256).split(b'\0')[0].decode('ascii')
                if not name.startswith('.?AV') or not name.endswith('@@'):
                    raise Fault(FACTORY,f'invalid type descriptor {name!r}')
                if vt not in verified:
                    anchor = next((v for v in rec['variants'] if v['vtable_va']==vt),{})
                    write = next(((ip,owner) for addr,value,ip,owner in reversed(ctor_writes)
                                  if addr==obj and value==vt), (None,None))
                    slots = {str(i): struct.unpack('<Q', image.data(vt+8*i,8))[0]
                             for i in (2,3,5,17,19,20,21)}
                    verified[vt] = dict(anchor, class_name=name[4:-2].removesuffix('@db'),
                                        decorated_name=name, ctor_va=write[1] or write[0], ctor_vptr_store_va=write[0],
                                        ctor_kind='direct_call' if write[1] else 'inline_vptr_store' if write[0] else 'held',
                                        vtable_va=vt,col_va=col,slots={i:v if image.code(v) else None for i,v in slots.items()},flags=[])
                verified[vt]['flags'].append(flag)
                rec['executed_flags'].append(dict(flag=flag,outcome='object',vtable_va=vt))
            except Fault as err:
                rec['executed_flags'].append(dict(flag=flag,outcome='held',error_va=err.va,error=str(err)))
        if verified:
            rec['static_variants'] = rec['variants']
            rec['variants'] = list(verified.values())
            rec.update(rec['variants'][0],status='mapped')
    complete = (sum(r['status']=='mapped' for r in result)==63 and
                sum(r['status']=='default' for r in result)==11 and
                all(all(f['outcome']!='held' for f in r['executed_flags']) and
                    all(v['ctor_va'] for v in r['variants']) for r in result))
    return dict(complete=complete,
                tables=result, factory_va=FACTORY,jump_table_va=jump_table,
                archive_reader_slot=ARCHIVE_READER_SLOT, archive_reader_callsite_va=0x1406E5374,
                globals=dict(db_loaded_factory_guards=DB_LOADED,db_loaded_guard_sites=[0x1406FD95E,0x1406FD96B],
                si_pool_allocator=POOL,db_version=DB_VERSION_VAS,db_version_xrefs=[0x140EEE05E,0x140F20432],
                settings_singleton=SETTINGS_VAS,settings_xrefs=[0x1408C93FB,0x1406FD7B0,0x140A99377],
                string_reader=STRING_READER,string_existing_buffer_reader=STRING_EXISTING_BUFFER_READER,
                identity_reader=0x1405FD810,identity_example_caller=0x140F8533B,
                archive_identity_base_reader=0x1405FD780,archive_identity_read_site=0x1405FD7AF))


if __name__ == '__main__':
    sys.exit(main())
