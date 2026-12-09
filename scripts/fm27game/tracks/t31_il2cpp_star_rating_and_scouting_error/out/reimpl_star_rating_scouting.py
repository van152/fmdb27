#!/usr/bin/env python3
"""Evidence-bounded FM27 star/scouting reverse-engineering companion.

This is intentionally NOT a fabricated scoring implementation. Current verified
GameAssembly coverage resolves the FM.UI star widget/layout layer only; its
metadata does not expose CA/PA/relative-strength or JPA/JPP formulas. The module
provides a repeatable symbol census and fails closed for unknown game formulas.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GAME = Path(r"<game-root>/Football Manager 27")
META = GAME / "fm_Data/il2cpp_data/Metadata/global-metadata.dat"
ASSEMBLY = GAME / "GameAssembly.dll"
USYM = GAME / "fm_Data/il2cpp_data/il2cpp.usym"
sys.path.insert(0, str(ROOT / "lib"))
from il2cpp_v39 import UnityFrontend  # noqa: E402

TERMS = ("StarRating", "AbilityRating", "ScoutReport", "ScoutRecommendation",
         "PotentialRating", "Knowledge", "JPA", "JPP", "JudgingPlayer",
         "JudgingPotential", "Recommendation")

class FormulaNotResolved(RuntimeError):
    """Raised rather than silently substituting a guessed FM27 formula."""


def census() -> dict:
    f = UnityFrontend(META, ASSEMBLY, USYM)
    result = {"metadata_version": f.md.version, "type_count": len(f.types),
              "method_count": len(f.methods), "usym_address_records": len(f.usym.addresses),
              "terms": {}, "star_widget_types": [],
              "warning": "A symbol/name census is not proof that these methods implement game scoring."}
    owner = f._owner
    for term in TERMS:
        matches = []
        for mi, name in enumerate(f.methods):
            ty = f.types[owner[mi]] if mi in owner else None
            full = f.type_full_name(ty) if ty else ""
            if term.casefold() in name.casefold() or term.casefold() in full.casefold():
                matches.append({"method_index": mi, "method": name, "declaring_type": full,
                                "rva": (f"0x{f.method_rva()[mi]:X}" if mi in f.method_rva() else None)})
        result["terms"][term] = matches
    for t in f.types:
        if t["namespace"] == "FM.UI" and t["name"] in ("FMStarRatingSettings", "FMStarRatingTemp"):
            result["star_widget_types"].append(f.type_record(t))
    return result


def x86_signed_div2_floor(value: int) -> int:
    """Reproduce the observed signed x86 parity-correction sequence at 0x98B9F6.

    The FM.UI widget normalizes signed half-step counts using `test lowbit; dec
    if odd; cdq; sub eax,edx; sar eax,1`, which is floor(value/2). This helper
    reproduces that small layout primitive only; it is NOT CA/PA star scoring.
    """
    value &= 0xFFFFFFFF
    signed = value if value < 0x80000000 else value - 0x100000000
    # Arithmetic right shift is floor division by 2 for signed integers.
    return signed // 2


def stars_from_ca_pa(*_args, **_kwargs):
    raise FormulaNotResolved("FM27 CA/PA-to-star thresholds have not been proven from code.")


def scout_estimate(*_args, **_kwargs):
    raise FormulaNotResolved("FM27 JPA/JPP/knowledge error injection has not been proven from code.")


def recommendation_score(*_args, **_kwargs):
    raise FormulaNotResolved("FM27 scout recommendation weighting has not been proven from code.")

if __name__ == "__main__":
    print(json.dumps(census(), ensure_ascii=False, indent=2))
