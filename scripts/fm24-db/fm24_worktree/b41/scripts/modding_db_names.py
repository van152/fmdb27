#!/usr/bin/env python3
"""Read-only FM24 DBID-to-name lookup over the language-resource layers.

Entity display names live in two tad.-v3569 database resources:

- ``lang_update_db.dat`` (db 2430): the language-update layer, 352 entries
  ``lang_update_db/{language_id}_{table_id}.dat`` plus one
  ``{language_id}person_names.dat`` per language. Rows decode exactly with the
  per-table grammars in ``lang_update_layer.py``.
- ``lang_db_2400.dat`` (db 2400, optional): the base language database with the
  same naming scheme and much wider coverage (83,837 Chinese club rows vs
  1,530 in the update layer).

Language ids are the row ordinal of client_db ``table_8`` (the language entity
table); ids 1000000..1000004 are its trailing rows "Latin American",
"Brazilian", "Chinese Simple", "Chinese Traditional", "Usa".

A third, separate layer covers Editor/Game *UI* text (schema translation ids,
e.g. enum value display names): plain-text ``.ltf`` files in the user's
``Documents/Sports Interactive/Football Manager 2024/languages/`` folder, read
by ``modding_ltf.LtfIndex`` (``--ui-lookup``). Its key space is translation
ids, not DBIDs, and it is independent of both binary layers above.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import modding_read_dbdat as dbdat  # noqa: E402
from lang_update_layer import (  # noqa: E402
    LangUpdateLayer,
    ENTITY_TABLES,
    LANGUAGE_LABELS,
    language_label,
)

DEFAULT_DB_DIR = dbdat.DEFAULT_DB_DIR
DEFAULT_STADIUM_IMPROVEMENTS = ROOT / "reports/editor_fmf/dbc_decoded/Stadium improvements.json"
DEFAULT_BASE_LANG_DB_CANDIDATES = (
    ROOT / "input/lang_db_2400.dat",
    DEFAULT_DB_DIR.parent.parent / "2400" / "2400_fm" / "lang_db.dat",
)

# Display preference for a Chinese-environment install: Simplified Chinese
# rows first when they exist, then English, then any other language.
DEFAULT_PREFERENCE: tuple[int, ...] = (1000002, 8, 1000004, 24, 10, 11)


class DatabaseNameIndex:
    """DBID -> localized primary name, merged over both language layers."""

    def __init__(self, db_dir: str | Path | None = None,
                 base_lang_db: str | Path | None = None):
        self.update_layer = LangUpdateLayer(db_dir)
        self.client_path = self.update_layer.client_path
        self.base_layer: LangUpdateLayer | None = None
        if base_lang_db is not None:
            self.base_layer = self._open_base(Path(base_lang_db))
        else:
            for candidate in DEFAULT_BASE_LANG_DB_CANDIDATES:
                if candidate.is_file():
                    try:
                        self.base_layer = self._open_base(candidate)
                        break
                    except (OSError, ValueError, RuntimeError, KeyError):
                        continue
        self._langs: list[int] | None = None
        self._name_maps: dict[str, dict[int, dict[int, dict[str, Any]]]] = {}
        self._ui_index: dict[str, Any] | None = None

    @staticmethod
    def _open_base(path: Path) -> LangUpdateLayer:
        """Wrap a standalone lang_db_2400.dat as a LangUpdateLayer."""
        import modding_read_dbdat as dbdat
        data, layout = dbdat._read_archive(path)
        layer = LangUpdateLayer.__new__(LangUpdateLayer)
        layer.lang_path = path
        layer.client_path = path.parent / "client_db.dat"
        layer.data = data
        layer.layout = layout
        layer._ent = {}
        for e in layout["entries"]:
            name = e["path"].split("/", 1)[-1]  # lang_db/8_3.dat -> 8_3.dat
            layer._ent[f"lang_update_db/{name}"] = e
        layer._client_data = layer._client_layout = None
        layer._allowed = {}
        layer._fixed_records = {}
        layer._t3_names = None
        layer._payloads = {}
        layer._layouts = {}
        layer._row_cache = {}
        layer._langs = None
        return layer

    # ---- language inventory ---------------------------------------
    def language_ids(self) -> list[int]:
        if self._langs is None:
            ids = set(self.update_layer.language_ids())
            if self.base_layer is not None:
                ids |= set(self.base_layer.language_ids())
            self._langs = sorted(ids)
        return self._langs

    def languages(self) -> list[dict[str, Any]]:
        inv = self.update_layer.language_inventory()
        inv_by_id = {x["language_id"]: x for x in inv}
        out = []
        for lid in self.language_ids():
            entry: dict[str, Any] = {
                "language_id": lid,
                "language": language_label(lid),
            }
            if lid in inv_by_id:
                entry["update_layer_tables"] = inv_by_id[lid]["table_payload_sizes"]
                entry["update_layer_person_names_size"] = inv_by_id[lid]["person_names_size"]
            if self.base_layer is not None:
                try:
                    raw = self.base_layer.payload(f"{lid}_3")
                    entry["base_lang_db_club_records"] = struct.unpack_from("<I", raw, 8)[0]
                except (KeyError, OSError, ValueError):
                    entry["base_lang_db_club_records"] = None
            out.append(entry)
        return out

    # ---- name rows ------------------------------------------------
    def entity_name_map(self, entity: str) -> dict[int, dict[int, dict[str, Any]]]:
        """dbid -> {language_id: name info}, merged over both layers.

        Update-layer rows take precedence over base rows for the same
        (dbid, language) because the update layer is the newer database.
        Club keys in the lang layers are the club-uid id space, not the
        client table_3 duni; for clubs this map is keyed by uid and
        ``club_lookup`` performs the name join to client dbids.
        """
        if entity in self._name_maps:
            return self._name_maps[entity]
        table = ENTITY_TABLES[entity]["table"]
        result: dict[int, dict[int, dict[str, Any]]] = {}
        for lid in self.language_ids():
            try:
                rows = self.update_layer.rows_for(lid, table)
            except (KeyError, OSError, ValueError):
                rows = []
            for row in rows:
                if row.get("primary"):
                    result.setdefault(row["dbid"], {})[lid] = {
                        "text": row["primary"],
                        "language_id": lid,
                        "language": language_label(lid),
                        "source": "lang_update_db",
                    }
            if self.base_layer is not None:
                try:
                    brows = self.base_layer.rows_for(lid, table)
                except (KeyError, OSError, ValueError):
                    brows = []
                for row in brows:
                    if row.get("primary"):
                        result.setdefault(row["dbid"], {}).setdefault(lid, {
                            "text": row["primary"],
                            "language_id": lid,
                            "language": language_label(lid),
                            "source": "lang_db_2400 base",
                        })
        self._name_maps[entity] = result
        return result

    def club_lookup(self, dbid: int) -> dict[str, Any]:
        """Club name for a client-side club id.

        The lang-layer club keys equal the club duni (the repeated-u32 pair
        that ends each client table_3 row). Two input conventions are
        accepted: the exact duni (direct hit) and the 1-byte-shifted reading
        (``(duni-1) << 8`` style values produced by scanning 40 bytes back
        from a club name, e.g. 172800 for Liverpool whose duni is 675);
        shifted inputs are resolved through the client inline club name.
        """
        direct = self.entity_name_map("club").get(dbid)
        if direct:
            selected = self._preferred(direct, None)
            return {
                "entity": "club", "dbid": dbid,
                "client_inline_name": self.update_layer.client_table3_club_name(dbid),
                "join": "direct lang-layer key match",
                "name": selected["text"] if selected else None,
                "selected_language_id": selected["language_id"] if selected else None,
                "translations": [direct[k] for k in sorted(direct)],
            }
        client_name = self.update_layer.client_table3_club_name(dbid)
        result: dict[str, Any] = {
            "entity": "club", "dbid": dbid,
            "client_inline_name": client_name,
            "join": None, "name": None, "selected_language_id": None,
            "translations": [],
        }
        if not client_name or self.base_layer is None:
            result["join"] = "unavailable (client name missing or no base lang_db)"
            return result
        en_index: dict[str, int] = {}
        for row in self.base_layer.rows_for(8, 3):
            if row.get("primary") and row["primary"] not in en_index:
                en_index[row["primary"]] = row["dbid"]
        uid = en_index.get(client_name)
        if uid is None:
            result["join"] = "no unique-name match in base English club table"
            return result
        translations = {}
        for lid in self.language_ids():
            try:
                for row in self.base_layer.rows_for(lid, 3):
                    if row["dbid"] == uid and row.get("primary"):
                        translations[lid] = {
                            "text": row["primary"], "language_id": lid,
                            "language": language_label(lid),
                            "source": "lang_db_2400 base (club uid join)",
                        }
                for row in self.update_layer.rows_for(lid, 3):
                    if row["dbid"] == uid and row.get("primary"):
                        translations[lid] = {
                            "text": row["primary"], "language_id": lid,
                            "language": language_label(lid),
                            "source": "lang_update_db (club uid join)",
                        }
            except (KeyError, OSError, ValueError):
                continue
        selected = self._preferred(translations, None)
        result.update({
            "join": "client inline name -> base English club row -> club duni",
            "club_duni": uid,
            "name": selected["text"] if selected else None,
            "selected_language_id": selected["language_id"] if selected else None,
            "translations": [translations[k] for k in sorted(translations)],
        })
        return result

    # ---- base record context (client_db fixed tables) --------------
    def fixed_base_record(self, entity: str, dbid: int) -> dict[str, Any] | None:
        table_id = ENTITY_TABLES[entity]["table"]
        if table_id not in (21, 25):
            return None
        return self.update_layer.client_fixed_record(table_id, dbid)

    @staticmethod
    def normalize_id(value: int | str) -> tuple[int, int | None]:
        try:
            number = int(value, 0) if isinstance(value, str) else int(value)
        except ValueError as exc:
            raise ValueError(f"invalid DBID/duni: {value!r}") from exc
        if number < 0 or number > 0xFFFFFFFFFFFFFFFF:
            raise ValueError("DBID/duni must fit uint64")
        if number <= 0xFFFFFFFF:
            return number, None
        low, high = number & 0xFFFFFFFF, number >> 32
        if low != high:
            raise ValueError("64-bit input is not a repeated-u32 duni")
        return low, number

    @staticmethod
    def _preferred(translations: dict[int, dict[str, Any]],
                   language_id: int | None) -> dict[str, Any] | None:
        if language_id is not None:
            return translations.get(language_id)
        for pref in DEFAULT_PREFERENCE:
            if pref in translations:
                return translations[pref]
        if not translations:
            return None
        return translations[min(translations)]

    def lookup(self, value: int | str, entity: str | None = None,
               language_id: int | None = None) -> dict[str, Any]:
        dbid, original_duni = self.normalize_id(value)
        entities = [entity] if entity else list(ENTITY_TABLES)
        matches = []
        for current in entities:
            if current == "club":
                joined = self.club_lookup(dbid)
                translations = {t["language_id"]: t for t in joined["translations"]}
                selected = self._preferred(translations, language_id)
                matches.append({
                    "entity": "club",
                    "dbid": dbid,
                    "db_unique_id_candidate": original_duni or (dbid | (dbid << 32)),
                    "found": joined["name"] is not None,
                    "name": joined["name"],
                    "selected_language_id": joined["selected_language_id"],
                    "selected_language": selected.get("language") if selected else None,
                    "selected_source": selected.get("source") if selected else None,
                    "name_field_code": "Cnam",
                    "client_inline_name": joined["client_inline_name"],
                    "club_duni": joined.get("club_duni"),
                    "key_space_note": (
                        "lang-layer club keys are club duni values; inputs "
                        "that scan 40 bytes back from a club name can be "
                        "1-byte-shifted and are joined via the client "
                        "inline club name"),
                    "translations": [translations[k] for k in sorted(translations)],
                })
                continue
            translations = self.entity_name_map(current).get(dbid, {})
            selected = self._preferred(translations, language_id)
            base = self.fixed_base_record(current, dbid)
            matches.append({
                "entity": current,
                "dbid": dbid,
                "db_unique_id_candidate": original_duni or (dbid | (dbid << 32)),
                "found": bool(translations),
                "name": selected["text"] if selected else None,
                "selected_language_id": selected["language_id"] if selected else None,
                "selected_language": selected.get("language") if selected else None,
                "selected_source": selected.get("source") if selected else None,
                "name_field_code": ENTITY_TABLES[current]["field"],
                "translations": [translations[k] for k in sorted(translations)],
                "base_record": base,
            })
        found = [x for x in matches if x["found"]]
        return {
            "requested_value": value,
            "dbid": dbid,
            "input_was_duni": original_duni is not None,
            "found": bool(found),
            "results": found if entity is None else matches,
            "result_count": len(found),
            "language_selection": (
                language_id if language_id is not None
                else "Simplified Chinese if present, else English (8), else first available"),
        }

    def search(self, keyword: str, entity: str | None = None,
               language_id: int | None = None, limit: int = 100) -> dict[str, Any]:
        needle = keyword.casefold()
        if not needle:
            raise ValueError("search keyword must not be empty")
        entities = [entity] if entity else list(ENTITY_TABLES)
        results = []
        for current in entities:
            for dbid, translations in self.entity_name_map(current).items():
                matching = [
                    translations[lang] for lang in sorted(translations)
                    if (language_id is None or lang == language_id)
                    and needle in translations[lang]["text"].casefold()
                ]
                if not matching:
                    continue
                selected = self._preferred(translations, language_id)
                results.append({
                    "entity": current,
                    "dbid": dbid,
                    "name": selected["text"] if selected else matching[0]["text"],
                    "selected_language_id": selected["language_id"] if selected else matching[0]["language_id"],
                    "name_field_code": ENTITY_TABLES[current]["field"],
                    "matched_names": matching,
                })
        results.sort(key=lambda x: (x["entity"], x["dbid"]))
        total = len(results)
        return {
            "keyword": keyword,
            "entity_filter": entity,
            "language_filter": language_id if language_id is not None else "all installed languages",
            "found": total > 0,
            "result_count": total,
            "results": results[: max(0, limit)],
            "results_truncated_by_limit": total > max(0, limit),
        }

    # ---- samples ----------------------------------------------------
    def build_samples(self, dbc_path: str | Path = DEFAULT_STADIUM_IMPROVEMENTS
                      ) -> dict[str, Any]:
        payload = json.loads(Path(dbc_path).read_text(encoding="utf-8"))
        records = payload["db_changes_table"]["records"]
        dunis_by_type: dict[int, set[int]] = {}
        for record in records:
            fields = {f.get("field_code_reversed_candidate"): f.get("value")
                      for f in record.get("fields", [])}
            table_value = fields.get("dtty")
            duni_value = fields.get("duni")
            table_value = table_value.get("value") if isinstance(table_value, dict) else table_value
            duni_value = duni_value.get("value") if isinstance(duni_value, dict) else duni_value
            if isinstance(table_value, int) and isinstance(duni_value, int):
                dunis_by_type.setdefault(table_value, set()).add(duni_value)
        stad_dbids = {d & 0xFFFFFFFF for d in dunis_by_type.get(21, set())}
        club_dbids = {d & 0xFFFFFFFF for d in dunis_by_type.get(3, set())}

        stadium_map = self.entity_name_map("stadium")
        club_map = self.entity_name_map("club")
        comp_map = self.entity_name_map("comp")
        nation_map = self.entity_name_map("nation")
        comp_direct = {d: self.lookup(d, "comp")["results"][0]
                       for d in (131126, 130932)}

        sample_rows = []
        for dbid in sorted(stad_dbids):
            translations = stadium_map.get(dbid, {})
            if not translations:
                continue
            selected = self._preferred(translations, None)
            base = self.fixed_base_record("stadium", dbid)
            sample_rows.append({
                "entity": "stadium",
                "dbid": dbid,
                "db_unique_id": dbid | (dbid << 32),
                "row_index": base["row_index"] if base else None,
                "name_preferred": selected["text"] if selected else None,
                "preferred_language_id": selected["language_id"] if selected else None,
                "translations": [translations[k] for k in sorted(translations)],
            })

        manual_cities = {
            603: "Birmingham — Villa Park",
            977: "Paris — Parc des Princes",
            995: "Rennes — Roazhon Park",
            1040: "Barcelona — Camp Nou",
            1049: "Barcelona — Estadi Olímpic Lluís Companys",
            1431: "Rotterdam — De Kuip",
            123002: "Perth — HBF Park",
            425030: "Gosford — Industree Group Stadium",
            1300450: "Trondheim — Lerkendal Stadion",
            1301367: "Belgrade — Rajko Mitić",
        }
        manual = []
        for dbid, check in manual_cities.items():
            translations = stadium_map.get(dbid, {})
            if not translations:
                continue
            selected = self._preferred(translations, None)
            base = self.fixed_base_record("stadium", dbid)
            manual.append({
                "dbid": dbid,
                "row_index": base["row_index"] if base else None,
                "name_preferred": selected["text"] if selected else None,
                "preferred_language_id": selected["language_id"] if selected else None,
                "coordinates": base.get("coordinates") if base else None,
                "manual_city_landmark_check": check,
            })

        related_clubs = []
        for duni in sorted(dunis_by_type.get(3, set())):
            dbid = duni & 0xFFFFFFFF
            joined = self.club_lookup(dbid)
            related_clubs.append({
                "database_table_type": 3,
                "entity_candidate": "club",
                "dbid": dbid,
                "db_unique_id": duni,
                "name_preferred": joined["name"],
                "preferred_language_id": joined["selected_language_id"],
                "client_inline_name": joined["client_inline_name"],
                "club_duni": joined.get("club_duni"),
                "join": joined["join"],
            })
        competition_tests = {
            str(dbid): comp_direct[dbid]
            for dbid in (131126, 130932)
        }
        daqing = self.lookup(23318212, "stadium")

        b14_club_ids = [23325084, 23245626, 172800, 173568, 153856, 161024,
                        233728, 436992, 221952, 291328, 231680, 253696,
                        290304, 281088, 186112, 175872]
        b14_rows = []
        for dbid in b14_club_ids:
            joined = self.club_lookup(dbid)
            b14_rows.append({
                "dbid": dbid,
                "client_inline_name": joined["client_inline_name"],
                "club_duni": joined.get("club_duni"),
                "name_preferred": joined["name"],
                "preferred_language_id": joined["selected_language_id"],
                "join": joined["join"],
                "translations": joined["translations"],
            })

        zh_stadium_hits = sorted(d for d in stad_dbids
                                 if 1000002 in stadium_map.get(d, {}))
        per_language_hits = {}
        for lid in self.language_ids():
            ids = {d for d in stad_dbids if lid in stadium_map.get(d, {})}
            per_language_hits[str(lid)] = {
                "language": language_label(lid),
                "stadium_improvement_hits": len(ids),
            }

        return {
            "source_stadium_dbc": str(Path(dbc_path)),
            "source_stadium_dbc_record_count": len(records),
            "prompt_stated_unique_duni_count": 1227,
            "locally_parsed_unique_table21_stadium_dbid_count": len(stad_dbids),
            "locally_parsed_unique_table3_club_dbid_count": len(club_dbids),
            "stadium_union_coverage_any_language": len(stad_dbids & set(stadium_map)),
            "stadium_union_coverage_chinese_simplified": len(zh_stadium_hits),
            "stadium_union_coverage_chinese_samples": [
                {"dbid": d,
                 "zh": stadium_map[d][1000002]["text"],
                 "en": stadium_map[d].get(8, {}).get("text"),
                 "es": stadium_map[d].get(24, {}).get("text")}
                for d in zh_stadium_hits
            ],
            "per_language_stadium_improvement_hits": per_language_hits,
            "localized_name_unique_dbids_by_entity": {
                entity: len(self.entity_name_map(entity))
                for entity in ENTITY_TABLES
            },
            "entity_record_totals_update_layer": {
                str(t): sum(
                    struct.unpack_from("<I", self.update_layer.payload(f"{lid}_{t}"), 8)[0]
                    for lid in self.update_layer.language_ids()
                    if f"{lid}_{t}" in self.update_layer._payloads
                    or self._payload_exists(lid, t)
                ) for t in sorted(self.update_layer.table_ids())
            },
            "language_inventory": self.languages(),
            "name_samples": sample_rows,
            "name_sample_count": len(sample_rows),
            "multi_language_samples": self._multi_language_samples(),
            "multi_language_sample_count": len(self._multi_language_samples()),
            "manual_landmark_checks": manual,
            "manual_landmark_check_count": len(manual),
            "other_type3_entities_in_archive": related_clubs,
            "b14_club_stadium_pairs_coverage": b14_rows,
            "daqing_lookup": daqing,
            "competition_dbid_lookups": competition_tests,
            "nation_name_samples": [
                {"dbid": dbid,
                 "languages": {str(lid): nation_map[dbid][lid]["text"]
                               for lid in sorted(nation_map[dbid])}}
                for dbid in sorted(nation_map)[:8]
            ],
        }

    def _payload_exists(self, lid: int, tid: int) -> bool:
        try:
            self.update_layer.payload(f"{lid}_{tid}")
            return True
        except (KeyError, OSError, ValueError):
            return False

    def _multi_language_samples(self, per_entity: int = 32) -> list[dict[str, Any]]:
        """Deterministic multi-language name samples across entities."""
        samples: list[dict[str, Any]] = []
        for entity in ENTITY_TABLES:
            name_map = self.entity_name_map(entity)
            dbids = sorted(name_map)
            if not dbids:
                continue
            step = max(1, len(dbids) // per_entity)
            for dbid in dbids[::step][:per_entity]:
                translations = name_map[dbid]
                samples.append({
                    "entity": entity,
                    "dbid": dbid,
                    "languages_available": len(translations),
                    "by_language": {
                        str(lid): translations[lid]["text"]
                        for lid in sorted(translations)
                    },
                })
        return samples

    # ---- UI text layer (.ltf, translation-id key space) ------------
    def ui_text_index(self, ltf_path: str | Path | None = None) -> "dict[str, Any]":
        """Lazy LtfIndex map keyed by the file's LANGNAME (see modding_ltf)."""
        import modding_ltf
        if getattr(self, "_ui_index", None) is None:
            self._ui_index = {}
            paths: list[Path] = []
            if ltf_path is not None:
                paths = [Path(ltf_path)]
            else:
                folder = modding_ltf.DEFAULT_LTF.parent
                if folder.is_dir():
                    paths = sorted(folder.glob("*.ltf"))
            for path in paths:
                if path.is_file():
                    self._ui_index[path.name] = modding_ltf.LtfIndex(path)
        return self._ui_index

    def ui_lookup(self, ids: list[int],
                  ltf_path: str | Path | None = None) -> dict[str, Any]:
        """Translation-id lookup against every installed .ltf (UI text)."""
        import modding_ltf
        index_map = self.ui_text_index(ltf_path)
        lookups = []
        for tid in ids:
            entry: dict[str, Any] = {"translation_id": tid}
            for name, index in sorted(index_map.items()):
                entry[name] = {
                    "key_text": index.key(tid),
                    "comment": index.comment.get(tid),
                    "variants": sorted(index.variant_text.get(tid, {})),
                    "str_values": index.str_by_owner.get(tid),
                }
            lookups.append(entry)
        return {
            "ltf_files": {name: {
                "path": str(index.file.path),
                "langname": index.file.langname,
                "sha256": index.file.sha256,
            } for name, index in sorted(index_map.items())},
            "note": ".ltf is the UI-text layer (KEY ids = schema translation "
                    "ids); DBID name lookups use the binary language layers.",
            "lookups": lookups,
        }


def _parse_language_arg(value: str | None) -> int | None:
    if value is None or value.casefold() == "all":
        return None
    try:
        return int(value, 0)
    except ValueError:
        normalized = value.casefold()
        for language_id, label in LANGUAGE_LABELS.items():
            if normalized == label.casefold() or normalized in label.casefold():
                return language_id
        raise ValueError(f"unknown language ID/name: {value}")


def _output_path(path: str | Path) -> Path:
    result = Path(path).resolve()
    if not result.is_relative_to(ROOT.resolve()):
        raise ValueError("--output must be inside the workspace")
    result.parent.mkdir(parents=True, exist_ok=True)
    return result


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(
        description="Read-only FM24 DBID name lookup using lang_update_db "
                    "and (when present) lang_db_2400.")
    parser.add_argument("--db-dir", type=Path, default=DEFAULT_DB_DIR,
                        help="installed database directory")
    parser.add_argument("--base-lang-db", type=Path, default=None,
                        help="optional lang_db_2400.dat to merge base names")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--lookup", metavar="DBID_OR_DUNI",
                         help="return the primary localized name and language variants")
    actions.add_argument("--search", metavar="KEYWORD",
                         help="substring-search localized primary names")
    actions.add_argument("--ui-lookup", metavar="TRANSLATION_IDS",
                         help="comma separated UI translation ids; resolves "
                              "them against installed .ltf files (KEY text / "
                              "STR values), not the binary DB layers")
    actions.add_argument("--samples", action="store_true",
                         help="build Stadium improvements cross-validation report")
    actions.add_argument("--languages", action="store_true",
                         help="print the language inventory of both layers")
    parser.add_argument("--ltf", type=Path, default=None,
                        help="specific .ltf for --ui-lookup (default: every "
                             "*.ltf in the user languages folder)")
    parser.add_argument("--entity", choices=tuple(ENTITY_TABLES),
                        help="limit lookup/search to stadium, club, nation, or comp")
    parser.add_argument("--lang", default=None,
                        help="preferred language id or name; default prefers "
                             "Simplified Chinese (1000002) when present, else English (8)")
    parser.add_argument("--limit", type=int, default=100,
                        help="maximum --search results")
    parser.add_argument("--dbc", type=Path, default=DEFAULT_STADIUM_IMPROVEMENTS,
                        help="Stadium improvements decoded JSON for --samples")
    parser.add_argument("--output", type=Path,
                        help="write JSON inside the workspace; otherwise print to stdout")
    args = parser.parse_args()
    language_id = _parse_language_arg(args.lang)
    index = DatabaseNameIndex(args.db_dir, args.base_lang_db)
    if args.languages:
        result: Any = {"languages": index.languages()}
    elif args.ui_lookup is not None:
        try:
            ids = [int(x, 0) for x in args.ui_lookup.split(",") if x.strip()]
        except ValueError as exc:
            raise ValueError(f"invalid --ui-lookup id list: {exc}") from exc
        if not ids:
            raise ValueError("--ui-lookup needs at least one translation id")
        result = index.ui_lookup(ids, args.ltf)
    elif args.lookup is not None:
        result = index.lookup(args.lookup, args.entity, language_id)
    elif args.search is not None:
        result = index.search(args.search, args.entity, language_id, args.limit)
    else:
        result = index.build_samples(args.dbc)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        destination = _output_path(args.output)
        destination.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {destination}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, NotImplementedError, KeyError, RuntimeError,
            UnicodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
