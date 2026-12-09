#!/usr/bin/env python3
"""T25 - data-driven recovery of the FM27 per-position attribute weighting table.

Reads the read-only live extract (live_players.json, produced by live_extract.py)
and fits, per primary position, a linear model  CA ~ sum_a w[a] * attr[a]  over the
54 raw attribute bytes.  The recovered weights are compared against the engine's
own PWEI column order (GK, DL, DR, DC, WBL, WBR, DMC, ML, MR, MC, AML, AMR, AMC, ST).

Pure offline analysis: no fm.exe access.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
PLAYERS = OUT / "live_players.json"

ATTRS = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "left_foot", "right_foot", "flair", "corners",
    "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]

# positions[] array order inside ACTUAL_PLAYER@db (0x150 .. 0x15E)
POS_ARRAY = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
             "AML", "AMC", "AMR", "ST", "WBL", "WBR"]

# engine PWEI column order (editor/format/database/player.xml, field "PWEI")
PWEI_ORDER = ["GK", "DL", "DR", "DC", "WBL", "WBR", "DMC", "ML", "MR",
              "MC", "AML", "AMR", "AMC", "ST"]
PWEI_IDX = [POS_ARRAY.index(p if p != "DMC" else "DM") for p in PWEI_ORDER]


def load():
    recs = json.loads(PLAYERS.read_text(encoding="utf-8"))
    A = np.array([r["attrs"] for r in recs], dtype=float)
    P = np.array([r["positions"] for r in recs], dtype=float)
    CA = np.array([r["ca"] for r in recs], dtype=float)
    PA = np.array([r["pa"] for r in recs], dtype=float)
    names = [r["full_name"] for r in recs]
    return recs, A, P, CA, PA, names


def fit(A, y, ridge=1e-6):
    X = np.c_[np.ones(len(A)), A]
    G = X.T @ X + ridge * np.eye(X.shape[1])
    b = np.linalg.solve(G, X.T @ y)
    p = X @ b
    ss = ((y - y.mean()) ** 2).sum()
    r2 = 1 - ((y - p) ** 2).sum() / ss if ss > 0 else 0.0
    err = y - p
    return b, p, r2, float(np.sqrt((err ** 2).mean())), float(np.abs(err).max())


def main():
    recs, A, P, CA, PA, names = load()
    print(f"records={len(recs)}  attrs={A.shape[1]}")

    # primary position = argmax over the 14 real positions (SW excluded)
    real_idx = [i for i, n in enumerate(POS_ARRAY) if n != "SW"]
    Pr = P[:, real_idx]
    prim = np.array(real_idx)[Pr.argmax(axis=1)]

    print("\n=== global fits ===")
    for lbl, y in (("CA", CA), ("PA", PA)):
        b, p, r2, rmse, mx = fit(A, y)
        print(f"  {lbl}: R2={r2:.5f} RMSE={rmse:.3f} maxerr={mx:.2f}")

    print("\n=== per-primary-position linear fits (CA) ===")
    rows = []
    for pi, pname in enumerate(POS_ARRAY):
        if pname == "SW":
            continue
        m = prim == pi
        n = int(m.sum())
        if n < 60:
            print(f"  {pname:4s} n={n:5d}  (too few)")
            continue
        b, p, r2, rmse, mx = fit(A[m], CA[m])
        rows.append((pname, n, r2, rmse, mx, b))
        print(f"  {pname:4s} n={n:5d}  R2={r2:.5f} RMSE={rmse:6.3f} maxerr={mx:6.2f}")

    print("\n=== per-primary-position weights (normalised so sum|w| = 1) ===")
    for pname, n, r2, rmse, mx, b in rows:
        w = b[1:]
        s = np.abs(w).sum()
        wn = w / s if s else w
        top = np.argsort(-np.abs(wn))[:12]
        print(f"\n  {pname} (n={n}, R2={r2:.4f}, intercept={b[0]:.2f}, sum|w|={s:.4f})")
        for i in top:
            print(f"      {ATTRS[i]:<20s} {wn[i]:+.4f}")

    np.savez(OUT / "fit_per_position.npz",
             attrs=np.array(ATTRS), pos=np.array([r[0] for r in rows]),
             n=np.array([r[1] for r in rows]), r2=np.array([r[2] for r in rows]),
             rmse=np.array([r[3] for r in rows]),
             maxerr=np.array([r[4] for r in rows]),
             coef=np.array([r[5] for r in rows]))
    print(f"\nwrote {OUT / 'fit_per_position.npz'}")


if __name__ == "__main__":
    main()
