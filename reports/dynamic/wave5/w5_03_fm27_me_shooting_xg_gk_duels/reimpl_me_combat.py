"""FM27 numeric xG resource fields. The raw score has no verified probability link."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CATALOG = ROOT / 'legacy_mirror/fm27game/tracks/t02_physics_tactics_xg/out/xg_models_summary.json'


def model_tables():
    catalog = json.loads(CATALOG.read_bytes())
    versions = {v['version'] for v in catalog['versions']}
    return {(m['directory_version'], m['shot_type']): {name: value for name, value in m['coefficients'].items() if type(value) in (int, float)} for m in catalog['models'] if m['directory_version'] in versions}


def raw_score(weights, features):
    """Evaluate only the numeric fields recorded for this model."""
    if set(features) != set(weights) - {'intercept'}:
        raise ValueError('Supply exactly the recorded numeric features')
    return weights['intercept'] + sum(weights[key] * value for key, value in features.items())


if __name__ == '__main__':
    tables = model_tables()
    assert len(tables) == 187
    print('FM27 version/type models:', len(tables))
