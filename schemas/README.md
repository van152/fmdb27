# Metadata-only schema export

This directory contains structural metadata derived from the project's FM27
schema reports and selected rule/league dictionary outputs. It contains **no
game archives, SQLite databases, localization dumps, sample database rows,
executable code, decompiler output, reader excerpts, or long game text**.

## Provenance and layout

- `ext2_master_l3_schema/` and `fm27_field_dictionary/` split the two large
  source reports into a `manifest.json`, bounded `tables/*.json` modules and,
  where needed, bounded `metadata/*.json` chunks. Manifests record the original
  output name, table keys and part order.
- `w5_02_rule_group_dictionary/` contains structural rule declarations, field
  labels, enum identifiers and integer mappings. Observed competition samples,
  usage samples and editor hints are omitted.
- `fmf_basic_instance_schema.json` contains only observed parent paths, field IDs
  and XML tags from a user-supplied official `basic comps.fmf`. It powers the
  XML-first validator and contains no XML content or game text.
- `w5_03_league_db_changes_dictionary.json`, `ext3_hard_enums_l3.json` and
  `ext2_fm27_new_fields.json` are smaller standalone metadata modules.
- JSON modules use UTF-8, sorted keys and compact deterministic serialization.
  Every module is kept well below the 10 MiB repository limit.

Only field names/labels, 4CC values, types, enum/integer mappings, offsets,
virtual addresses and structural counts are retained. Personal paths and real
sample identities are removed. Numbers that describe observed row counts are
structural statistics, not exported records.

## Rebuild full local reports

From the repository root:

```sh
python -B scripts/rebuild_schemas.py
# or select another writable directory
python -B scripts/rebuild_schemas.py --output /path/to/output
```

The default output is `.work/rebuilt/`. The command deterministically recreates:

- `ext2_master_l3_schema.json`
- `fm27_field_dictionary.json`
- `w5_02_rule_group_dictionary.json`

These rebuilt files are local working products and are not required to import
the modules. Python tools can use `scripts/schema_loader.py` or
`scripts/rebuild_schemas.load_report()` directly.

## Optional BYOG evidence

Some legacy report builders also accept an external editor schema index and
FM24/FM27 comparison reports. Those inputs are intentionally not bundled.
Configure `FM27_EXTERNAL_DIR` (or the specific optional paths documented in
`scripts/fm27_config.py`) with your own legally obtained metadata, or run the
appropriate rebuild step into `.work/` first. `--help` and offline codecs work
without these inputs; operations that need absent evidence fail explicitly.
