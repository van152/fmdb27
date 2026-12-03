# M6 round 1 — schema notes / API

SQLite opened read-only (`mode=ro`, `query_only=ON`); inspected the supplied 1,628,221,440-byte warehouse. Main scout surface:

- `player_attributes`: 521,500 rows, `uid` primary key, unique `ordinal`, `full_name`; 15 position columns (`GK`…`WBR`) and 54 `PD*` attributes. Indexes: PK, ordinal, name, person_type and a five-column position index.
- `basic_people`: 701,095 rows; uid, CA/PA, DOB year, club/nation refs and person type. Indexes on uid, CA, DOB year, ordinal and person type. Joined to attributes by uid.
- `pl_hist_summary` 646,036 and `non_pl_hist_summary` 739,120 rows; indexed by uid. These are summaries only, not per-season detail.
- `clubs` 100,432, `nations` 251, `comps` 8,084. Their indexed UID/name mapping is not exposed in the curated tables; many payload fields remain `col_N` opaque wire strings.
- `person_names` 656,362 and `lang_zh_cn` 457,109 contain localized strings, but no validated UID relation to `player_attributes` is available from the exposed schema. Therefore the current name search uses indexed `player_attributes.full_name` only; it does not claim Chinese-name matching.

## API (GET)

- `/api/health`
- `/api/players?q=...&position=DC,DR&ca_min=...&pa_max=...&age_min=...&age_max=...&club_uid=...&nation_uid=...&attr_PDcc=10,20&sort=CA&order=desc&limit=50&offset=0`
  - `attr_<column>=min,max` accepts validated attribute names. Position is any-of when multiple values supplied.
- `/api/players/{uid}` — attributes, position values and available historical summary rows.
- `/api/players/{uid}/similar?limit=20` — cosine similarity across all 54 attributes. Computes over the player vectors in Python; exhaustive scan, so heavier than ordinary searches.
- `/api/wonderkids?year=2026&age_max=21&limit=100`
- `/api/clubs/{uid}` — roster via `basic_people.club_ref_uid`.
- `/api/aggregates/nations` — currently aggregated `summary_people` counts and mean CA; summary_people is a subset, not all 701k people.
- `/api/aggregates/leagues` — returns competition records (uid/ordinal/dbid), not league player statistics. A verified competition-to-player relationship is not established in this curated schema.
- `/api/reference/overview`
- `/api/reference/training?q=...&category=...&limit=...` — 59 extracted sessions and category facets.
- `/api/reference/xg?q=...&version=...&shot_type=...&limit=...` — 198 model records, coefficients, types and versions.
- `/api/reference/enums?q=...&assembly=...&offset=...&limit=...` — full enum/member search and pages.
- `/api/reference/fields?q=...&table=...&offset=...&limit=...` — field dictionary search and pages.

Run: `py -V:3.12 -B fm27_scout_server.py [--db PATH] [--host 127.0.0.1] [--port 8765] [--open]`. Ensure generated `reference_data/*.json` files are present (they are included in this output); regenerate with `py -V:3.12 -B build_reference_data.py` if needed. Server defaults to loopback; open `http://127.0.0.1:8765/`. The same server hosts `index.html`, `style.css` and `app.js`; no npm/build step or external font/CDN is required. `--selftest`; tests: `py -V:3.12 -B -m unittest discover -s . -v`.

## Frontend

- `index.html`, `style.css`, `reference.css`, `app.js`: responsive dark tactical scouting dashboard, live API search, dossiers, position radar/heatmap, similarity comparison and CSV export; plus searchable training, xG, dictionary and IL2CPP explorer panels.
- `reference_data/` holds compact generated snapshots. Inputs read only: `tools/game_engine/data/runtime/fmf_out/training_training_sessions.jsb.json` (59 courses), `game_engine/tracks/t02_physics_tactics_xg/out/xg_models_summary.json` (198 model records), `scratch/w7_datalayer_full/w6_il2cpp_data_schema_bridge/out/il2cpp_enums_all.json` (2,143 enums; 19,340 members), and `reports/fm27_field_dictionary.json` (79 tables; 12,930 field records). `build_reference_data.py` regenerates these snapshots from the repository artifacts; no game/editor paths are written.
- Training category facets report one `Not Available` record with no category in source; unknown is retained, not fabricated. xG display visualizes stored signed coefficients, not a reimplemented xG probability formula.
