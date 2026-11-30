"""Audited W6-02 editor.exe joins. Keys are exact table/path + read return VAs."""
from __future__ import annotations

import fm27_config as cfg

S, C, T = 'server/25', 'client/25', 'server/24'
WORK = cfg.SCRATCH_DIR / 'w6_02_comp_team'

# One item per source path; mirrors share a reader but are independently verified.
# (table/path pairs, read return, storage, code, English, Chinese, type, binding, endpoint, extra cites, explanation)
NAMED = [
    (((S,'0/14'),(C,'0/45')), 0x1407ee72e, 'COMP+0x160', 'ccrt', 'Crowd Tendencies', '观众倾向',
     'u16 bitset', 0x14080c58d, 0x14080c5e2, (0x14080c5b1,0x1407f9dbe),
     'COMP setter names the previous value crowd_tendencies and overwrites the same WORD; schema has multiple_enum but no label.'),
    (((S,'0/39'),), 0x1407ef239, 'COMP+0x108 → vector<record[6]>', 'AdLe', 'Alternative Division Levels', '备选联赛级别列表',
     'i16 vector count', 0x14080c1b3, 0x14080fc13, (0x1407ef68a,0x1407f9774),
     'Reader allocates the vector through +0x108, reserves count×6 and appends each record; AdLe edits that exact vector. The wire value is the count, not an editor property value.'),
    (((S,'0/39/*/0'),), 0x1407ef633, 'COMP+0x108 → vector[i] (stride 6)+4', 'aLdL', 'Competition Level', '赛事级别',
     'u8 zero-based level', 0x14119718c, 0x1411971b2, (0x1407ef68a,0x14080c1b3,0x14080fc13),
     'Six-byte append preserves record+4; AdLe forwards the element to 0x141197170. The editor setter subtracts one; empty input writes 100.'),
    (((S,'0/39/*/1'),), 0x1407ef654, 'COMP+0x108 → vector[i] (stride 6)+0', 'dLsY', 'Start Year', '起始年份',
     'u16 year', 0x14119717c, 0x1411971f5, (0x1407ef68a,0x14080c1b3,0x14080fc13),
     'First WORD of the same six-byte record; the editor setter writes element+0.'),
    (((S,'0/39/*/2'),), 0x1407ef675, 'COMP+0x108 → vector[i] (stride 6)+2', 'dLeY', 'End Year', '结束年份',
     'u16 year', 0x141197184, 0x1411971d3, (0x1407ef68a,0x14080c1b3,0x14080fc13),
     'Second WORD of the same six-byte record; the editor setter writes element+2.'),
    (((T,'10/4'),(T,'11/25')), 0x140a99ab1, 'TEAM+0x60', 'Tldi', 'Last Division', '上赛季联赛',
     'u32 competition ordinal → pointer', 0x140aaf49f, 0x140aaf4d2,
     (0x140aab89c,0x1408edb97,0x1408f1158,0x140a8cf30),
     'TEAM setter writes +0x60 after resolving comp; CLUB Cldi sends the same code through 0x140a8ce60 to the first eligible team. English label comes from Cldi, not from an unrelated TEAM XML field.'),
    (((T,'10/1'),(T,'11/22')), 0x140a99a28, 'TEAM+0xab', 'Tlps', 'Last Position', '上赛季名次',
     'i8 position', 0x140aaf52c, 0x140aaf866, (0x1408eecdc,0x1408f0a18,0x140a8cf30),
     'CLUB Clps sends Tlps to TEAM; TEAM getter sign-extends +0xab and the setter writes a byte to the same offset.'),
    (((T,'10/15'),(T,'11/36')), 0x140a99d45, 'TEAM+0xac', 'Tlpn', 'Last Position For Next Division', '下赛季联赛对应的上赛季名次',
     'i8 position', 0x140aaf755, 0x140aafa78, (0x1408ee715,0x1408f1178,0x140a8cf30),
     'CLUB Clpn explicitly forwards Tlpn; TEAM getter and setter access the same byte.'),
    (((T,'10/20'),(T,'11/41')), 0x140a99df6, 'TEAM+0xb2', 'Tlpo', 'Last Position For Next Secondary Division', '下赛季次级联赛对应的上赛季名次',
     'i8 position', 0x140aaf761, 0x140aaf779, (0x1408ee722,0x1408ee734,0x140a8cf30),
     'CLUB Clpo explicitly forwards Tlpo; TEAM getter and setter access the same byte.'),
    (((T,'10/22'),(T,'11/43')), 0x140be831f, 'TEAM_BASE+0x2f', 'Tisn', 'Is National Team', '是否国家队',
     'u8 route discriminator → bool (==1)', 0x140be961a, 0x140be9626,
     (0x140be832e,0x140be9633,0x140be8500,0x140be8525,0x140be854b),
     'Getter-only projection (byte == 1). The full byte is also the CLUB/NTC fixup selector; no editor setter is claimed.'),
    (((T,'10/27'),), 0x140be83d9, 'TEAM_BASE+0x30 when +0x2f=0', 'Cclu', 'Club', '所属俱乐部',
     'u32 club ordinal → pointer', 0x140be8de6, 0x140be8df9, (0x140be83e1,0x140be8df2,0x140be854b,0x140be9601,0x1408feef9,0x140902797),
     'Getter-only routed property: TEAM_BASE tests +47 and passes *this+48 as CLUB this; CLUB Cclu returns its db index at +8. The national branch is not Cclu. No setter on the TEAM association is claimed.'),
]
ALIASES = {'Tldi':'Cldi','Tlps':'Clps','Tlpn':'Clpn','Tlpo':'Clpo'}
GETTERS = {'Tisn','Cclu'}

HKE_NEG = (0x14080bd5f,0x14080bd6f,0x14080bd7d,0x14080c265,
           0x1407f8d54,0x1407f8d64,0x1407f8d7c,0x1407f9755,
           0x1407ed214,0x1407ecd88)

# Full byte columns are not promoted from a mask or a selector-specific property.
FLAGS = (
    ('cusn','Uses Squad Numbers (Used for inactive competitions only)','使用球衣号码（仅限非活动赛事）',1,0x14080c4e7,0x14080d626),
    ('cext','Is Extinct','已停办',4,0x14080c950,0x14080dbb4),
    ('culn','Uses Team Long Names','使用球队全名',64,0x14080c4da,0x14080d5d5),
)
# Exact TEAM_STAFFING_POLICY +24 and STAFFING_POLICY +8 selector pair.
WAGES = ((1,5,'sfC',0x14080cf44,0x14080cf4d,0x14080cf5a),
         (1,8,'sfM',0x14080cfd2,0x14080cfdb,0x14080cfe4),
         (1,11,'sfS',0x14080cf9b,0x14080cfa4,0x14080cfad),
         (2,6,'ssC',0x14080d000,0x14080d009,0x14080d012),
         (2,9,'ssM',0x14080cf74,0x14080cf7d,0x14080cf8a),
         (3,7,'syC',0x14080cfe9,0x14080cff2,0x14080cffb),
         (3,10,'syM',0x14080cfbb,0x14080cfc4,0x14080cfcd),
         (3,13,'syS',0x14080d017,0x14080d020,0x14080d029))

# Exact known, but deliberately not promoted to a name.
# A getter-only getter merely computing a value is not a full-byte binding.
CODE_ONLY = {
    0x1407ee5ef: ('lbc ', 'COMP+0x70', (0x14080bc47,0x14080bc91), 'Setter and fixup resolve a CLUB reference; exact business role is unknown.'),
    0x1407ee31b: ('Ccre', 'COMP+0xff', (0x14080c277,0x14080d59d,0x1407fcc42), 'Setter/getter select same byte; no independent name.'),
    0x1407ee7bb: ('CpRp', 'COMP+0x190', (0x1407f926d,0x1407f92a0), 'Gated getter sign-extends the byte; no independent business label.'),
    0x1407ee7df: ('clrp', 'COMP+0x18c', (0x1407f9eb0,0x1407f9ebd), 'Direct i16 getter; cdif is a different computed property.'),
    0x1407ee803: ('ccrp', 'COMP+0x18e', (0x1407f9da4,0x1407fd82b), 'Direct i16 getter; name not independently established.'),
    0x140a99d22: ('Tolp', 'TEAM+0xaa', (0x140aaf4f3,0x140aaf7d1,0x1408ee708,0x1408f0ade), 'CLUB Clop forwards Tolp but neither has a confirmed label.'),
    0x140be8347: ('Tint', 'TEAM_BASE+0x29', (0x140be8ff1,0x140be8ffd,0x140be953f), 'Tint reads the byte; ISTP separately tests equality to 1. No complete semantic/writer chain.'),
    0x140be83b0: ('IsHu', 'TEAM_BASE+0x2e', (0x140be954b,0x140be9557,0x140be955b), 'Getter projects mask 0x01 only; remainder and writer unproven.'),
}

COMP_SUB = {
    '0/24': ('COMP+0x30/+0x32 → ring of at most six u16 entries (count at +0x30)', 'Ring/count gates and load are proved; not the AdLe list.', (0x1407ee9bc,0x1407eeab9,0x1407eeae7)),
    '0/25': ('COMP+0xa8 → COMP_HISTORY', 'Literal allocation name; current member never activates inline COMP_HISTORY. chst edits separate records selected from a global store by COMP pointer.', (0x1407eeb9a,0x14080c645,0x1407fd8b4)),
    '0/31': ('COMP+0xe0 → optional container', 'Helper reads a u32 count. The nested non-empty grammar and editor binding have not been observed.', (0x1407eec97,0x1407eeca8,0x1408c1a0c)),
    '0/32/*/0': ('COMP+0x18 → COMP_REGISTERED_TEAM[i]; stack tag', 'Version gate selects the +0xb byte; the control is not stored as a property.',()),
    '0/32/*/4': ('COMP+0x18 → COMP_REGISTERED_TEAM[i]+0xb', 'Reader gate >=2. Child setter only covers +0, +8 and +0xa; absence from all getter routes not established.',(0x1410aea90,)),
    '0/33': ('COMP+0xe8 → vector<NEW_RESPONSIBILITY*>', 'Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established.',(0x1407eeed1,0x1410e0a60)),
    '0/34': ('COMP+0xc0 → vector<TEAM_STAFFING_POLICY*>', 'Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors.',(0x1407eefd3,0x14080cb4c,0x14080cf1e,0x14080d043)),
    '0/35': ('COMP+0xc8 → 4×5 press settings', 'Presence and stack-only serialization bytes are separate from the already bound press properties.',(0x1407ef0cd,0x1410e3720,0x1410e3753)),
    '0/37': ('COMP+0xd0 → optional VAR record', 'Serialized presence, not an editor property on its own.',()),
    '0/38': ('COMP+0xd8 → optional HKE record', 'Serialized presence, not an editor property on its own.',()),
    '0/40': ('COMP+0x110 → vector<COMP_POINTS_DEDUCTION*>', 'Payload has no non-empty points-deduction rows; W5 marks body as grammar placeholder.',(0x1407efc28,)),
    '0/51': ('COMP+0x15c ← packed colour when tag == 1', 'Serialized presence, not the wbcl packed colour itself.',()),
}
# Instruction VAs (not return VAs). A delegated/placeholder entry is a
# blocker only, not a claimed read of every element in the missing grammar.
EXTRA_CALLS = {
    (S,'0/9/1/0'):0x1407ee4f7, (S,'0/9/1/1'):0x1407ee511,
    (S,'0/24/*/0'):0x1407eeae7, (S,'0/31/0/0'):0x1408c1a0c,
    (S,'0/33/0/1/*/0/1/0'):0x1410e16e5,
    (T,'11/20/*/0'):0x140f9d859,(T,'11/20/*/1'):0x140f9d875,
    (T,'11/20/*/2'):0x140f9d893,(T,'11/20/*/3'):0x140f9d8b5,
    (T,'11/32/*/0'):0x140a99c5b,
}

# The same physical selector loop serves both legacy grammar branches.
LEGACY_SELECTOR_CALL = 0x1407ee3cd
TEAM_ROUTE = (0x140be8500,0x140be8525,0x140be854b,0x140be8555)


def signed(raw, width):
    return int.from_bytes(raw.to_bytes(width,'little'),'little',signed=True)
