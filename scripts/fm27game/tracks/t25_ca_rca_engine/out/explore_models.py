#!/usr/bin/env python3
"""T25 - model-form exploration for the FM27 attribute -> CA/RCA relation.

Tries, per primary position:
  L   : CA = b0 + sum_a w[a]*attr[a]
  Q   : L + sum_a v[a]*attr[a]^2
  NN  : non-negative least squares (weights must be >= 0)
  NNS : NN then hard-threshold to a sparse support
and reports 5-fold cross-validated R2 / RMSE so over-fitting is visible.

Offline only; reads live_players.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import nnls

OUT = Path(__file__).resolve().parent
ATTRS = json.loads((OUT / "attr_names.json").read_text()) if (OUT / "attr_names.json").exists() else None

POS_ARRAY = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
             "AML", "AMC", "AMR", "ST", "WBL", "WBR"]


def load():
    recs = json.loads((OUT / "live_players.json").read_text(encoding="utf-8"))
    A = np.array([r["attrs"] for r in recs], dtype=float)
    P = np.array([r["positions"] for r in recs], dtype=float)
    CA = np.array([r["ca"] for r in recs], dtype=float)
    return A, P, CA


def cv(featfn, A, y, k=5, seed=7):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(y))
    folds = np.array_split(idx, k)
    se = []
    for f in folds:
        tr = np.setdiff1d(idx, f)
        Xtr, ytr = featfn(A[tr]), y[tr]
        Xte, yte = featfn(A[f]), y[f]
        b, *_ = np.linalg.lstsq(Xtr, ytr, rcond=None)
        se.append((yte - Xte @ b) ** 2)
    se = np.concatenate(se)
    return float(np.sqrt(se.mean()))


def featL(A):
    return np.c_[np.ones(len(A)), A]


def featQ(A):
    return np.c_[np.ones(len(A)), A, A ** 2]


def main():
    A, P, CA = load()
    real_idx = [i for i, n in enumerate(POS_ARRAY) if n != "SW"]
    prim = np.array(real_idx)[P[:, real_idx].argmax(axis=1)]

    print(f"{'pos':5s} {'n':>5s} {'L-RMSE':>8s} {'L-cv':>8s} {'Q-RMSE':>8s} {'Q-cv':>8s} {'NN-RMSE':>8s} {'NNnnz':>6s}")
    nn_store = {}
    for pi in real_idx:
        pname = POS_ARRAY[pi]
        m = prim == pi
        n = int(m.sum())
        if n < 120:
            continue
        Am, ym = A[m], CA[m]
        X = featL(Am)
        b, *_ = np.linalg.lstsq(X, ym, rcond=None)
        rl = float(np.sqrt(((ym - X @ b) ** 2).mean()))
        cl = cv(featL, Am, ym)
        Xq = featQ(Am)
        bq, *_ = np.linalg.lstsq(Xq, ym, rcond=None)
        rq = float(np.sqrt(((ym - Xq @ bq) ** 2).mean()))
        cq = cv(featQ, Am, ym)
        wnn, _ = nnls(X, ym)
        rnn = float(np.sqrt(((ym - X @ wnn) ** 2).mean()))
        nnz = int((np.abs(wnn[1:]) > 1e-9).sum())
        print(f"{pname:5s} {n:5d} {rl:8.3f} {cl:8.3f} {rq:8.3f} {cq:8.3f} {rnn:8.3f} {nnz:6d}")
        nn_store[pname] = wnn

    np.savez(OUT / "nnls_per_position.npz",
             pos=np.array(list(nn_store)), coef=np.array(list(nn_store.values())))
    print("\n=== non-negative weights, per position (raw scale) ===")
    names = ATTRS or [f"a{i}" for i in range(54)]
    for pname, w in nn_store.items():
        nz = [(names[i], w[i + 1]) for i in range(54) if w[i + 1] > 1e-9]
        nz.sort(key=lambda t: -t[1])
        tot = sum(v for _, v in nz)
        print(f"\n{pname}  b0={w[0]:.3f}  sum(w)={tot:.4f}  nnz={len(nz)}")
        for nm, v in nz[:22]:
            print(f"    {nm:<20s} {v:8.4f}   share={v/tot*100:5.1f}%")


if __name__ == "__main__":
    main()
