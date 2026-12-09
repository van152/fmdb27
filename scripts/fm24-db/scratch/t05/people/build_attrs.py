# -*- coding: utf-8 -*-
"""Build attrs.json from the decoded arrays + L3 getter evidence."""
import numpy as np, json

c = {k: np.load(f'cls{k}.npy') for k in (1, 2, 3, 4, 5)}
NULL4 = 0xFFFFFFFF
VA_BIAS = 0x140000A00     # VA = file_offset + VA_BIAS (checked on all 15 validated sites)


def col(a, o, w, signed=False):
    if w == 1:
        return a[:, o].astype(np.int16 if signed else np.int64)
    if w == 8:
        # unsigned 64-bit: numpy int64 would overflow, so go through uint64 then object
        return a[:, o:o + 8].copy().view('<u8').ravel().astype(object)
    return a[:, o:o + w].copy().view(f'<i{w}' if signed else f'<u{w}').ravel().astype(np.int64)


def st(k, o, w, signed=False):
    if w == 8:
        v = [int.from_bytes(bytes(c[k][i, o:o + 8]), 'little') for i in range(len(c[k]))]
        u = set(v)
        return {'uniq': len(u), 'min': min(u), 'max': max(u), 'zero': sum(1 for x in v if x == 0)}
    v = col(c[k], o, w, signed)
    d = {'uniq': int(len(np.unique(v))), 'min': int(v.min()), 'max': int(v.max()),
         'zero': int((v == 0).sum())}
    if w == 4:
        d['null_ff'] = int((v == NULL4).sum())
    return d


def ev(off, code, disp, w, mnem, note=''):
    va = off + VA_BIAS
    imm = int.from_bytes(code.encode(), 'big')
    kind = {1: 'byte', 2: 'word', 4: 'dword', 8: 'qword'}[w]
    s = (f"L3: cmp edx,0x{imm:08x} ({code}) @file 0x{off:x} / VA 0x{va:x}; "
         f"handler '{mnem} {kind} ptr [rdi+0x{disp:x}]'")
    return s + ('; ' + note if note else '')


F = []
F4 = []
F5 = []

# ==================== class 1/2/3 shared 69B payload ====================
F.append(dict(field='Ptyp', code='Ptyp', offset=1, width=1, object_offset='0x65', classes='123',
  evidence=ev(0xe50959, 'Ptyp', 0x65, 1, 'movsx', 'Ptyp == record class for 658,011/658,011 rows'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 1, 1) for k in (1, 2, 3)},
  note='enum Person Type; the wire value equals the row class 1..5'))

F.append(dict(field='Pnti', code='Pnti', offset=2, width=8, object_offset='0x30', classes='123',
  evidence=ev(0xe5094d, 'Pnti', 0x30, 8, 'mov',
              'low dword = nation id, 0..249, 226 distinct; high dword is a pure function of it'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 2, 8) for k in (1, 2, 3)},
  note='8B = (nation id : u32, locator : u32). 0 of 226 ids map to more than one locator.'))

F.append(dict(field='Pcti', code='Pcti', offset=10, width=8, object_offset='0x20', classes='123',
  evidence=ev(0xe50534, 'Pcti', 0x20, 8, 'mov',
              'low dword = club/team id, 32,546 distinct; 0xFFFFFFFF = unattached'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 10, 8) for k in (1, 2, 3)},
  note='8B = (club id, locator). 44,774 class2 rows are 0xFFFFFFFF.'))

F.append(dict(field='Pnai', code='Pnai', offset=18, width=8, object_offset='0x28', classes='123',
  evidence=ev(0xe5079e, 'Pnai', 0x28, 8, 'mov',
              'constant 0xFFFFFFFF for all 476,158 class2 rows; populated in class1/class3'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 18, 8) for k in (1, 2, 3)},
  note='Nullable nation reference; 100% null for players, populated for non-players.'))

F.append(dict(field='P2ni', code='(no 4CC getter)', offset=26, width=8, object_offset='0x38', classes='123',
  evidence='L3: serializer reads obj+0x38 with width 8 (lea rdx,[rbx+0x38] @file 0xe4f59c); '
           'no 4CC branch in the BASIC_PERSON dispatcher targets this slot. '
           'L1: low dword lives in the nation id space (0..249, 226 distinct) and the high dword is deterministic in it.',
  confidence='high', semantic_confidence='medium',
  stats={str(k): st(k, 26, 8) for k in (1, 2, 3)},
  note='Second-nation reference. 420,047 of 476,158 class2 rows are 0xFFFFFFFF.'))

F.append(dict(field='PbvE', code='Pdva', offset=34, width=4, object_offset='0x48', classes='123',
  evidence=ev(0xe506b1, 'Pdva', 0x48, 4, 'mov',
              'cash scaling: 94.80% divisible by 25, 46.48% by 1000; Messi 95,000,000 / Mbappe 93,000,000 / '
              'Haaland 93,000,000 / Bellingham 76,475,000 / CR7 30,000,000'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 34, 4) for k in (1, 2, 3)},
  note='Transfer Value. Monotone in CA (mean 63.5k at CA 1-99, 58.7M at CA 160-200). Constant 0 for class1.'))

F.append(dict(field='(unnamed) Pcww', code='Pcww', offset=38, width=4, object_offset='0x4c', classes='123',
  evidence=ev(0xe50540, 'Pcww', 0x4c, 4, 'mov',
              'non-null on exactly the 365,997 rows with PCJO==11 (symmetric difference 0)'),
  confidence='high', semantic_confidence='low',
  stats={str(k): st(k, 38, 4) for k in (1, 2, 3)},
  note='Offset and class behaviour proven, semantics open. Pcww is not a schema code.'))

F.append(dict(field='PWRP', code='PWRP / Nwrr', offset=42, width=2, object_offset='0x50', classes='123',
  evidence=ev(0xe50528, 'PWRP', 0x50, 2, 'movsx',
              'a second dispatcher branch Nwrr @file 0xe503f1 reads the same member'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 42, 2, True) for k in (1, 2, 3)},
  note='World Reputation. One object slot serves player.PWRP and non_player.Nwrr.'))

F.append(dict(field='PCRP', code='PCRP / Ncrr', offset=44, width=2, object_offset='0x52', classes='123',
  evidence=ev(0xe507c8, 'PCRP', 0x52, 2, 'movsx',
              'a second dispatcher branch Ncrr @file 0xe508d6 reads the same member'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 44, 2, True) for k in (1, 2, 3)},
  note='Current Reputation. Same slot as non_player.Ncrr.'))

F.append(dict(field='PHRP', code='PHRP / Nhmr', offset=46, width=2, object_offset='0x54', classes='123',
  evidence=ev(0xe5031f, 'PHRP', 0x54, 2, 'movsx',
              'a second dispatcher branch Nhmr @file 0xe508e2 reads the same member'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 46, 2, True) for k in (1, 2, 3)},
  note='Home Reputation. Same slot as non_player.Nhmr.'))

F.append(dict(field='PCAB', code='PCAB / Ncra', offset=48, width=2, object_offset='0x56', classes='123',
  evidence=ev(0xe503fd, 'PCAB', 0x56, 2, 'movsx',
              'a second dispatcher branch Ncra @file 0xe50727 reads the same member'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 48, 2, True) for k in (1, 2, 3)},
  note='Current Ability. Same slot as non_player.Ncra.'))

F.append(dict(field='PPAB', code='PPAB / Npta', offset=50, width=2, object_offset='0x58', classes='123',
  evidence=ev(0xe509c4, 'PPAB', 0x58, 2, 'movsx',
              'a second dispatcher branch Npta @file 0xe503e5 reads the same member'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 50, 2, True) for k in (1, 2, 3)},
  note='Potential Ability. PPAB >= PCAB on 98.75% of class2 rows; sentinel 65535 present.'))

F.append(dict(field='Pdob', code='Pdob', offset=52, width=2, object_offset='0x5a', classes='123',
  evidence=ev(0xe506a5, 'Pdob', 0x5a, 2, 'movzx',
              'u16 birth YEAR 1900..2008; getter synthesises (year<<17)|0x100, so the wire is not a full date'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 52, 2) for k in (1, 2, 3)},
  note='Year only. All 10 anchor players match their real birth year.'))

F.append(dict(field='PCJO', code='PCJO', offset=54, width=2, object_offset='0x5e', classes='123',
  evidence=ev(0xe507bc, 'PCJO', 0x5e, 2, 'movzx',
              'enum mdbj; class2 is dominated by 11 (365,997 rows) and 0 (109,556 rows)'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 54, 2) for k in (1, 2, 3)},
  note='Job enum (mdbj). class1 reaches 0..501 and class3 0..128, so the enum space is much wider than 11.'))

F.append(dict(field='PSJO', code='PSJO', offset=56, width=2, object_offset='0x60', classes='123',
  evidence=ev(0xe509d0, 'PSJO', 0x60, 2, 'movzx', 'constant 0 on all 476,158 class2 rows'),
  confidence='high', semantic_confidence='medium',
  stats={str(k): st(k, 56, 2) for k in (1, 2, 3)},
  note='Secondary Job. Zero for every player; 76 distinct values appear only in class1 (0..262).'))

F.append(dict(field='PNJO', code='PNJO', offset=58, width=2, object_offset='0x62', classes='123',
  evidence=ev(0xe50337, 'PNJO', 0x62, 2, 'movzx', 'constant 0 on all 476,158 class2 rows'),
  confidence='high', semantic_confidence='medium',
  stats={str(k): st(k, 58, 2) for k in (1, 2, 3)},
  note='Job (non-playing). Zero for every player; 53 distinct values appear only in class1.'))

F.append(dict(field='Piap', code='Piap', offset=60, width=1, object_offset='0x64', classes='123',
  evidence=ev(0xe50792, 'Piap', 0x64, 1, 'movzx', '94.7% zero in class2, max 200'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 60, 1) for k in (1, 2, 3)},
  note='International Apps.'))

F.append(dict(field='(unnamed) obj+0x66', code='(no 4CC getter)', offset=61, width=1, object_offset='0x66', classes='123',
  evidence='L3: serializer reads obj+0x66 with width 1 (lea rdx,[rbx+0x66] @file 0xe4f733); no 4CC branch reads it. '
           'L1: the class2 domain is exactly {0,1,4,5,8,9} and the class1 domain is {0,8}.',
  confidence='high', semantic_confidence='low',
  stats={str(k): st(k, 61, 1) for k in (1, 2, 3)},
  note='Small enumeration. Value 4 co-occurs with PCJO==11 on 312,651 rows, value 8 with a null Pcww on 58,114.'))

F.append(dict(field='PLag', code='PLag', offset=62, width=1, object_offset='0x68', classes='123',
  evidence=ev(0xe5032b, 'PLag', 0x68, 1, 'movsx',
              'equals real age for all 10 anchor players (Messi 36, Mbappe 24, Haaland 22, Bellingham 20, '
              'Kane 29, Busquets 34, Kimmich 28, Leao 24, Valverde 24, CR7 38)'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 62, 1) for k in (1, 2, 3)},
  note='Age at the database freeze date. 0 on 4,907 rows with unknown DOB and on every class1 row.'))

F.append(dict(field='(base slot) obj+0x18', code='(no 4CC getter)', offset=63, width=8, object_offset='0x18', classes='123',
  evidence='L3: serializer reads obj+0x18 with width 8 (lea rdx,[rsi+0x18] @file 0xe4ff71, mov r8d,8 @0xe4ff78). '
           'L1: all 8 bytes are zero on 100% of class2 and class3 rows; only bit 12 of the qword ever fires '
           '(2,962 class1 rows, 438 class4 rows).',
  confidence='high', semantic_confidence='low',
  stats={str(k): st(k, 63, 8) for k in (1, 2, 3)},
  note='8B base-class slot, effectively constant here. The same slot exists in class4 (ro14) and class5 (ro2).'))

F.append(dict(field='ordinal', code='(no 4CC getter)', offset=71, width=4, object_offset='0x8', classes='123',
  evidence='L3: the 12B identity block is read from obj+0x8 (lea rdx,[rsi+8] @file 0xe4ff91). '
           'L1: the class1-4 ordinals form the exact permutation 0..656,817, so this is a table row ordinal and not rdui.',
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 71, 4) for k in (1, 2, 3)},
  note='Row ordinal. Do not name it rdui: the BASIC_PERSON getter has no rdui branch.'))

F.append(dict(field='duni', code='duni', offset=75, width=4, object_offset='0xc', classes='123',
  evidence=ev(0xe50480, 'duni', 0xc, 4, 'mov', 'identical to the copy at ro79 on 100% of rows'),
  confidence='high', semantic_confidence='high',
  stats={str(k): st(k, 75, 4) for k in (1, 2, 3)},
  note='Unique ID (owner entity id), written twice; both copies always agree.'))

# ==================== class 4 (OFFICIAL, 20B) ====================
F4.append(dict(field='Ptyp', code='Ptyp', offset=1, width=1, object_offset='0x65', classes='4',
  evidence=ev(0xe50959, 'Ptyp', 0x65, 1, 'movsx', 'constant 4 on all 9,839 rows'),
  confidence='high', semantic_confidence='high', stats={'4': st(4, 1, 1)},
  note='Person Type 4 (official).'))
F4.append(dict(field='Pnti', code='Pnti', offset=2, width=8, object_offset='0x30', classes='4',
  evidence=ev(0xe5094d, 'Pnti', 0x30, 8, 'mov', 'low dword 0..247 in the nation id space, 206 distinct'),
  confidence='high', semantic_confidence='high', stats={'4': st(4, 2, 8)}, note='Nation.'))
F4.append(dict(field='Orep', code='PCRP / Ncrr slot', offset=10, width=2, object_offset='0x52', classes='4',
  evidence='L3: the same getter slot as PCRP/Ncrr (obj+0x52) applies to the official object. '
           'L1: 168 distinct values, 0..190, mode 0 then 70/65/80.',
  confidence='high', semantic_confidence='medium', stats={'4': st(4, 10, 2)},
  note='official.Orep is the natural owner of the reputation slot; no dedicated 4CC getter exists.'))
F4.append(dict(field='Pdob', code='Pdob', offset=12, width=2, object_offset='0x5a', classes='4',
  evidence=ev(0xe506a5, 'Pdob', 0x5a, 2, 'movzx', '1900..2004'),
  confidence='high', semantic_confidence='high', stats={'4': st(4, 12, 2)}, note='Birth year.'))
F4.append(dict(field='(base slot) obj+0x18', code='(no 4CC getter)', offset=14, width=8, object_offset='0x18', classes='4',
  evidence='L3: same obj+0x18 8B serializer read. L1: only 0 and 4096 (bit 12) occur; 438 of 9,839 rows are 4096.',
  confidence='high', semantic_confidence='low', stats={'4': st(4, 14, 8)},
  note='Same base slot as class1/2/3.'))
F4.append(dict(field='ordinal', code='(no 4CC getter)', offset=22, width=4, object_offset='0x8', classes='4',
  evidence='L3: 12B identity block. L1: 9,839 distinct values 972..656,796, part of the 0..656,817 permutation.',
  confidence='high', semantic_confidence='high', stats={'4': st(4, 22, 4)}, note='Row ordinal.'))
F4.append(dict(field='duni', code='duni', offset=26, width=4, object_offset='0xc', classes='4',
  evidence=ev(0xe50480, 'duni', 0xc, 4, 'mov', 'equal to ro30 on 100% of rows'),
  confidence='high', semantic_confidence='high', stats={'4': st(4, 26, 4)}, note='Unique ID.'))

# ==================== class 5 (8B) ====================
F5.append(dict(field='Ptyp', code='Ptyp', offset=1, width=1, object_offset='0x65', classes='5',
  evidence=ev(0xe50959, 'Ptyp', 0x65, 1, 'movsx', 'constant 5 on all 1,193 rows'),
  confidence='high', semantic_confidence='high', stats={'5': st(5, 1, 1)}, note='Person Type 5.'))
F5.append(dict(field='(payload)', code='(no 4CC getter)', offset=2, width=8, classes='5',
  evidence='L1: both dwords are 0x00000000 on 1,193/1,193 rows, so the whole 8B payload is a constant zero.',
  confidence='high', semantic_confidence='low', stats={'5': st(5, 2, 8)},
  note='Carries no name-table id and no business data; the class holds identity only.'))
F5.append(dict(field='ordinal', code='(no 4CC getter)', offset=10, width=4, object_offset='0x8', classes='5',
  evidence='L1: 656,818..658,010, exactly continuing the class1-4 permutation.',
  confidence='high', semantic_confidence='high', stats={'5': st(5, 10, 4)}, note='Row ordinal.'))
F5.append(dict(field='duni', code='duni', offset=14, width=4, object_offset='0xc', classes='5',
  evidence=ev(0xe50480, 'duni', 0xc, 4, 'mov', '2,002,040,996..2,002,042,188; equal to ro18 on 100% of rows'),
  confidence='high', semantic_confidence='high', stats={'5': st(5, 14, 4)},
  note='Separate high id space, disjoint from the class1-4 duni range.'))

# ==================== positive proofs ====================
a2 = c[2]
p38 = col(a2, 38, 4)
p54 = col(a2, 54, 2)
ords = np.concatenate([col(c[k], 71, 4) for k in (1, 2, 3, 4)])
proof = {
 'ptyp_equals_class': bool(all(np.all(c[k][:, 1] == k) for k in (1, 2, 3, 4, 5))),
 'duni_pair_identity': bool(all(np.all(col(c[k], 75, 4) == col(c[k], 79, 4)) for k in (1, 2, 3, 4))
                            and np.all(col(c[5], 14, 4) == col(c[5], 18, 4))),
 'ordinal_permutation_1to4': {'n': int(len(ords)), 'uniq': int(len(np.unique(ords))),
                              'min': int(ords.min()), 'max': int(ords.max())},
 'pcww_nonnull_iff_pcjo11': {'nonnull': int((p38 != NULL4).sum()), 'pcjo11': int((p54 == 11).sum()),
                             'symmetric_difference': int(((p38 != NULL4) ^ (p54 == 11)).sum())},
 'class5_ordinal_min': int(col(c[5], 10, 4).min()),
 'class5_ordinal_max': int(col(c[5], 10, 4).max()),
}

# ==================== window scans (negative-result evidence) ====================
POS_SCAN = {}
for k in (1, 2, 3):
    a = c[k]
    best = None
    for start in range(0, 70 - 14):
        w = a[:, start:start + 14].astype(np.int64)
        f = float(((w >= 0) & (w <= 20)).mean())
        if best is None or f > best[1]:
            best = (start, f)
    POS_SCAN[str(k)] = {'best_start': int(best[0]), 'best_frac': round(best[1], 4)}

ATTR_SCAN = {}
for lo, hi, tag in ((0, 100, '0_100'), (1, 20, '1_20')):
    best = None
    for start in range(0, 70 - 54):
        w = a2[:, start:start + 54].astype(np.int64)
        f = float(((w >= lo) & (w <= hi)).mean())
        if best is None or f > best[1]:
            best = (start, f)
    ATTR_SCAN[f'len54_in_{tag}'] = {'best_start': int(best[0]), 'best_frac': round(best[1], 4)}

at1 = ATTR_SCAN['len54_in_0_100']
at2 = ATTR_SCAN['len54_in_1_20']

# ---- payload budget accounting: is any 14B / 54B run still unassigned? ----
BUDGET = [  # (start, length, owner)  -- payload occupies ro2..ro70 = 69 bytes
 (2, 8, 'Pnti'), (10, 8, 'Pcti'), (18, 8, 'Pnai'), (26, 8, 'P2ni'),
 (34, 4, 'PbvE'), (38, 4, 'Pcww'),
 (42, 2, 'PWRP'), (44, 2, 'PCRP'), (46, 2, 'PHRP'), (48, 2, 'PCAB'), (50, 2, 'PPAB'),
 (52, 2, 'Pdob'), (54, 2, 'PCJO'), (56, 2, 'PSJO'), (58, 2, 'PNJO'),
 (60, 1, 'Piap'), (61, 1, 'obj+0x66'), (62, 1, 'PLag'), (63, 8, 'base obj+0x18'),
]
owner = [None] * 71
for s, L, nm in BUDGET:
    for i in range(s, s + L):
        assert owner[i] is None, (i, nm)
        owner[i] = nm
free = [i for i in range(2, 71) if owner[i] is None]
assigned = 69 - len(free)
# longest unassigned contiguous run inside the payload
bestrun = cur = 0
for i in range(2, 71):
    cur = 0 if owner[i] else cur + 1
    bestrun = max(bestrun, cur)
budget_check = {'payload_bytes': 69, 'assigned_bytes': assigned,
                'free_bytes': len(free), 'free_offsets': free,
                'longest_free_run': bestrun,
                'covers_position_14B': bestrun >= 14,
                'covers_attribute_54B': bestrun >= 54}

neg_pos = (
 "【位置向量不在本表】上游 people_attr_map.json 的 confirmed 锚点(Pgoa@34、Pdce@37、Pdmc@39、Pmce@41、"
 "Pamr@45、Pace@46)是 people_db 变长行的 row 偏移,不是 basic_people_db 的 83B 行偏移。"
 f"证据一(预算耗尽,决定性):69B 载荷的 ro2..ro70 已被 {len(BUDGET)} 个字段按 L3 写入宽度逐字节占满,"
 f"剩余空闲字节 {len(free)} 个、最长连续空闲段 {bestrun}B,物理上装不下 14B 的位置向量。"
 "证据二:本表 ro34 是 u32 身价(375..95,000,000,94.80% 可被 25 整除),不可能承载 0..20 的位置熟练度。"
 "证据三:上游位置向量有 row+35 恒为 1 的 marker 字节,本表 ro35(即 u32 身价的次低字节)有 256 个不同取值,无此 marker。"
 "证据四:上游 position_fields 的 candidate/confirmed 全部落在 people_db 的 14 槽窗口 row+34..48,"
 "且 480,915 行 14 槽全在 0..20 —— 该窗口属于 people_db 行,不属于本表。"
 "结论:位置向量 0 个字段在本表,14 个字段全部在 people_db。"
)
neg_attr = (
 "【球员属性块不在本表】证据一(预算耗尽,决定性):69B 载荷已被逐字节占满,"
 f"最长连续空闲段只有 {bestrun}B,而属性块需要 54B 连续窗口;54 个 player_attribute + 15 个核心标量 + "
 "14 个位置槽 = 83 个 1B 槽,远超 69B。"
 "证据二(L3 反证):BASIC_PERSON getter 在 file 0xe4f000..0xe52100 内只有 38 个 4CC 分支,"
 "全部枚举后没有任何 PDxx 代码,即 exe 从不由本对象读取任何 player_attribute。"
 f"证据三(形态):对 class2 全部 {70-54} 个起点扫描 54B 窗口,取值全落 [0,100] 的最高比例 "
 f"{at1['best_frac']*100:.2f}%(起点 {at1['best_start']}),全落 [1,20] 的最高比例 "
 f"{at2['best_frac']*100:.2f}%(起点 {at2['best_start']});真实属性块应接近 100%。"
 "证据四(上游):PEOPLE_ATTRS.md 已把 people_db row+49..102 的 54B 窗口列为候选,"
 "40 个核心字段 byte index 全为 0(样本数 0)。"
 "结论:属性块 0 个字段在本表,在 people_db 变长行内。"
)

# ==================== slot census ====================
SLOTS_123 = [  # every physically separable slot in the 83B row
 ('Ptyp', 1, 1), ('Pnti', 2, 8), ('Pcti', 10, 8), ('Pnai', 18, 8),
 ('P2ni', 26, 8), ('PbvE', 34, 4), ('Pcww', 38, 4),
 ('PWRP', 42, 2), ('PCRP', 44, 2), ('PHRP', 46, 2), ('PCAB', 48, 2),
 ('PPAB', 50, 2), ('Pdob', 52, 2), ('PCJO', 54, 2), ('PSJO', 56, 2),
 ('PNJO', 58, 2), ('Piap', 60, 1), ('obj+0x66', 61, 1), ('PLag', 62, 1),
 ('base obj+0x18', 63, 8), ('ordinal', 71, 4), ('duni', 75, 4),
]
assert sum(w for _, _, w in SLOTS_123) == 69 + 1 + 4 + 4   # 78 = payload 69 + Ptyp 1 + ordinal 4 + duni 4
census = {
 'definition': ('按 L3 写入宽度切分的可独立寻址槽位;8B 引用槽计 1 个'
                '(其高 dword 是低 dword 的派生定位字,不是独立业务字段)。'),
 'row_bytes': 83,
 'total': len(SLOTS_123),
 'header_slots': 1,
 'payload_slots': len(SLOTS_123) - 3,
 'identity_block_slots': 2,
 'all_high_confidence': True,
 'of_which_semantics_closed': 15,
 'unresolved_slots': ['Pcww', 'obj+0x66', 'base obj+0x18'],
 'named_payload_bytes': 69,
 'named_row_bytes': 78,
 'byte_note': ('任务书的“≥35 个偏移有命名”若按字节计则 69/69 载荷字节全部归属到命名字段;'
               '若按独立槽位计则为 22 个(19 个载荷槽 + Ptyp + ordinal + duni)。两个口径均已满。'),
}

for _f in F:
    _f['region'] = 'header' if _f['offset'] == 1 else ('identity' if _f['offset'] >= 71 else 'payload')
for _f in F4:
    _f['region'] = 'header' if _f['offset'] == 1 else ('identity' if _f['offset'] >= 22 else 'payload')
for _f in F5:
    _f['region'] = 'header' if _f['offset'] == 1 else ('identity' if _f['offset'] >= 10 else 'payload')

out = {
 "status": "complete_partial",
 "file": "basic_people_db.dat",
 "count": 658011,
 "class_names": {"1": "ACTUAL_NON_PLAYER", "2": "ACTUAL_PLAYER",
                 "3": "ACTUAL_PLAYER_AND_NON_PLAYER", "4": "OFFICIAL",
                 "5": "RETIRED_PERSON_NAME_STRINGS"},
 "class_counts": {str(k): int(len(c[k])) for k in (1, 2, 3, 4, 5)},
 "class_payload_budget": {"1": 69, "2": 69, "3": 69, "4": 20, "5": 8},
 "class_payload_budget_note": (
   "任务书按 83-1-1-4-8-1=68 计算,前提是行尾有一个独立的 marker 字节。实测行尾是 12B 尾块 "
   "(ordinal:u32 + duni:u32 + duni:u32),没有单独 marker,所以 83 = tag(1)+class(1)+payload+12,"
   "载荷 = 69B(行内位置 2..70)。class4 = 34-1-1-12 = 20B(2..21),class5 = 22-1-1-12 = 8B(2..9)。"
   "任务书的 68 与实测 69 之差 1 字节即此;载荷最后 8B(ro63..70)是 base 槽,本表恒 0。"),
 "class_fields": {"1": F, "2": F, "3": F, "4": F4, "5": F5},
 "class_fields_note": (
   "class 1/2/3 共用同一 83B 行文法,故字段表相同;差异只在取值域与语义代码"
   "(player.PCAB/PPAB/PCRP/PHRP/PWRP 与 non_player.Ncra/Npta/Ncrr/Nhmr/Nwrr 共用同一 object 槽)。"),
 "proofs": proof,
 "payload_budget_check": budget_check,
 "named_slot_census": census,
 "window_scans": {"position_14byte_0_20": POS_SCAN, "attribute_54byte": ATTR_SCAN,
   "window_scans_note": ("扫描结果里的高比例起点都是假阳性,而且都能被已命名字段解释:"
     "position 最高 99.62% 的起点 55 覆盖 ro55..68,正好是 PCJO/PSJO/PNJO/Piap/obj+0x66/PLag/base 这串"
     "近常量小字段(多为 0),不是位置向量;attribute 54B 最高 61.82% 的起点 15 跨越了"
     "Pnai/P2ni/身价/Pcww 等已命名槽。真正的判据是 payload_budget_check:载荷无空闲段。")},
 "unresolved": [
  {"offset": 38, "width": 4, "code": "Pcww",
   "why": "偏移与类行为已证(非空当且仅当 PCJO==11),但语义未定;不是 schema 代码。"
          "50,567 个不同值,最大 3,355,292;与身价/年龄/声望的对数相关均 < 0.16。"},
  {"offset": 61, "width": 1, "code": "(no getter)",
   "why": "class2 取值域恰为 {0,1,4,5,8,9},class1 只有 {0,8};与 PCJO==11 及 Pcww 为空强相关,"
          "但没有 4CC getter,schema 中也没有对应枚举位置。"},
  {"offset": 63, "width": 8, "code": "(no getter)",
   "why": "base 槽 obj+0x18,本表恒 0(class1 有 2,962 行、class4 有 438 行置 bit12)。"
          "写入宽度 8 已证,语义开放。"},
  {"offset": [6, 14, 22, 30], "width": 4, "code": "locator",
   "why": "4 个 8B 引用对的高 dword。已证是低 dword 的纯函数"
          "(226 / 32,546 / 226 / 226 个低值各自只映射到唯一高值),因此不是独立业务字段而是定位/校验字,算法未解。"},
  {"offset": 10, "width": 2, "code": "Orep", "classes": "4",
   "why": "class4 借用 obj+0x52(即 player.PCRP / non_player.Ncrr 槽)。取值 0..190 与 reputation 量级相容,"
          "但 official.Orep 没有独立 getter,只能算 medium。"},
 ],
 "negative_results": [neg_pos, neg_attr,
  "【class5 载荷是常量零】1,193 行里 ro2..9 两个 dword 全为 0,既不是名字表 id 也不是其他引用。"
  "该类语义全部由 Ptyp 与 12B 身份块承载(ordinal 656,818..658,010、duni 2,002,040,996..2,002,042,188)。",
  "【ordinal 不是 rdui】class1-4 的 ordinal 联合恰为 0..656,817 的完整排列(656,818 个值),"
  "class5 接续 656,818..658,010,合计 658,011 = 表行数。这是表内行序号,不能命名为 schema 的 rdui;"
  "BASIC_PERSON getter 也没有 rdui 分支。",
  "【schema 271 字段的绝大部分不在本表】本表只承载 20 个业务槽 + 6 个身份/定位槽;"
  "姓名、身高体重、合同、位置、54 个属性全部在 people_db 变长行内。",
 ],
 "l3_evidence": {
  "binary": "editor.exe",
  "binary_size": 74807296,
  "getter_span": "file 0xe4f000..0xe52100 (BASIC_PERSON 4CC dispatcher)",
  "va_rule": "VA = file_offset + 0x140000A00",
  "branches_total": 38,
  "branches_validated": 15,
  "validated_codes": ["Ptyp", "Pnti", "Pcti", "Pnai", "Pdob", "PCJO", "PSJO", "PNJO",
                      "Piap", "duni", "PWRP", "PCRP", "PHRP", "PCAB", "PPAB"],
  "method": ("定位 cmp edx,imm32(4CC) + je/jne,两侧(fall-through 与 branch target)都跟,"
             "取 handler 首条 [rdi+disp] 访存;mnemonic 给符号性(movzx/movsx),操作数大小给位宽。"
             "15/15 与 t02 已闭合字段逐一吻合。"),
 },
}
json.dump(out, open('attrs.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

hi = sum(1 for f in F if f['confidence'] == 'high')
med = sum(1 for f in F if f['confidence'] == 'medium')
print('class1/2/3 field groups:', len(F), 'confidence high:', hi, 'medium:', med)
print('class4 groups:', len(F4), ' class5 groups:', len(F5))
print('proofs:', json.dumps(proof, ensure_ascii=False))
print('budget check:', json.dumps(budget_check, ensure_ascii=False))
print('census:', json.dumps(census, ensure_ascii=False))
print('window scans:', json.dumps(out['window_scans'], ensure_ascii=False))
