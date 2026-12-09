#!/usr/bin/env python3
"""Evidence-bounded FM27 IP/OOP table access helpers.

This is NOT a full game-logic emulator. It exactly implements only verified
container arithmetic and data extraction. Native scoring/interpolation/phase
transition formulas are deliberately rejected until their machine-code dataflow
is proven, rather than replaced with plausible guesses.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
JSB = ROOT / 'tracks/t01_jsb_core/out/decoded_core/shared__data__simatch.fmf/simatch'
ROLE_STRIDE = 0x58

class UnresolvedNativeFormula(RuntimeError):
    """Raised when a requested quantity has no verified native formula."""

def registry_count(begin: int, end: int, stride: int = ROLE_STRIDE) -> int:
    """Return vector entry count using the native 0x58-byte stride."""
    if end < begin or stride <= 0 or (end - begin) % stride:
        raise ValueError(f'invalid bounds: begin={begin:#x}, end={end:#x}, stride={stride:#x}')
    return (end - begin) // stride

def native_lower_bound(records: list[bytes], key: int) -> int:
    """Lower-bound equivalent for the sorted fixed-stride table at 0xF38470.

    Native code compares the leading u64 of records at a 0x58 stride. The
    caller supplies records already decoded as 0x58-byte entries.
    """
    lo, hi = 0, len(records)
    for i, rec in enumerate(records):
        if len(rec) != ROLE_STRIDE:
            raise ValueError(f'record[{i}] has {len(rec)} bytes, expected {ROLE_STRIDE}')
    while lo < hi:
        mid = (lo + hi) // 2
        value = int.from_bytes(records[mid][:8], 'little')
        if value < key:
            lo = mid + 1
        else:
            hi = mid
    return lo

def load_table(filename: str) -> dict[str, Any]:
    path = JSB / filename
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data.get('data'), dict):
        raise ValueError(f'bad decoded JSB schema: {path}')
    return data

def _walk(node: Any) -> Iterable[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)

def load_oop_attribute_masks() -> list[int]:
    """Return the RolePosition bitmasks explicitly present in the JSB tree."""
    obj = load_table('oop_attributes_scoring.jsb.json')
    return [int(x['RolePosition']) for x in _walk(obj['data'])
            if 'RolePosition' in x and isinstance(x['RolePosition'], (int, float))]

def load_proximity_rows() -> list[dict[str, int]]:
    """Flatten every literal COUPLES row while retaining its nearest Role key.

    Flattening preserves source row values; it does not assign semantics to
    Min/Max units or claim an interpolation equation.
    """
    obj = load_table('oop_pitch_proximity_scores.jsb.json')
    result: list[dict[str, int]] = []
    def visit(node: Any, inherited_role: int | None = None) -> None:
        if isinstance(node, dict):
            role = int(node['Role']) if isinstance(node.get('Role'), (int, float)) else inherited_role
            if isinstance(node.get('COUPLES'), list):
                for row in node['COUPLES']:
                    if isinstance(row, dict) and all(k in row for k in ('Min','Max','Position','Side')):
                        result.append({'Role': role if role is not None else -1,
                                       **{k:int(row[k]) for k in ('Min','Max','Position','Side')}})
                        if 'COUPLES' in row:
                            visit(row, role)
                    else:
                        visit(row, role)
            for k,v in node.items():
                if k != 'COUPLES' and isinstance(v,(dict,list)):
                    visit(v, role)
        elif isinstance(node, list):
            for value in node: visit(value, inherited_role)
    visit(obj['data'])
    return result

def proximity_candidates(role: int, side: int, position: int) -> list[dict[str, int]]:
    """Return matching categorical rows, without inventing a score formula."""
    return [r for r in load_proximity_rows()
            if r['Role'] == role and r['Side'] == side and r['Position'] == position]

def compute_oop_fitness(*_args: Any, **_kwargs: Any) -> float:
    raise UnresolvedNativeFormula(
        'Exact OOP attribute/proximity combination, normalization, rounding, and '
        'position mapping are not proven by available native dataflow. See REPORT.md.')

def transition_ip_oop(*_args: Any, **_kwargs: Any) -> str:
    raise UnresolvedNativeFormula(
        'Possession-change predicates and native-to-3D transition consumer are unresolved.')

def self_test() -> dict[str, Any]:
    attrs = load_oop_attribute_masks()
    rows = load_proximity_rows()
    # The decoded metadata documents 238 and 11,688 records. The decoded
    # structures include top-level nesting, so literal couple count is 2,832.
    assert len(attrs) == 39, f'unexpected RolePosition nodes: {len(attrs)}'
    assert len(rows) == 2832, f'unexpected proximity couple rows: {len(rows)}'
    assert registry_count(0x1000, 0x1000 + 539*ROLE_STRIDE) == 539
    assert registry_count(0x1000, 0x1000 + 23*ROLE_STRIDE) == 23
    ordered = [i.to_bytes(8,'little') + bytes(ROLE_STRIDE-8) for i in (2,5,9,17)]
    assert native_lower_bound(ordered, 9) == 2
    assert native_lower_bound(ordered, 8) == 2
    return {'oop_attribute_roleposition_nodes':len(attrs),
            'proximity_literal_rows':len(rows),
            'role_stride':ROLE_STRIDE, 'helper_tests':'PASS',
            'game_formula':'UNRESOLVED_NOT_EMULATED'}

def main() -> None:
    ap=argparse.ArgumentParser(); ap.add_argument('--self-test',action='store_true'); ap.add_argument('--summary',action='store_true')
    args=ap.parse_args()
    result=self_test()
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
