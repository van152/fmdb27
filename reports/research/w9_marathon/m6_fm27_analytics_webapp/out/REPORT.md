# FM27 Scout Toolbox — E2E validation and launch guide

## One-command launch

Open a terminal in this `out` directory and run:

```powershell
py -V:3.12 -B fm27_scout_server.py --open
```

The service binds to `127.0.0.1:8765`, serves the single-page UI and JSON APIs, then opens `http://127.0.0.1:8765/` in the default browser. If the browser does not open automatically, visit that URL. Stop with **Ctrl+C**. SQLite is opened read-only. No npm install/build or internet connection is required.

Optional: `--port 9000`, `--db "path\to\fm27_warehouse.sqlite"`, or omit `--open` to start without launching a browser. Set `FM27_WAREHOUSE` to override the default warehouse path.

Reference snapshots used by the new panels must remain in `reference_data/`. Rebuild them from the repository's extracted artifacts with:

```powershell
py -V:3.12 -B build_reference_data.py
```

## Automated tests

Run the HTTP E2E suite:

```powershell
py -V:3.12 -B test_fm27_scout_e2e.py
```

The suite starts the production request handler on a kernel-assigned ephemeral loopback port, waits for health, exercises actual HTTP requests, and shuts down with `HTTPServer.shutdown()`, `server_close()` and a joined server thread (no orphan service/process).

Run unit tests and self-test:

```powershell
py -V:3.12 -B -m unittest discover -s . -p test_fm27_scout_server.py -v
py -V:3.12 -B fm27_scout_server.py --selftest
```

## E2E coverage and verified warehouse records

The HTTP suite covers every implemented API route: health, filtered player search (including the comma-form attribute range), player detail, cosine-similar players, wonderkids, club roster, nation/league aggregates, reference overview, training, xG, enums and field dictionary. It also verifies the HTML, JS and both CSS assets, plus JSON 404/400 behavior.

Known records are asserted by exact UID, full name, CA/PA, birth year and key position rating against the supplied warehouse:

| Player | UID | CA / PA | Birth year | Checked position |
|---|---:|---:|---:|---|
| Erling Haaland | 29,179,241 | 187 / 195 | 2000 | ST 20 |
| Kylian Mbappé | 85,139,014 | 192 / 197 | 1998 | ST 20 |
| Lamine Yamal | 2,000,256,231 | 180 / 195 | 2007 | AMC 14 |
| Rodri | 67,217,524 | 180 / 180 | 1996 | DM 20 |
| Thibaut Courtois | 18,026,122 | 181 / 181 | 1992 | GK 20 |

Each of the five records is checked in both search results and the detail endpoint (15 positions and at least 54 attributes). Similarity output is checked for count, ordering, score bounds and exclusion of the source player.

## Last validation run

- `test_fm27_scout_e2e.py`: **6 tests passed**, 35.975 s; temporary server closed cleanly.
- `test_fm27_scout_server.py`: **7 tests passed**, 0.860 s.
- `fm27_scout_server.py --selftest`: **selftest OK**.
- `node --check app.js`: passed.
- `py_compile` for server and E2E test: passed.

No errors remained in the final validation run.
