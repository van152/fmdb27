"""Offline parser for the two shipped FM27 test-match PKM snapshot dialects.

The recognized spans and opaque gaps cover the source byte-for-byte. This does
not assume these snapshots contain playback frames or a known event timeline.
"""
from __future__ import annotations

import re
import struct

from tac_semantic import decode_slot_pairs

MAGIC = b'\x03\x01mkp.'
PERSON = re.compile(rb'\x0b\x02....\x02....\x02....', re.S)
TACTIC = re.compile(rb'([CD])\0\x1a\x08\0\0[\x00\x01]')
INJURY_START = b'\x01\x05\x00\x0d\x00\x00\x00twisted ankle'
INJURY_SENTINEL = bytes.fromhex('01ffff0000000001ffffffff')


def _one(values, label):
    if len(values) != 1:
        raise ValueError(f'expected one {label} candidate, got {len(values)}')
    return values[0]


def _u32(raw, pos):
    return struct.unpack_from('<I', raw, pos)[0]


def _text(raw, pos, limit=128):
    size = _u32(raw, pos)
    end = pos + 4 + size
    if size > limit or end > len(raw):
        raise ValueError(f'not a bounded string at {pos:#x}')
    value = raw[pos + 4:end].decode('utf-8')
    if value and not value.isprintable():
        raise ValueError(f'non-printable string at {pos:#x}')
    return value, end


def _people(raw):
    for match in PERSON.finditer(raw):
        start = match.start()
        uid = _u32(raw, start + 7)
        end = match.end()
        names = []
        try:
            for _ in range(3):
                value, end = _text(raw, end)
                names.append(value)
        except (ValueError, struct.error):
            continue
        if not any(names) or end + 45 > len(raw) or _u32(raw, end + 10) != uid:
            continue
        compact_end = end + 45
        record = {'span': [start, compact_end], 'name_fields_offset': start + 16,
                  'given_name': names[0], 'surname': names[1], 'alias': names[2],
                  'person_id_u32': uid, 'id_offsets': [start + 7, end + 10],
                  'unknown_gender_candidate_offset': end + 18,
                  'unknown_gender_candidate_u8': raw[end + 18],
                  'unknown_tail_hex': raw[end:compact_end].hex()}
        if raw[compact_end-5:compact_end] == b'\x02' + struct.pack('<I', uid):
            full, mid = _text(raw, compact_end)
            short, stop = _text(raw, mid)
            if not full or not short:
                raise ValueError('missing detailed person display names')
            record['display_names'] = {'span': [compact_end, stop], 'full': full, 'short': short}
        yield record


def _team_at(raw, lineup):
    stop = lineup[0]['span'][0]
    choices = []
    for pos in range(max(0, stop - 600), stop - 108):
        try:
            name, nxt = _text(raw, pos)
            short, fields = _text(raw, nxt)
        except (ValueError, struct.error):
            continue
        if not name or not short or fields + 28 >= stop:
            continue
        ref_count = raw[fields + 27]
        refs = fields + 28
        if not ref_count or refs + ref_count*17 + 76 != stop:
            continue
        offsets = range(refs, refs + ref_count*17, 17)
        if not all(raw[j] == 3 and raw[j+5] == 2 and raw[j+10:j+12] == b'\xff\x02'
                   for j in offsets):
            continue
        choices.append({'name': name, 'short_name': short, 'name_offset': pos,
                        'lineup': lineup, 'unknown_header_hex': raw[fields:refs-1].hex(),
                        'unknown_score_pair_candidate': {
                            'offset': fields+15, 'values': list(struct.unpack_from('<II', raw, fields+15)),
                        },
                        'reference_count_offset': refs - 1,
                        'pre_lineup_references': [{'offset': j, 'reference_u32': _u32(raw, j+6),
                                                   'unknown_record_hex': raw[j:j+17].hex()}
                                                  for j in offsets],
                        'unknown_pre_lineup_span': [refs + ref_count*17, stop]})
    return _one(choices, 'team before lineup')


def _tactics(raw):
    for m in TACTIC.finditer(raw):
        pos = m.start()
        try:
            name, j = _text(raw, m.end())
            if not name or raw[j+30:j+31] != b'\xff':
                continue
            label, k = _text(raw, j+31)
        except (ValueError, struct.error):
            continue
        if k + 4 > len(raw) or not raw[k:k+4].isalpha():
            continue
        slots, slot_end = decode_slot_pairs(raw, k+4, marker=m[1]+b'\0', embedded=True)
        yield {'span': [pos, k+4], 'marker_hex': m[1].hex(), 'tactic_name': name,
               'style_label': label, 'style_code_wire_hex': raw[k:k+4].hex(),
               'unknown_settings_offset': j+12, 'unknown_settings_hex': raw[j+12:j+30].hex(),
               'slot_span': [k+4, slot_end], 'slots': slots}


def _partition(raw, spans):
    """Return sorted non-overlapping spans with opaque filler, retaining all raw bytes."""
    pos = 0
    result = []
    for start, end, kind in sorted(spans) + [(len(raw), len(raw), None)]:
        if not pos <= start <= end <= len(raw):
            raise ValueError('overlapping or out-of-range PKM span')
        if pos < start:
            result.append(('unknown', pos, raw[pos:start]))
        if kind is not None:
            result.append((kind, start, raw[start:end]))
        pos = end
    return result


def decode_pkm(raw: bytes) -> dict:
    if not raw.startswith(MAGIC):
        raise ValueError('unsupported PKM signature')
    first = _one([m.start() for m in re.finditer(INJURY_START, raw)], 'injury table')
    injuries = []
    i = first
    while not raw.startswith(INJURY_SENTINEL, i):
        if raw[i:i+1] != b'\x01':
            raise ValueError(f'invalid injury tag at {i:#x}')
        name, end = _text(raw, i+3)
        if not name or end+5 > len(raw):
            raise ValueError('invalid injury name/trailer')
        injuries.append({'offset': i, 'injury_code_u16': struct.unpack_from('<H', raw, i+1)[0],
                         'name': name, 'unknown_suffix_hex': raw[end:end+5].hex()})
        i = end+5
    sentinel_start = i
    while raw.startswith(INJURY_SENTINEL, i):
        i += len(INJURY_SENTINEL)
    competition_offset = i+23
    competition, after = _text(raw, competition_offset)
    short_competition, comp_end = _text(raw, after)
    build_magic = _one([m.start() for m in re.finditer(rb'FM27\.fm27-dev-', raw)], 'build label')
    build, build_end = _text(raw, build_magic-4)
    if not (comp_end < build_magic < build_end):
        raise ValueError('build label order mismatch')

    people = list(_people(raw))
    runs = []
    for person in people:
        if runs and runs[-1][-1]['span'][1] == person['span'][0]:
            runs[-1].append(person)
        else:
            runs.append([person])
    lineups = [x for x in runs if len(x) == 11]
    if len(lineups) != 2:
        raise ValueError('expected two contiguous XI lineups')
    teams = [_team_at(raw, lineup) for lineup in lineups]
    venues = []
    for pos in range(build_end, teams[0]['name_offset']):
        if raw[pos] != 2:
            continue
        try:
            name, end = _text(raw, pos+9)
        except (ValueError, struct.error):
            continue
        if not name or len(name) < 5:
            continue
        token = raw[pos:end]
        other = raw.find(token, end, teams[0]['name_offset'])
        if other != -1 and not any(pos < p['span'][1] and end > p['span'][0] for p in people):
            venues.append({'name': name, 'span': [pos, end], 'duplicate_span': [other, other+len(token)],
                           'unknown_prefix_hex': token[:9].hex()})
    venue = _one(venues, 'duplicated venue')
    tactics = list(_tactics(raw))
    for index, team in enumerate(teams):
        start = team['lineup'][-1]['span'][1]
        end = teams[index+1]['name_offset'] if index == 0 else len(raw)
        team['post_lineup_person_ids_in_wire_order'] = [p['person_id_u32'] for p in people
                                                       if start <= p['span'][0] < end]
        team['first_embedded_tactic'] = next((t for t in tactics if start <= t['span'][0] < end), None)

    spans = [(0, 6, 'pkm_magic'), (first, sentinel_start, 'injury_dictionary'),
             (sentinel_start, i, 'injury_sentinels'), (competition_offset, comp_end, 'competition_names'),
             (build_magic-4, build_end, 'build_label'), (*venue['span'], 'venue'),
             (*venue['duplicate_span'], 'venue_duplicate')]
    spans += [(*person['span'], 'person_compact_prefix') for person in people]
    spans += [(*person['display_names']['span'], 'person_display_names') for person in people
              if 'display_names' in person]
    spans += [(t['name_offset'], t['unknown_pre_lineup_span'][0], 'club_and_references') for t in teams]
    spans += [(*t['span'], 'embedded_tactic_header') for t in tactics]
    spans += [(*t['slot_span'], 'embedded_tactic_slots') for t in tactics]
    blocks = _partition(raw, spans)
    return {'size_bytes': len(raw), 'unknown_header_prefix_hex': raw[6:32].hex(),
            'build': {'offset': build_magic-4, 'label': build},
            'injury_dictionary': injuries, 'sentinel_count': (i-sentinel_start)//12,
            'competition': {'offset': competition_offset, 'name': competition, 'short_name': short_competition},
            'venue': venue, 'teams': teams, 'people': people, 'embedded_tactics': tactics,
            'blocks': blocks}


def encode_pkm(decoded: dict) -> bytes:
    """Rejoin source blocks losslessly (not a semantic writer)."""
    return b''.join(chunk for _, _, chunk in decoded['blocks'])


def compare_pkm(left: dict, right: dict) -> dict:
    """Match structural anchors across the paired fixtures in both directions."""
    result = {}
    for label, a, b in (('left_to_right', left, right), ('right_to_left', right, left)):
        pairs = []
        for field in ('build', 'competition', 'venue'):
            x, y = (obj[field]['span'][0] if field == 'venue' else obj[field]['offset'] for obj in (a, b))
            pairs.append({'kind': field, 'source': x, 'target': y, 'delta': y-x})
        for i, (t, u) in enumerate(zip(a['teams'], b['teams'])):
            x, y = t['name_offset'], u['name_offset']
            pairs.append({'kind': f'team_{i}', 'source': x, 'target': y, 'delta': y-x})
        result[label] = pairs
    return result
