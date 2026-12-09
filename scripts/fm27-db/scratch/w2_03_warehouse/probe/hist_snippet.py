def _hist_ranges(hs):
    """Per-index-row DT range. non_pl_hist has 746,641 index rows but only
    739,120 id pairs: the ordinal column (not file order) selects the pair, and
    the 7,521 0xffffffff ordinals are null sentinels with no DT rows at all."""
    import numpy as np
    stride = hs.stride
    pairs = len(hs.first)
    first = hs.first.astype(np.int64)
    last = hs.last.astype(np.int64)
    starts = first // stride
    ends = last // stride + 1
    counts = (last - first) // stride + 1
    n = len(hs.uid)
    valid = hs.ordinal != NULL32
    ordinals = hs.ordinal.astype(np.int64)
    if valid.all():
        if not bool((ordinals == np.arange(n)).all()):
            raise ValueError("history ordinals are not positional")
        idx = np.arange(n)
    else:
        idx = ordinals[valid]
        if idx.size and (idx.min() < 0 or idx.max() >= pairs):
            raise ValueError("history ordinal outside id-pair range")
        if len(np.unique(idx)) != idx.size:
            raise ValueError("history ordinals are not a bijection")
    if pairs != n and not valid.all():
        if pairs != int(valid.sum()):
            raise ValueError(f"id pairs {pairs} != valid ordinals {int(valid.sum())}")
    return starts, ends, counts, idx, valid


def build_history(conn: sqlite3.Connection) -> tuple[dict, dict]:
    import numpy as np
    import w1_04_history_db as hist

    conn.execute('DROP TABLE IF EXISTS "pl_hist_summary"')
    conn.execute('CREATE TABLE "pl_hist_summary" (uid INTEGER, ordinal INTEGER, '
                 'n_rows INTEGER, first_year INTEGER, last_year INTEGER, total_apps INTEGER, '
                 'total_goals INTEGER, first_club_id INTEGER, last_club_id INTEGER, '
                 'last_comp_id INTEGER, source TEXT)')
    conn.execute('DROP TABLE IF EXISTS "non_pl_hist_summary"')
    conn.execute('CREATE TABLE "non_pl_hist_summary" (uid INTEGER, ordinal INTEGER, '
                 'n_rows INTEGER, first_year INTEGER, last_year INTEGER, first_club_id INTEGER, '
                 'last_club_id INTEGER, last_role INTEGER, last_subcode INTEGER, source TEXT)')
    t0 = time.perf_counter()
    audit, report = {}, {}
    for kind in ("pl_hist", "non_pl_hist"):
        hs = hist.HistorySet(kind)
        starts, ends, counts, idx, valid = _hist_ranges(hs)
        uids = hs.uid[valid]
        ordinals = hs.ordinal[valid]
        last_rows = ends[idx] - 1
        if kind == "pl_hist":
            apps = np.where(hs.apps == 255, 0, hs.apps.astype(np.int64))
            goals = np.where(hs.goals == 255, 0, hs.goals.astype(np.int64))
            apps_sum = np.add.reduceat(apps, starts)[idx]
            goals_sum = np.add.reduceat(goals, starts)[idx]
            rows = [(int(uids[i]), int(ordinals[i]), int(counts[idx[i]]),
                     int(hs.y0[starts[idx[i]]]), int(hs.y1[last_rows[i]]),
                     int(apps_sum[i]), int(goals_sum[i]),
                     int(hs.club[starts[idx[i]]]), int(hs.club[last_rows[i]]),
                     int(hs.comp[last_rows[i]]), kind) for i in range(len(uids))]
            insert_rows(conn, 'INSERT INTO "pl_hist_summary" VALUES (?,?,?,?,?,?,?,?,?,?,?)', rows)
            table = "pl_hist_summary"
            audit[kind] = {"uid": uids, "club": hs.club[last_rows], "comp": hs.comp[last_rows]}
        else:
            rows = [(int(uids[i]), int(ordinals[i]), int(counts[idx[i]]),
                     int(hs.jy[starts[idx[i]]]), int(hs.ly[last_rows[i]]),
                     int(hs.club[starts[idx[i]]]), int(hs.club[last_rows[i]]),
                     int(hs.role[last_rows[i]]), int(hs.subcode[last_rows[i]]), kind)
                    for i in range(len(uids))]
            insert_rows(conn, 'INSERT INTO "non_pl_hist_summary" VALUES (?,?,?,?,?,?,?,?,?,?)', rows)
            table = "non_pl_hist_summary"
            audit[kind] = {"uid": uids, "club_or_nation": hs.club[last_rows]}
        conn.execute(f'CREATE INDEX "idx_{table}_uid" ON "{table}"(uid)')
        report[kind] = {"summary_rows": len(rows), "dt_rows": int(hs.nrows),
                        "index_rows": int(len(hs.uid)), "id_pairs": int(len(hs.first)),
                        "null_ordinals": int((~valid).sum()), "stride": int(hs.stride)}
        log(f"  {table:<22} {len(rows):>8,} rows")
    conn.commit()
    report["seconds"] = round(time.perf_counter() - t0, 3)
    return report, audit


