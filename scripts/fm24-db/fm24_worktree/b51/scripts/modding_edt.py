#!/usr/bin/env python3
"""Parser / emitter / round-trip tool for the FM24 ``.edt``/``.ddt`` plaintext
editor-data ("extra files") format.

Scope of this module
--------------------
- Parse every shipped game file under ``data/database/db/{2400,2430}/edt/permanent/``
  (12 ``.edt`` + ``.ddt`` files) losslessly, including byte-exact re-emission.
- Emit new/modified records in the canonical style observed in the corpus.
- Self-test (``--selftest``): lossless round-trip of the whole official corpus,
  plus a canonical round-trip and an edit demo derived from the
  ``batch_corner_stands`` intent (see EDT_FORMAT.md for the feasibility verdict).

Grammar summary (full byte evidence in reports/editor_data/EDT_FORMAT.md)
-------------------------------------------------------------------------
- Files are line-oriented text, ``\\n`` terminated (0 CRLF observed).
- Encoding: UTF-8, optionally with ``EF BB BF`` BOM, or UTF-16LE with ``FF FE``
  BOM (shipped: transfer_embargo.edt is UTF-16LE).
- Lines starting with ``#`` are comments and are preserved verbatim. Commented
  records (``#"CMD" ...``) and ``## Title ##`` headers are just comments.
- Any other non-blank line is a record: whitespace-separated tokens; a token is
  either ``"..."`` quoted (may be unterminated: runs to end of line) or bare.
  Empty quoted tokens (``""``) are legal; adjacent quoted tokens without
  whitespace are separate tokens (evidence: fake.edt line 3, token run
  ``"Jens"`` followed immediately by empty ``""``).
- Record shape: first token = command (e.g. ``"SUGAR_DADDY"``), optionally a
  subcommand token (``"BAN" "DONT_REGISTER"``), then arguments. Commands
  resolve targets by club/person *name* or by decimal unique id, including the
  ``"ID-Name"`` composite form (``"602-Arse"``).
- The official command vocabulary is a fixed enum inside fm.exe (112 enum
  assignments recovered at 0x142300000-0x142350000); .edt is NOT a generic
  field-update format like editor db_changes.

Only reads the game directory; all writes stay in the workspace. Run with
``python -I``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EDT_ROOT = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db"
)
DEFAULT_VERSIONS = ("2400", "2430")

UTF8_BOM = b"\xef\xbb\xbf"
UTF16LE_BOM = b"\xff\xfe"


def decode_source(data: bytes) -> tuple[str, str]:
    """Return (text, encoding_name) for a .edt/.ddt payload."""
    if data.startswith(UTF16LE_BOM):
        return data.decode("utf-16"), "utf-16"
    if data.startswith(UTF8_BOM):
        return data.decode("utf-8-sig"), "utf-8-sig"
    return data.decode("utf-8"), "utf-8"


def encode_source(text: str, encoding: str) -> bytes:
    return text.encode(encoding)


class Token:
    """One whitespace-delimited record token, quote-kind preserving."""

    __slots__ = ("kind", "value", "terminated")

    def __init__(self, kind: str, value: str, terminated: bool = True):
        self.kind = kind  # 'quoted' | 'bare'
        self.value = value
        self.terminated = terminated  # False = quote ran to end of line

    def to_raw(self) -> str:
        if self.kind == "quoted":
            return '"' + self.value + ('"' if self.terminated else "")
        return self.value

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Token)
            and self.kind == other.kind
            and self.value == other.value
            and self.terminated == other.terminated
        )

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"Token({self.kind!r}, {self.value!r}, term={self.terminated})"


def tokenize_record(line: str) -> list[Token]:
    """Split a record line into tokens, honouring quotes.

    - Whitespace (space/tab) separates tokens.
    - A ``"`` starts a quoted token running to the next ``"``; if none, it runs
      to end of line (terminated=False). Adjacent quoted tokens with no
      whitespace between them are separate tokens.
    - Any other run of non-whitespace characters is a bare token; a bare token
      ends at whitespace or at a ``"`` which then starts a quoted token.
    """
    tokens: list[Token] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch in " \t":
            i += 1
            continue
        if ch == '"':
            end = line.find('"', i + 1)
            if end == -1:
                tokens.append(Token("quoted", line[i + 1 :], False))
                return tokens
            tokens.append(Token("quoted", line[i + 1 : end], True))
            i = end + 1
            continue
        j = i
        while j < n and line[j] not in ' \t"':
            j += 1
        tokens.append(Token("bare", line[i:j], True))
        i = j
    return tokens


class Item:
    """One parsed line: comment, blank or record."""

    __slots__ = ("kind", "raw", "tokens")

    def __init__(self, kind: str, raw: str, tokens: list[Token] | None = None):
        self.kind = kind  # 'comment' | 'blank' | 'record'
        self.raw = raw  # original text without trailing '\n'
        self.tokens = tokens

    @property
    def command(self) -> str | None:
        if self.kind == "record" and self.tokens:
            return self.tokens[0].value
        return None

    @property
    def args(self) -> list[Token]:
        return self.tokens[1:] if self.kind == "record" else []


class EdtDocument:
    """A parsed .edt/.ddt file: items plus source encoding/BOM metadata."""

    def __init__(self, items: list[Item], encoding: str, trailing_newline: bool = True):
        self.items = items
        self.encoding = encoding
        self.trailing_newline = trailing_newline

    def records(self, command: str | None = None) -> Iterator[Item]:
        for item in self.items:
            if item.kind == "record" and (command is None or item.command == command):
                yield item

    def stats(self) -> dict[str, Any]:
        commands: dict[str, int] = {}
        unterminated = 0
        bare = 0
        for item in self.records():
            if item.command is not None:
                commands[item.command] = commands.get(item.command, 0) + 1
            for tok in item.tokens:
                if tok.kind == "quoted" and not tok.terminated:
                    unterminated += 1
                if tok.kind == "bare":
                    bare += 1
        return {
            "lines": len(self.items),
            "records": sum(1 for i in self.items if i.kind == "record"),
            "comments": sum(1 for i in self.items if i.kind == "comment"),
            "blanks": sum(1 for i in self.items if i.kind == "blank"),
            "commands": commands,
            "unterminated_quote_tokens": unterminated,
            "bare_tokens": bare,
        }


def parse_text(text: str, encoding: str) -> EdtDocument:
    trailing_newline = text.endswith("\n")
    body_text = text[:-1] if trailing_newline else text
    items: list[Item] = []
    for line in body_text.split("\n"):
        body = line[:-1] if line.endswith("\r") else line
        stripped = body.lstrip()
        if not stripped:
            items.append(Item("blank", body))
        elif stripped.startswith("#"):
            items.append(Item("comment", body))
        else:
            items.append(Item("record", body, tokenize_record(body)))
    return EdtDocument(items, encoding, trailing_newline)


def parse_file(path: str | Path) -> EdtDocument:
    data = Path(path).read_bytes()
    text, encoding = decode_source(data)
    return parse_text(text, encoding)


def render_item(item: Item, canonical: bool) -> str:
    if item.kind in ("comment", "blank") or not canonical:
        return item.raw
    return " ".join(tok.to_raw() for tok in item.tokens)


def render_document(doc: EdtDocument, canonical: bool = False) -> str:
    body = "\n".join(render_item(item, canonical) for item in doc.items)
    return body + "\n" if doc.trailing_newline else body


def token_is_emittable(value: str) -> bool:
    """A value we can emit without inventing escape semantics.

    The corpus has no escape mechanism; a value containing '"' or newlines
    cannot be represented safely, so the emitter refuses it.
    """
    return '"' not in value and "\n" not in value and "\r" not in value


def emit_record(command: str, args: list[str]) -> str:
    """Canonical record line: every token double-quoted, single-space joined.

    This is the style used by the majority of the shipped corpus (e.g.
    sugardaddy.edt, eng_youth_grades.edt) and is unambiguous under the reader.
    """
    values = [command, *args]
    for v in values:
        if not token_is_emittable(v):
            raise ValueError(f"value cannot be represented in .edt: {v!r}")
    return " ".join('"' + v + '"' for v in values)


def make_document(records: list[tuple[str, list[str]]], header: list[str] | None = None) -> EdtDocument:
    """Build a new UTF-8 (no BOM) document from canonical records."""
    items: list[Item] = []
    for line in header or []:
        items.append(Item("comment", line))
    for command, args in records:
        items.append(Item("record", emit_record(command, args), tokenize_record(emit_record(command, args))))
    return EdtDocument(items, "utf-8")


# --------------------------------------------------------------------------
# Fm.exe command vocabulary (L3 evidence, see EDT_FORMAT.md for derivation)
# --------------------------------------------------------------------------

FM_EXE_COMMAND_ENUM = {
    3: "FUTURE_TRANSFER", 5: "GROUND_SHARE", 8: "BAN", 9: "STADIUM_MOVE",
    10: "SWAP_TEAMS", 11: "BOOST_TEAM", 12: "RETAIN_PLAYERS", 13: "CANNOT_FLY",
    14: "RETIRED_SQUAD_NUMBER", 15: "RETAIN_NATION_PLAYERS",
    16: "STADIUM_CHANGE_FOR_COMP", 17: "TRANSFER_EMBARGO",
    18: "TRANSFER_EMBARGO_AGE_RESTRICTION", 19: "START_IN_ADMIN",
    20: "FUTURE_REGEN", 21: "DETAILED_FUTURE_REGEN", 22: "BOARD_TAKEOVER",
    23: "NO_RICH_INDIVIDUAL_TAKEOVER", 24: "NO_CONSORTIUM_TAKEOVER",
    25: "NO_PLC_TAKEOVER", 26: "NO_FANS_TRUST_TAKEOVER",
    27: "NO_LOCAL_BUSINESSMAN_TAKEOVER", 28: "STADIUM_CAPACITY_CHANGE",
    29: "NAME_CHANGE", 30: "GENDER_CHANGE", 31: "FAKE_NATIONAL_TEAM",
    32: "CHANGE_PLAYER_NAME", 33: "LONG_NAME_CHANGE", 34: "SHORT_NAME_CHANGE",
    35: "COLOUR_CHANGE", 36: "AVERAGE_POINTS_1/2/3", 37: "WEIGHTING",
    38: "POTENTIAL_TARGET", 39: "MANAGER_PLAYER_PREFERENCE", 40: "JOB_WEIGHTING",
    41: "MATCH_BAN", 42: "RANDOMISE_TEAM", 43: "SET_INTERNATIONAL_PLAYER",
    44: "PLAY_COMPETITION", 45: "STADIUM_CHANGE_FOR_MATCH", 47: "DRAFT_TRANSFER",
    49: "POSITIVE_ADJECTIVES", 50: "NEGATIVE_ADJECTIVES", 51: "NEW_CLUB_LINK",
    52: "CLUB_CUP_YEAR_POINTS", 53: "STADIUM_CHANGE_FOR_COMP_AND_YEAR/BETWEEN_DATES",
    54: "STADIUM_MOVE_WITH_TEMP_STADIUM", 55: "DEBUG_MODE",
    56: "DISABLE_PLAYER_PICS", 57: "SUMMED_POINTS_1", 58: "MLS_TRADE_SLOTS",
    59: "MLS_GENERAL_ALLOCATION_MONEY", 60: "MLS_EXTRA_DP_SLOT",
    61: "OTHER_DIVISION_LAST_POSITION", 62: "STADIUM_MOVE(RENT)",
    63: "LIKELY_PRE_SEASON_FRIENDLY", 64: "POST_COMPETITION_VACATION",
    65: "STADIUM_CHANGE_FOR_COMP_AND_STAGE", 66: "PLAY_BEHIND_CLOSED_DOORS",
    67: "STADIUM_CHANGE_FOR_MATCH_BETWEEN_DATES",
    68: "STARTING_PLAYER_UNHAPPINESS", 69: "STARTING_EPPP_CATEGORY",
    70: "PERSON_FIRST_NAME_END_CHANGE", 71: "PERSON_SECOND_NAME_END_CHANGE",
    72: "SPECIAL_SEASON_TICKET_PRICE", 73: "STADIUM_MOVE_LIKELIHOOD",
    74: "OTHER_NATION_CAPS", 75: "FFP_STARTING_AMOUNT_TO_INCLUDE",
    76: "3LETTER_NAME_CHANGE", 77: "6LETTER_NAME_CHANGE", 78: "FFP_EMBARGO",
    79: "ATTACHED_PLAYER_EMBARGO", 80: "BLOCKED_NAME",
    81: "STADIUM_CHANGE_FOR_COMP_STAGE_AND_YEAR", 82: "FORCE_STADIUM_TEMPLATE",
    83: "FFP_CONTINENTAL_FINE", 84: "FFP_BOARD_TAKEOVER",
    85: "PLAYER_ON_LOAN_WITH_SPECIAL_CONTRACT_TYPE", 86: "FAMOUS_SQUAD_NUMBER",
    87: "TRAINING_STADIUM_CHANGE", 88: "YOUTH_STADIUM_CHANGE",
    89: "RESERVE_STADIUM_CHANGE", 90: "MLS_TARGETED_ALLOCATION_MONEY",
    91: "BLOCKED_TEAM_NAME", 92: "FANTASY_DRAFT_MANAGER",
    93: "MLS_AMOUNT_PLAYER_SALARY_CAP_PURCHASED_WITH_GENERAL_ALLOCATION_MONEY",
    94: "ITALIAN_SERIE_A_CLUB_WITH_NON_EU_SLOT_FREED_UP",
    95: "FANTASY_DRAFT_MANAGER_HAIR",
    96: "ITALIAN_SERIE_A_CLUB_NUMBER_NON_EU_SLOTS_FOR_STARTING_SEASON",
    97: "SI_FUTURE_REGEN", 98: "SI_DETAILED_FUTURE_REGEN",
    99: "STARTING_SUPPORT_STAFF", 100: "SWEAR_WORD",
    101: "CRT_DEFAULT_TEAM_TO_MANAGER", 102: "SAVED_TEAM_FROM_RELEGATION",
    103: "NATION_COMPETITION_REPUTATION_OVERRIDE", 104: "PLAYING_TIME",
    105: "PLAYING_HISTORY", 106: "SHORT_GENDER_CHANGE", 107: "LONG_GENDER_CHANGE",
    108: "DELETE_PERSON", 109: "CONTINENTAL_NAME_CHANGE", 110: "PLATFORM",
    113: "PLURAL_GENDER_CHANGE", 114: "ESC_PLAYER_INFO",
    115: "ITALIAN_SERIE_A_CLUB_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT",
    116: "ROLL_BACK_TRANSFERS_TO_DATE", 117: "SET_CLUB_PLAYER",
    118: "ALT_3LETTER_NAME_CHANGE",
}


# --------------------------------------------------------------------------
# Selftest / demo
# --------------------------------------------------------------------------

def corpus_files(db_root: Path, versions: tuple[str, ...]) -> list[Path]:
    out = []
    for v in versions:
        edt_dir = db_root / v / "edt" / "permanent"
        if edt_dir.is_dir():
            out.extend(sorted(edt_dir.iterdir()))
    return out


def selftest(db_root: Path, versions: tuple[str, ...]) -> dict[str, Any]:
    results = []
    for path in corpus_files(db_root, versions):
        original = path.read_bytes()
        doc = parse_file(path)
        # (a) lossless re-emission: reuse raw lines + original encoding/BOM.
        lossless = encode_source(render_document(doc, canonical=False), doc.encoding)
        # (b) canonical round-trip: canonical bytes parse back to identical
        #     token structure.
        canonical_text = render_document(doc, canonical=True)
        reparsed = parse_text(canonical_text, doc.encoding)
        same_structure = len(reparsed.items) == len(doc.items) and all(
            a.kind == b.kind and (a.tokens == b.tokens if a.kind == "record" else True)
            for a, b in zip(reparsed.items, doc.items)
        )
        canonical_lossless = canonical_text.encode(doc.encoding) == original
        results.append({
            "file": str(path),
            "bytes": len(original),
            "lossless_reemit_exact": lossless == original,
            "canonical_reemit_exact": canonical_lossless,
            "canonical_reparse_structure_equal": same_structure,
            "stats": doc.stats(),
        })
    ok = all(r["lossless_reemit_exact"] and r["canonical_reparse_structure_equal"] for r in results)
    return {"files": results, "all_lossless_and_structural": ok}


def emit_demo(db_root: Path, out_dir: Path) -> dict[str, Any]:
    """Emit the batch_corner_stands single Ssds intent in .edt form.

    Feasibility verdict (see EDT_FORMAT.md): a slot-level Ssds update
    (indx/exis/capc/seat per stand) has NO equivalent .edt command - the
    official command enum contains stadium-level commands only
    (STADIUM_CAPACITY_CHANGE etc.). This demo therefore emits:

    - the exact intent as a commented record block (documentation payload), and
    - the nearest legally-expressible proxy record, STADIUM_CAPACITY_CHANGE
      with the officially documented shape "Stadium" "DD/MM/YYYY" capacity,
      marked as an approximation that loses per-stand slot data.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    header = [
        "## modding_edt.py demo - batch_corner_stands intent translated to .edt ##",
        "#",
        "# Original intent (editor db_changes, property Ssds=0x53736473, table 21):",
        '#   stadium db_unique_id 100107235197429504 (dbid 23318212, row 18795)',
        '#   lsop=1 slot update: indx=7 exis=true capc=600 seat=true',
        "#",
        "# Verdict: NOT faithfully expressible as .edt. The fm.exe command enum",
        "# has no per-stand command; the closest stadium-level command is",
        '# "STADIUM_CAPACITY_CHANGE" "Stadium Name" "DD/MM/YYYY" capacity',
        "# (community-documented shape; per-stand indx/exis/seat data is lost).",
        "# The active line below is therefore an APPROXIMATION, not an equivalent.",
        "# Load acceptance by fm.exe is untested (L4): this file was never loaded",
        "# by the game.",
    ]
    doc = make_document(
        [
            ("STADIUM_CAPACITY_CHANGE", ["23318212", "01/07/2024", "600"]),
        ],
        header=header,
    )
    # Round-trip the emitted demo through our own reader.
    reparsed = parse_text(render_document(doc), doc.encoding)
    ok = [i.command for i in reparsed.records()] == ["STADIUM_CAPACITY_CHANGE"]
    out = out_dir / "ssds_corner_add_proxy.edt"
    out.write_bytes(encode_source(render_document(doc), doc.encoding))
    return {
        "written": str(out),
        "self_parse_commands": [i.command for i in reparsed.records()],
        "self_parse_ok": ok,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db-root", type=Path, default=DEFAULT_EDT_ROOT)
    parser.add_argument("--versions", nargs="*", default=list(DEFAULT_VERSIONS))
    parser.add_argument("--stats", action="store_true", help="corpus statistics only")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--emit-demo", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    report: dict[str, Any] = {}
    if args.stats:
        report["corpus"] = [
            {"file": str(p), **parse_file(p).stats()}
            for p in corpus_files(Path(args.db_root), tuple(args.versions))
        ]
    if args.selftest:
        report["selftest"] = selftest(Path(args.db_root), tuple(args.versions))
    if args.emit_demo:
        report["demo"] = emit_demo(
            Path(args.db_root), ROOT / "reports" / "editor_data" / "edt_emit_demo"
        )

    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.output:
        out = Path(args.output).expanduser().resolve()
        try:
            out.relative_to(ROOT.resolve())
        except ValueError:
            raise SystemExit(f"output must remain in workspace {ROOT}: {out}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"WROTE {out}")
    else:
        print(text[:30000])
    return 0 if report.get("selftest", {"all_lossless_and_structural": True})["all_lossless_and_structural"] else 1


if __name__ == "__main__":
    sys.exit(main())
