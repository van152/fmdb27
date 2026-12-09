"""Placeholder id-provider demo for editor_gen --id-provider.

Contract (same as the generated per-preset faithful providers, see
reports/editor_gen/PRESET_CONVERSION.md):

    provide(kind: str, context: dict) -> str | int

`kind` is the generate_id kind requested by the spec node:
  competition_uid, competition_dbid, stage_name_dbid, nation_nnats.
`context` carries editor_gen's traversal state (mode, parent_tag,
parent_id, node_tag, node_id); repeated requests for the same
(kind | parent_id | node_id) key arrive in document order.

This demo ALLOCATES placeholder ids from clearly-marked reserved ranges
instead of returning the preset's recorded official references. The values
are NOT real database ids and must be treated as substitution slots - a
total-assembly layer would replace them with ids allocated from its own DB
snapshot (or keep the faithful per-preset provider). Reserved ranges here
are chosen inside the 3.0e9-3.1e9 window, far away from observed official
DB id families (11, 130xxxx, 200xxxxxxx, ...).
"""

RANGES = {
    "competition_uid": 3_001_000_000,     # +n per call
    "competition_dbid": 3_002_000_000,
    "stage_name_dbid": 3_003_000_000,
    "nation_nnats": 3_004_000_000,
}

_cursor: dict[str, int] = {}


def provide(kind, context):
    base = RANGES.get(kind)
    if base is None:
        raise ValueError(
            f"unknown generate_id kind {kind!r}; extend RANGES or use the "
            "faithful per-preset provider")
    key = f"{kind}|{context.get('parent_id') or ''}|{context.get('node_id') or ''}"
    index = _cursor.get(key, 0)
    _cursor[key] = index + 1
    return base + index
