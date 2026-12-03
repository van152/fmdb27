"""Length-driven decoder for the FM27 official TAC/STRA preset dialect.

Offsets are observational. Unknown bytes are preserved, not assigned enum semantics.
The standalone dialect is distinct from the embedded PKM tactic snapshots.
"""
from __future__ import annotations

import struct

from tac_codec import TAC_MAGIC, STRA_MAGIC, RECORD_MARKER, TacFormatError

# Line buckets inferred from controlled shape comparisons. The wire bits are
# authoritative; paired flank bits and variants are not assigned left/right.
POSITION_FAMILIES = {
    0x0001: 'GK', 0x0004: 'FB', 0x0008: 'FB', 0x0010: 'CB',
    0x0020: 'WB', 0x0040: 'WB', 0x0080: 'DM', 0x0100: 'WM',
    0x0200: 'WM', 0x0400: 'CM', 0x0800: 'WA', 0x1000: 'WA',
    0x2000: 'AM', 0x4000: 'ST',
}


def _need(condition, message):
    if not condition:
        raise TacFormatError(message)


def _take(raw, pos, size):
    _need(0 <= pos <= pos + size <= len(raw), f"truncated field at {pos:#x}")
    return raw[pos:pos + size]


def _text(raw, pos):
    size, = struct.unpack('<I', _take(raw, pos, 4))
    try:
        return _take(raw, pos + 4, size).decode('utf-8'), pos + 4 + size
    except UnicodeDecodeError as exc:
        raise TacFormatError(f'invalid text at {pos:#x}') from exc


def _pack_text(value):
    raw = value.encode('utf-8')
    return struct.pack('<I', len(raw)) + raw


def _read_style(raw, pos, prefix_len=12):
    marker = pos + prefix_len + 18
    block = _take(raw, pos, prefix_len + 19)
    _need(block[-1] == 255, f'missing style label marker at {marker:#x}')
    label, end = _text(raw, marker + 1)
    code = _take(raw, end, 4)
    return {'offset': pos, 'unknown_prefix_hex': block[:prefix_len].hex(),
            'unknown_style_settings_hex': block[prefix_len:-1].hex(),
            'label': label, 'style_code_wire_hex': code.hex(),
            'style_code_reversed_ascii': code[::-1].decode('ascii')}, end + 4


def _read_slot(raw, pos, phase, slot, marker, embedded):
    _need(_take(raw, pos, 3) == marker + b'\x02', f'missing player record at {pos:#x}')
    body = pos + 2
    base, variant, unknown, k1, k2, count = struct.unpack('<HH4B', _take(raw, body + 1, 8))
    blocks = [_take(raw, body + 9 + 24*i, 24) for i in range(count)]
    _need((embedded or count > 0) and all(x[22] == 255 for x in blocks), f'bad subrecord at {pos:#x}')
    tailpos = body + 9 + 24*count
    end = tailpos + 15 + (phase == 'oop')
    result = {'record_span': [pos, end], 'position_offset': body + 1,
              'position_code': [base, variant],
              'position_family_inferred': POSITION_FAMILIES.get(base), 'unknown_u8': unknown,
              'unknown_header_u8': [k1, k2],
              'unknown_subrecords_hex': [x.hex() for x in blocks],
              'unknown_suffix_hex': _take(raw, tailpos, 15).hex()}
    if phase == 'oop':
        ordinal = _take(raw, end - 1, 1)[0]
        _need(embedded or ordinal == slot, f'slot ordinal mismatch at {end - 1:#x}')
        result['slot_index_u8'] = ordinal
    return result, end


def decode_slot_pairs(raw: bytes, pos: int, *, marker=RECORD_MARKER, embedded=False):
    """Read the 22 records shared by standalone presets and embedded snapshots."""
    slots = []
    for slot in range(11):
        ip, pos = _read_slot(raw, pos, 'ip', slot, marker, embedded)
        oop, pos = _read_slot(raw, pos, 'oop', slot, marker, embedded)
        slots.append({'index': slot, 'ip': ip, 'oop': oop})
    _need(sorted(slot['oop']['slot_index_u8'] for slot in slots) == list(range(11)),
          'OOP ordinal set is not a permutation of 0..10')
    return slots, pos


def decode_tac_semantic(raw: bytes) -> dict:
    """Decode names, style block, eleven IP/OOP slot pairs and opaque suffix."""
    if raw.startswith(STRA_MAGIC):
        prefix_len = 8 if raw[6:8] == RECORD_MARKER else 14
        style, pos = _read_style(raw, 6, prefix_len)
        _need(pos == len(raw), 'unexpected STRA trailer bytes')
        return {'format': 'stra', 'style': style}
    _need(raw.startswith(TAC_MAGIC), 'not a TAC/STRA stream')
    _need(_take(raw, 9, 7) == b'D\0\x1a\x08\x03\x00\x02', 'unsupported TAC header')
    name, pos = _text(raw, 16)
    style, pos = _read_style(raw, pos)
    slots, pos = decode_slot_pairs(raw, pos)
    return {'format': 'tac', 'unknown_prologue_hex': raw[6:9].hex(),
            'tactic_name': name, 'style': style, 'slots': slots,
            'opaque_tail': {'offset': pos, 'unknown_hex': raw[pos:].hex()}}


def _hex_size(value, size):
    raw = bytes.fromhex(value)
    _need(len(raw) == size, f'expected {size} bytes')
    return raw


def _write_style(obj, prefix_len=12):
    return (_hex_size(obj['unknown_prefix_hex'], prefix_len) +
            _hex_size(obj['unknown_style_settings_hex'], 18) + b'\xff' +
            _pack_text(obj['label']) + _hex_size(obj['style_code_wire_hex'], 4))


def encode_tac_semantic(obj: dict) -> bytes:
    """Rebuild from semantic fields and unknown bytes; recompute lengths/counts.

    Offset/reversed-ASCII annotations are derived, not inputs. Slot position
    codes and text fields are editable; no runtime acceptance is implied.
    """
    if obj['format'] == 'stra':
        style = obj['style']
        prefix_len = 8 if bytes.fromhex(style['unknown_prefix_hex']).startswith(RECORD_MARKER) else 14
        out = STRA_MAGIC + _write_style(style, prefix_len)
    else:
        _need(obj['format'] == 'tac' and len(obj['slots']) == 11, 'expected 11 TAC slots')
        buf = bytearray(TAC_MAGIC + _hex_size(obj['unknown_prologue_hex'], 3) +
                        RECORD_MARKER + b'\x1a\x08\x03\x00\x02' +
                        _pack_text(obj['tactic_name']) + _write_style(obj['style']))
        for ordinal, slot in enumerate(obj['slots']):
            _need(slot['index'] == ordinal, 'invalid slot order')
            for phase in ('ip', 'oop'):
                r = slot[phase]
                blocks = r['unknown_subrecords_hex']
                buf += RECORD_MARKER + b'\x02' + struct.pack(
                    '<HH4B', *r['position_code'], r['unknown_u8'],
                    *r['unknown_header_u8'], len(blocks))
                buf += b''.join(_hex_size(item, 24) for item in blocks)
                buf += _hex_size(r['unknown_suffix_hex'], 15)
                if phase == 'oop':
                    buf += bytes([r['slot_index_u8']])
        buf += bytes.fromhex(obj['opaque_tail']['unknown_hex'])
        out = bytes(buf)
    decode_tac_semantic(out)
    return out


def formation_signature(obj: dict, phase: str) -> tuple[tuple[int, int], ...]:
    """Order-independent position multiset; train name mapping from the corpus."""
    return tuple(sorted(tuple(slot[phase]['position_code']) for slot in obj['slots']))
