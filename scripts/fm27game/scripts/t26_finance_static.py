#!/usr/bin/env python3
"""T26: static RTTI/vtable catalog for FM27 finance/board/fair-play classes."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from t25_re_toolkit import PluginToolkit

OUT = Path(r"<fm27game>/tracks/t26_club_finances_ffp_board/out")
WORK = OUT / "work"
WORK.mkdir(parents=True, exist_ok=True)

CLASSES = [
    ".?AVCLUB_FINANCE@db@@",
    ".?AVCLUB_FINANCE_BASE@db@@",
    ".?AVEXTERN_CLUB_FINANCE@db@@",
    ".?AVEXTERN_CLUB_FINANCE_BASE@db@@",
    ".?AVGAME_CLUB_FINANCE@@",
    ".?AVGAME_CLUB_FINANCE_BASE@@",
    ".?AVFINANCE_MANAGER@@",
    ".?AV?$MANUAL_SINGLETON@VFINANCE_MANAGER@@@sicore@@",
    ".?AVBOARD_TAKEOVER_MANAGER@@",
    ".?AV?$MANUAL_SINGLETON@VBOARD_TAKEOVER_MANAGER@@@sicore@@",
    ".?AVTRANSFER_MANAGER@@",
    ".?AVBASE_TRANSFER_MANAGER@@",
    ".?AV?$MANUAL_SINGLETON@VTRANSFER_MANAGER@@@sicore@@",
    ".?AVCLUB_FFP_SANCTION_INFO@db@@",
    ".?AVCLUB_STATURE_CONFIDENCE@@",
    ".?AVSTATURE_CONFIDENCE@@",
    ".?AVNATIONAL_TEAM_STATURE_CONFIDENCE@@",
    ".?AVSTARTING_CONFIDENCE@db@@",
    ".?AVCLUB_VISION@db@@",
    ".?AVCLUB_VISION_OBJECTIVE@db@@",
    ".?AVGAME_CLUB_VISION@@",
    ".?AVGAME_CLUB_VISION_OBJECTIVE@@",
    ".?AVEXTERN_CLUB_VISION@db@@",
    ".?AVCLUB_VISION_EDIT_SESSION@@",
    ".?AVINITIALISE_STARTING_CONFIDENCE@@",
]

def main():
    tk = PluginToolkit()
    try:
        catalog = {}
        for c in CLASSES:
            mangled = c
            td, vts = tk.resolve_vtable(mangled, 64)
            catalog[c] = {"td_rva": td, "vtables": vts}
            print(f"{c}: td={td} vts={len(vts)} " + ",".join(v["vt_rva"] for v in vts))

        # All finance/board RTTI names grouped by keyword
        rx = re.compile(
            r"FINANCE|FFP|SPONSOR|BOARD_|CONFIDENCE|CLUB_VISION|BUDGET|"
            r"WAGE|TRANSFER_MANAGER|TAKEOVER|PRIZE_MONEY|DEBT|LOAN",
            re.IGNORECASE,
        )
        names = [n for n in tk.get_all_rtti() if rx.search(n)]
        (WORK / "rtti_finance_filtered.txt").write_text("\n".join(names), encoding="utf-8")

        (WORK / "vtables.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        print("Wrote", WORK / "vtables.json", "and rtti_finance_filtered.txt", len(names))
    finally:
        tk.close()


if __name__ == "__main__":
    main()
