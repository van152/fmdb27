#!/usr/bin/env python3
"""Read-only M3 xG/rating static investigation using a local SQLite atlas."""
import argparse, hashlib, json, os, sqlite3, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DB = Path(os.environ.get("FM27_ATLAS_DB", str(cfg.WORK_DIR / "atlas/v2701_plugin_atlas.sqlite")))
OUT = Path(os.environ.get("FM27_RESEARCH_OUT", str(cfg.WORK_DIR / "reports/m3_match_engine")))
ANCHORS = {
 'momentum_weightings_data':0x04F25698, 'oop_pitch_proximity_scores':0x050D0F78,
 'oop_attributes_scoring':0x050D0F93, 'player_ratings_data':0x050862E0,
 'expected_score_data':0x05086348, 'xg_feature_1':0x05085D36,
 'xg_feature_2':0x05085D66, 'xg_feature_3':0x05085D96,
 'xg_feature_4':0x05085DC6,
}
