#!/usr/bin/env python3
"""Generate the small editor-XML fixtures used by editor_preflight.py --self-test.

The fixtures live in reports/qa/fixtures/preflight_xml/ and are committed to git
so the regression item `preflight_xml` never depends on the user's Documents
folder or on tmp_* scratch space.

Every fixture is hand-written editor-data XML in exactly the syntax the real
editor emits (verified against the user's own archives: same element names, same
`property` fourcc-as-unsigned encoding, same nested `new_value`/`olvl` records).
Each rule fixture contains exactly one violating change, so the self-test can
assert "this fixture must raise this rule id and nothing else".

Usage:
    python -I scripts/make_preflight_xml_fixtures.py            # write fixtures
    python -I scripts/make_preflight_xml_fixtures.py --check    # verify in sync
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "qa" / "fixtures" / "preflight_xml"
MATRIX_PATH = OUT_DIR / "EXPECTED_MATRIX.json"

# Editor XML names the numeric `property` fourcc directly, so fixtures spell the
# codes out. These are the fourccs observed in the user's own archives.
def _fourcc(text: str) -> int:
    return int.from_bytes(text.encode("ascii"), "big")


CLUB, STADIUM, PERSON, NATION = 3, 21, 1, 10
CALT, SSDS, DELE = _fourcc("Calt"), _fourcc("Ssds"), _fourcc("DELE")
ADDR = _fourcc("ADDR")
CATE, CMID, STDT, ENDT = _fourcc("cate"), _fourcc("cmid"), _fourcc("stdt"), _fourcc("endt")
CAPC, SAGE, IDX = _fourcc("capc"), _fourcc("sage"), _fourcc("indx")
NWVL, VALU = _fourcc("nwvl"), _fourcc("valu")
VERSION, RANDOM = 3569, 515918611
CLUB_ID, STADIUM_ID = 8599598274713217297, 99543361825908265


def header(file_type: str = "club") -> str:
    return (
        "<record>\n"
        '\t<list id="verf"/>\n'
        '\t<list id="files">\n'
        "\t\t<record>\n"
        f'\t\t\t<string id="file_type" value="{file_type}"/>\n'
        '\t\t\t<integer id="branch" value="0"/>\n'
        '\t\t\t<integer id="version" value="1"/>\n'
        "\t\t</record>\n"
        "\t</list>\n"
    )


def scalar_row(table: int, dbid: int, prop: int, value_xml: str, *,
               version: int = VERSION, random_id: int = RANDOM) -> str:
    """One direct scalar change row (editor writes new_value as a plain value)."""
    return (
        "\t\t<record>\n"
        f'\t\t\t<integer id="database_table_type" value="{table}"/>\n'
        f'\t\t\t<large id="db_unique_id" value="{dbid}"/>\n'
        f'\t\t\t<unsigned id="property" value="{prop}"/>\n'
        f"\t\t\t{value_xml}\n"
        f'\t\t\t<integer id="version" value="{version}"/>\n'
        f'\t\t\t<integer id="db_random_id" value="{random_id}"/>\n'
        "\t\t</record>\n"
    )


def record_value(*inner: str, indent: int = 3) -> str:
    pad = "\t" * indent
    body = "".join(f"{pad}{line}\n" for line in inner)
    return f'{pad}<record id="new_value">\n{body}{pad}</record>'


def item_change(marker: int, value_xml: str, *, lsop: int | None = 1,
                olvl: list[str] | None = None, marker_id: str = "id") -> str:
    """Nested list/detail change: new_value = {id=<field fourcc>, value=..., lsop=...}."""
    inner = [f'<unsigned id="{marker_id}" value="{marker}"/>', value_xml]
    if lsop is not None:
        inner.append(f'<integer id="lsop" value="{lsop}"/>')
    if olvl is not None:
        snapshot = "".join(f"\t\t\t\t\t{line}\n" for line in olvl)
        inner.append(f'<record id="olvl">\n{snapshot}\t\t\t\t</record>')
    return record_value(*inner)


def archive(*rows: str, file_type: str = "club") -> str:
    body = "".join(rows)
    return header(file_type) + '\t<list id="db_changes">\n' + body + "\t</list>\n</record>\n"


# ---------------------------------------------------------------- fixtures

def fixture_clean() -> str:
    """No violations. Doubles as the --self-test baseline archive.

    Covers the positive side of every rule: a valid enum item edit, a valid
    schema-range value, a valid date window, a valid ADDR record opcode, a valid
    DELE delete marker, a valid lsop=1 item insert (with snapshot), a valid
    Ssds item update that is *not* a forbidden add, and a foreign reference that
    resolves against the supplied ID index.

    Two details are load-bearing and were wrong once:

    * date pairs must carry the *sortable* value the rules actually read, i.e. an
      integer new_value; a bare <date> wire value is opaque (0x20) and would be
      skipped instead of judged, which made this "positive case" vacuous;
    * the reference case needs an entity whose field resolves to a single target
      table, otherwise the rule stays gated and never evaluates.
    """
    return archive(
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(CATE, '<integer id="value" value="2"/>',
                               olvl=['<integer id="year" value="2024"/>',
                                     '<integer id="cmid" value="123"/>'])),
        # Valid date window: start < end, both sortable (this is what the rule reads).
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(STDT, '<integer id="value" value="20240101"/>',
                               olvl=['<integer id="year" value="2024"/>'])),
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(ENDT, '<integer id="value" value="20250630"/>',
                               olvl=['<integer id="year" value="2024"/>'])),
        # Valid foreign reference: club.Calt.cmid -> competition 123 (in known_ids).
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(CMID, '<integer id="value" value="123"/>',
                               olvl=['<integer id="cmid" value="456"/>'])),
        scalar_row(STADIUM, STADIUM_ID, SSDS,
                   '<record id="new_value">\n'
                   f'\t\t\t\t<unsigned id="id" value="{NWVL}"/>\n'
                   '\t\t\t\t<record id="value">\n'
                   f'\t\t\t\t\t<unsigned id="id" value="{IDX}"/>\n'
                   '\t\t\t\t\t<integer id="index" value="3"/>\n'
                   '\t\t\t\t\t<integer id="capc" value="1200"/>\n'
                   '\t\t\t\t\t<boolean id="exists" value="true"/>\n'
                   '\t\t\t\t</record>\n'
                   '\t\t\t\t<integer id="lsop" value="0"/>\n'
                   '\t\t\t</record>'),
        scalar_row(CLUB, 12345678901234, ADDR,
                   '<record id="new_value">\n'
                   f'\t\t\t\t<unsigned id="id" value="{NWVL}"/>\n'
                   '\t\t\t\t<integer id="database_table_type" value="25"/>\n'
                   '\t\t\t\t<integer id="dcty" value="0"/>\n'
                   '\t\t\t\t<large id="db_unique_id" value="821952632447485018"/>\n'
                   '\t\t\t</record>'),
        scalar_row(CLUB, 1707158126731105042, DELE,
                   '<boolean id="new_value" value="true"/>'),
    )


def fixture_db_change_shape() -> str:
    """Rule PREFLIGHT-DB-CHANGE-SHAPE: a row missing the required `version` key."""
    return archive(scalar_row(CLUB, CLUB_ID, CALT, '<integer id="new_value" value="7"/>',
                              version=0).replace(
        f'\t\t\t<integer id="version" value="0"/>\n', ""))


def fixture_opcode_shape() -> str:
    """Rule PREFLIGHT-DB-CHANGE-OPCODE-SHAPE: DELE whose delete marker is false."""
    return archive(scalar_row(CLUB, 1707158126731105042, DELE,
                              '<boolean id="new_value" value="false"/>'))


def fixture_lsop_shape() -> str:
    """Rule PREFLIGHT-DB-CHANGE-LSOP-SHAPE: lsop=1 without valu/olvl."""
    inner = [f'<unsigned id="id" value="{CATE}"/>', '<integer id="lsop" value="1"/>']
    return archive(scalar_row(CLUB, CLUB_ID, CALT, record_value(*inner)))


def fixture_duplicate_change() -> str:
    """Rule PREFLIGHT-DUPLICATE-CHANGE: the same change twice, byte-identical."""
    row = scalar_row(CLUB, CLUB_ID, CALT, '<integer id="new_value" value="7"/>')
    return archive(row, row)


def fixture_enum_out_of_range() -> str:
    """Rule PREFLIGHT-ENUM-OUT-OF-RANGE: club.Calt.cate is declared 0..5."""
    return archive(scalar_row(CLUB, CLUB_ID, CALT,
                              item_change(CATE, '<integer id="value" value="99"/>',
                                          olvl=['<integer id="year" value="2024"/>'])))


def fixture_schema_value_range() -> str:
    """Rule PREFLIGHT-SCHEMA-VALUE-RANGE: stadium.Ssds.capc is declared 0..100000."""
    return archive(scalar_row(STADIUM, STADIUM_ID, SSDS,
                              item_change(CAPC, '<integer id="value" value="200000"/>',
                                          lsop=0,
                                          olvl=['<integer id="capc" value="1200"/>'])))


def fixture_dangling_reference() -> str:
    """Rule PREFLIGHT-DANGLING-REFERENCE: club.Calt.cmid points at a missing comp."""
    return archive(scalar_row(CLUB, CLUB_ID, CALT,
                              item_change(CMID, '<integer id="value" value="999"/>',
                                          olvl=['<integer id="cmid" value="123"/>'])))


def fixture_date_reversed() -> str:
    """Rule PREFLIGHT-DATE-START-AFTER-END: start_date > end_date on one club item."""
    return archive(
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(STDT, '<integer id="value" value="20251231"/>',
                               olvl=['<integer id="year" value="2024"/>'])),
        scalar_row(CLUB, CLUB_ID, CALT,
                   item_change(ENDT, '<integer id="value" value="20240101"/>',
                               olvl=['<integer id="year" value="2024"/>'])),
    )


def fixture_ssds_add_forbidden() -> str:
    """Rule PREFLIGHT-SSDS-ADD-FORBIDDEN: stadium.Ssds declares allow_add=false."""
    inner = [
        f'<unsigned id="id" value="{NWVL}"/>',
        '<record id="value">',
        f'\t<unsigned id="id" value="{NWVL}"/>',
        f'\t<record id="new_value">',
        f'\t\t<unsigned id="id" value="{IDX}"/>',
        '\t\t<integer id="index" value="9"/>',
        '\t\t<integer id="capc" value="1500"/>',
        '\t\t<boolean id="exists" value="true"/>',
        "\t</record>",
        "</record>",
        '<integer id="lsop" value="1"/>',
    ]
    return archive(scalar_row(STADIUM, STADIUM_ID, SSDS, record_value(*inner)))


# expected rule -> additional rule ids the fixture structurally must also raise.
# A forbidden Ssds add IS an lsop=1 payload without the required olvl snapshot,
# so the two findings are coupled by construction, not by a fixture mistake.
ALSO_CAUGHT = {"ssds_add_forbidden.xml": ["PREFLIGHT-DB-CHANGE-LSOP-SHAPE"]}

FIXTURES: dict[str, tuple[str, str | None]] = {
    "clean_archive.xml": (fixture_clean, None),
    "db_change_shape.xml": (fixture_db_change_shape, "PREFLIGHT-DB-CHANGE-SHAPE"),
    "opcode_shape.xml": (fixture_opcode_shape, "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE"),
    "lsop_shape.xml": (fixture_lsop_shape, "PREFLIGHT-DB-CHANGE-LSOP-SHAPE"),
    "duplicate_change.xml": (fixture_duplicate_change, "PREFLIGHT-DUPLICATE-CHANGE"),
    "enum_out_of_range.xml": (fixture_enum_out_of_range, "PREFLIGHT-ENUM-OUT-OF-RANGE"),
    "schema_value_range.xml": (fixture_schema_value_range, "PREFLIGHT-SCHEMA-VALUE-RANGE"),
    "dangling_reference.xml": (fixture_dangling_reference, "PREFLIGHT-DANGLING-REFERENCE"),
    "date_reversed.xml": (fixture_date_reversed, "PREFLIGHT-DATE-START-AFTER-END"),
    "ssds_add_forbidden.xml": (fixture_ssds_add_forbidden, "PREFLIGHT-SSDS-ADD-FORBIDDEN"),
}


def render() -> dict[str, str]:
    return {name: builder() for name, (builder, _expected) in FIXTURES.items()}


def matrix() -> dict[str, object]:
    return {
        "tool": "make_preflight_xml_fixtures.py",
        "purpose": "One editor-XML fixture per preflight rule, plus a clean archive that doubles as the --self-test baseline.",
        "route": "editor_xml (editor_preflight.py --xml route)",
        "known_ids": {"competition": [123, 456]},
        "fixtures": [
            {"file": name, "expected_rule": expected,
             "also_caught": ALSO_CAUGHT.get(name, []),
             "case": "valid" if expected is None else "violating"}
            for name, (_builder, expected) in FIXTURES.items()
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="do not write; fail if files on disk differ from the generator")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()
    out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
    rendered = render()
    rendered["EXPECTED_MATRIX.json"] = json.dumps(matrix(), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        drift = [name for name, text in rendered.items()
                 if not (out_dir / name).is_file()
                 or (out_dir / name).read_text(encoding="utf-8") != text]
        if drift:
            print("out of sync:", ", ".join(sorted(drift)), file=sys.stderr)
            print(f"rerun: python -I scripts/make_preflight_xml_fixtures.py", file=sys.stderr)
            return 1
        print(f"{len(rendered)} fixtures in sync with {out_dir}")
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (out_dir / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(rendered)} files to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
