"""Build reports/editor_schema/enum_extras.json from extracted editor.exe data."""
import json, struct, glob
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1]).replace('\\', '/')
data = open(ROOT + '/input/editor.exe','rb').read()

def va2off(v):
    o = 0x600 + (v - 0x140001000)
    return o if 0 <= o < len(data) else None
def cstr_at_va(v, maxn=250):
    off = va2off(v)
    if off is None: return None
    e = data.find(b'\0', off, off+maxn)
    if e < 0: return None
    s = data[off:e]
    if len(s)==0: return ''
    try: t = s.decode('utf-8')
    except: return None
    return t if all(31<c<127 for c in s[:20]) else None

# ---- subs table from blob (file 0x1867660..0x1867b80) ----
subs = []
for off in range(0x1867660, 0x1867b80, 16):
    p, i = struct.unpack_from('<Qq', data, off)
    subs.append({'enum': cstr_at_va(p), 'enum_id': str(i), 'name': None})
assert len(subs) == 82 and all(s['enum'] for s in subs)

# ---- job builder lists (from builder_values.json) ----
jb = json.load(open(ROOT + '/reports/editor_schema/builder_values.json'))
jbv = jb['jobbuilder']; mdv = jb['mdjc_mdnj']
base = jbv[1:178]
mdbj = base
mdjz = [0] + base
mjc  = base + [63, 62]
mdnj = mdv[:85]
mdjc = mdv[:87]

# ---- ovrl / nprl masks (extracted from builders 0x140030a70 / 0x140030eb0) ----
ovrl = [0,0x1,0x1000,0x4000,0x4,0x8,0x1000000000,0x10000000000000,0x4000000000,
        0x100000000000,0x2,0x1000000,0x20000000,0x8000000000000,0x10,0x8000,
        0x200000000,0x800000000,0x8000000000,0x10000000,0x400000000000,0x40,
        0x40000000,0x80000000000,0x20,0x10000,0x20000,0x80,0x8000000,
        0x40000000000,0x200000000000,0x200,0x2000000000,0x20000000000,
        0x100000000,0x80000000,0x400,0x10000000000,0x800,0x40000,0x80000,
        0x100000,0x800000000000,0x4000000000000,0x1000000000000]
nprl = [0,0x1,0x1000,0x4,0x8,0x1000000000,0x4000000000,0x100000000000,0x2,0x4000,
        0x1000000,0x20000000,0x10,0x20,0x8000,0x10000,0x10000000,0x200000000,
        0x800000000,0x2000000000,0x8000000000,0x400000000000,0x800000000000,
        0x4000000000000,0x40,0x80,0x200,0x20000,0x8000000,0x2000000000000,
        0x40000000,0x100000000,0x40000000000,0x80000000000,0x200000000000,
        0x1000000000000,0x400,0x800,0x40000,0x80000,0x100000,0x80000000,
        0x10000000000,0x20000000000]

# ---- Posi: 0 + powers of two 1..0x4000 skipping 2 ----
posi_vals = [0]
v = 1
while v <= 0x4000:
    if v != 2: posi_vals.append(v)
    v *= 2
posi_names = {0: 'None', 1: 'GK', 4: 'D', 8: 'WB', 0x10: 'DM', 0x20: 'M', 0x40: 'AM',
              0x80: 'ST', 0x100: 'L', 0x200: 'R', 0x400: 'C'}

# ---- formation sets from static fallback validity masks ----
def bits(mask, n): return [i for i in range(n) if (mask >> i) & 1]
excl = set(i+1 for i in bits(0x19c1000011001, 64))
def fset(mask, hi):
    return [i for i in range(0, hi) if i != 0 and i not in excl and ((mask >> i) & 1)]
foms = fset(0x75ffffff19f, 0x2f)
afms = fset(0x7dfffffffff, 0x2e)
dfms = fset(0x13864fc3daa007, 0x36)

def mk(values, names=None):
    return [{'enum': str(v), 'enum_id': str(v),
             'name': (names or {}).get(v)} for v in values]

def crrp_values():
    """20 reputation-range buckets recovered from the editor.exe builder by
    scripts/b38_crrp_probe.py (keeps a single source of truth for the constants)."""
    path = ROOT + '/reports/editor_schema/enum_crrp_static.json'
    try:
        doc = json.load(open(path, encoding='utf-8'))
    except OSError:
        raise SystemExit('run scripts/b38_crrp_probe.py first: missing ' + path)
    if doc.get('status') != 'recovered':
        raise SystemExit('crrp static recovery not green: ' + str(doc.get('status')))
    return [{'enum': str(e['lo']), 'enum_id': str(e['enum_id']),
             'name': e['label_static'], 'label': e['label_static'],
             'range': [e['lo'], e['hi']], 'source': 'exe-static'}
            for e in doc['values']]


extras = {
 'subs': {
   'file': 'input/editor.exe .rdata table @file 0x1867660-0x1867b80 (VA 0x141868060-0x141868580)',
   'values': subs,
   'provenance': {
     'source': 'editor.exe static {const char* value_string; int enum_id} array (82 entries, ids 0..81, complete)',
     'method': 'located via pointers to literal value strings (e.g. "ten_from_eleven" @file 0x18fdf7f); entries are 16-byte {ptr,id} pairs; tables in this blob are delimited by sentinel {ptr 0x1419435f1, flag}',
     'names': 'display names resolved via translation system at runtime; translation text not recoverable from this install (language-pack depot 2252572 not present; lang_db.dat contains only DB-row translations)',
     'cross_check': 'all 29 distinct subs_rules values observed in comp editor basic comps/*.xml and all 6 in user editor data XMLs are members of this table',
   },
 },
 'mdbj': {
   'file': 'input/editor.exe builder function 0x14002fc50 (called with key mdbj at VA 0x141CAC820)',
   'values': mk(mdbj),
   'provenance': {
     'source': 'runtime enum builder: sequence "mov cx,<id>; call 0x140032660" at 0x14002fc87-0x1400304d8 builds the value list; property mdbj set via call 0x140835380',
     'method': '177-entry job id list, no special values',
     'field_semantics': 'PCJO "Job" (person club job) in comp editor format/database/person.xml',
     'names': 'job ids are FM job types. English titles compiled in editor.exe name lookup @0x14156c2c0 (Manager, Chairperson, Assistant Manager, Gk Coach, Fitness Coach, Set Piece Coach, Coach, Physio, Scout, Director of Football, Head of Youth Development, Technical Director, Doctor, Data Analyst, Sports Scientist, Head of Player Development) and fm.exe staff-name table @file 0x5c48045; numeric id -> title mapping NOT anchored (Denuvo-obfuscated dispatch)',
   },
 },
 'mdjz': {
   'file': 'input/editor.exe builder function 0x14002fc50 (cmp ebp,0x6d646a7a @0x14002fc73)',
   'values': mk(mdjz),
   'provenance': {
     'source': 'same builder as mdbj; when key==mdjz it prepends value 0',
     'method': 'mdjz = [0] + 177-entry job base list',
     'field_semantics': 'PFjo "Job" (contract.xml club job) and PSJO "Secondary Job" (person.xml)',
     'names': 'see mdbj',
   },
 },
 'mj+c': {
   'file': 'input/editor.exe builder function 0x14002fc50 (cmp ebp,0x6d6a2b63 @0x1400304d8)',
   'values': mk(mjc),
   'provenance': {
     'source': 'same builder; when key==mj+c it appends values 63, 62 after the base list',
     'method': 'mj+c = 177-entry job base list + [63, 62]',
     'field_semantics': 'tjob "Job" (competition appearance history) in person.xml',
     'names': 'see mdbj',
   },
 },
 'mdjc': {
   'file': 'input/editor.exe builder function 0x140030570 (property mdjc set at 0x140030a3d)',
   'values': mk(mdjc),
   'provenance': {
     'source': 'builder builds 85-value list, registers under mdnj (0x1400309d5), appends 63,62, registers the same list under mdjc (0x140030a3d)',
     'method': 'mdjc = 85-value list + [63, 62]',
     'field_semantics': 'RJ00..RJ99 "Expected Job" columns of team responsibilities tables in club.xml and nation.xml',
     'names': 'see mdbj',
   },
 },
 'mdnj': {
   'file': 'input/editor.exe builder function 0x140030570 (property mdnj set at 0x1400309d5)',
   'values': mk(mdnj),
   'provenance': {
     'source': 'same builder; first registration receives the 85-value list',
     'method': 'mdnj = 85-entry job list (no 0, no 62/63 playing jobs)',
     'field_semantics': 'PNJO "Job" (nation job, person.xml); PFjo "New Job (without playing jobs)" (database ui/person ui.xml)',
     'names': 'see mdbj',
   },
 },
 'ovrl': {
   'file': 'input/editor.exe builder function 0x140030a70 (property ovrl set at 0x140030e71)',
   'values': mk(ovrl),
   'provenance': {
     'source': 'builder creates records {enum, enid, name}: first record enum="0" named by translation 414515; then 44 bitmask values appended via call 0x140032b30',
     'method': 'value ids are FM position/role bitmask flags (engine constants)',
     'field_semantics': 'Porl "Role Used To Fill Empty Attributes" in format/database/player.xml',
     'names': 'engine-generated role labels; bits 0x1..0x400 correspond to the position family (GK/SW/D/WB/DM/M/AM/ST/L/R/C), larger 64-bit values are role masks; generation code is Denuvo-virtualized - names not statically recoverable',
   },
 },
 'nprl': {
   'file': 'input/editor.exe builder function 0x140030eb0 (property nprl set at 0x14003127f)',
   'values': mk(nprl, {0: 'None'}),
   'provenance': {
     'source': 'builder 0x140030eb0: first record named by translation 292641; text "None" confirmed in comp editor format/rule group/enums.xml (uoct table uses the same tid); then 43 bitmask values via call 0x140032b30',
     'method': 'value ids are FM position/role bitmask flags',
     'field_semantics': 'PRDr "Role" (non player tactical role) in format/database/non player.xml',
     'names': 'engine-generated; see ovrl',
   },
 },
 'Posi': {
   'file': 'input/editor.exe builder function 0x1400312c0 (property Posi set at 0x1400315f8)',
   'values': mk(posi_vals, posi_names),
   'provenance': {
     'source': 'builder 0x1400312c0: value 0 named by translation 292641 ("None"); then loop doubling value from 1 to 0x4000, explicitly skipping 2 (cmp eax,2 @0x1400314d5)',
     'method': 'values are FM single position bits 1,4,8,0x10,0x20,0x40,0x80,0x100,0x200,0x400,0x800,0x1000,0x2000,0x4000',
     'field_semantics': 'PRDp "Position" (non player tactical role) in format/database/non player.xml',
     'names': 'displayed via engine format string "[%position#1-short]" (literal @VA 0x141924BBD); fm.exe short-position string table @file 0x5604718 lists GK,D,WB,DM,M,AM,S,L,R,C matching bits 0x1..0x400 in order (anchored by table order); names for 0x800..0x4000 not determined',
   },
 },
 'foms': {
   'file': 'input/editor.exe formation builder VA 0x141cf6580 (thunk 0x140032740; called with key foms at 0x14000fc5e)',
   'values': mk(foms),
   'provenance': {
     'source': 'builder iterates formation ids 0..0x40 filtered by validity function 0x14087a3b0(id, list_type=0); static fallback masks compiled into 0x14087a3b0',
     'method': 'list_type 0 mask 0x75ffffff19f over ids < 0x2f, minus pre-exclusions {1,13,17,37,43,44,45,48,49}, id 0 excluded by range pre-check',
     'field_semantics': 'AWfo "Formation" (award) in format/database/award.xml',
     'names': 'formation names generated per id from the loaded game database (name function 0x141cf6700); id 0 name = translation 291387 (text not installed). CAVEAT: when a database is loaded, a runtime per-id flags table overrides the static fallback',
   },
 },
 'pfms': {
   'file': 'input/editor.exe formation builder VA 0x141cf6580 (list_type 0; called with key pfms at 0x14000fc6c)',
   'values': mk(foms),
   'provenance': {
     'source': 'same builder; pfms uses default list_type 0',
     'field_semantics': 'Nppf "Preferred Formation" (non player) in non player.xml, club.xml, nation.xml',
     'names': 'see foms',
   },
 },
 'sfms': {
   'file': 'input/editor.exe formation builder VA 0x141cf6580 (list_type 1; cmp ebp,0x73666d73 @0x141cf65a3)',
   'values': mk(foms),
   'provenance': {
     'source': 'same builder; list_type 1 uses the same static fallback mask as type 0 (ids < 0x2f, mask 0x75ffffff19f)',
     'field_semantics': 'Npsf "Second Preferred Formation" (non player)',
     'names': 'see foms',
   },
 },
 'afms': {
   'file': 'input/editor.exe formation builder VA 0x141cf6580 (list_type 2; cmp ebp,0x61666d73 @0x141cf65b3)',
   'values': mk(afms),
   'provenance': {
     'source': 'same builder; list_type 2 fallback mask 0x7dfffffffff over ids < 0x2e',
     'field_semantics': 'Npaf "Attacking Formation" (non player)',
     'names': 'see foms',
   },
 },
 'dfms': {
   'file': 'input/editor.exe formation builder VA 0x141cf6580 (list_type 3; cmp ebp,0x64666d73 @0x141cf65ab)',
   'values': mk(dfms),
   'provenance': {
     'source': 'same builder; list_type 3 fallback mask 0x13864fc3daa007 over ids < 0x36',
     'field_semantics': 'Npdf "Defensive Formation" (non player)',
     'names': 'see foms',
   },
 },
 'crrp': {
   'file': 'input/editor.exe builder function 0x141cf5f10-0x141cf616e (.reloc, len 0x25e; '\
           'reversed-4cc immediate prrc at file 0x1b8ab35 / VA 0x141cf6135)',
   'values': crrp_values(),
   'provenance': {
     'source': 'fully statically recovered: loop `cmp eax,0x13 ; jge` over counter [rsp+0x2c] '
               '(20 iterations), value chain mov eax,ecx / add eax,eax / lea ecx,[rax+rax*4] / or ecx,1 '
               '=> lo=10i+1 and lea eax,[rax+rax*4+0xa] => hi=10i+10, formatted with the .debug '
               'template \'[%number#1]-[%number#2]\' @0x141926a52 (the only RIP reference to it), '
               'then written as object fields 1 and 2 via 0x14081d7c0 -> 0x14372f3e0',
     'method': 'scripts/b38_crrp_probe.py recovers the constants by symbolic (affine) evaluation of '
               'the two chains and cross-checks them against the observed values; this generator '
               'reads its output so nothing is transcribed by hand',
     'field_semantics': 'repu "Reputation Range" column of the NTRv "Transfer Values" list '
                        '(format/database/nation.xml @2714, enum_values=crrp); semantically '
                        'reputation-range buckets for transfer value biasing',
     'status': 'RESOLVED: 20 buckets, enum id 0..19, labels 1-10 .. 191-200',
     'evidence_level': 'L3 (exe static) - not yet confirmed against a real editor load (L4)',
   },
 },
}

json.dump(extras, open(ROOT + '/reports/editor_schema/enum_extras.json','w'), indent=1)
for k, v in extras.items():
    print(k, len(v['values']), 'values')
print('done')
