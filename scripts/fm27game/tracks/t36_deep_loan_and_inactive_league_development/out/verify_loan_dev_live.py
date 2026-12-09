#!/usr/bin/env python3
"""Offline sanity checks only. Despite historical filename, makes no live reads."""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('loan_engine', HERE / 'reimpl_loan_development_engine.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
checks = []
def check(name, ok, detail): checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
a = engine.Scenario('a', 90, 10, match_level_factor=1, facility_factor=1, competition_factor=1, xp_per_90=2)
b = engine.Scenario('b', 45, 10, match_level_factor=1, facility_factor=1, competition_factor=1, xp_per_90=2)
check('minutes_scale_linearly_in_placeholder_model', a.modeled_xp() == 2*b.modeled_xp(), 'model contract only')
zero = engine.Scenario('zero', 0, 10, training_units=0)
check('zero_minutes_zero_model_match_xp', zero.modeled_xp() == 0, 'model contract only')
res = engine.compare(a, b)
check('comparison_marks_non_exact', res['exact_game_prediction'] is False and res['a']['status'] == 'illustrative_not_game_formula', 'explicit evidence boundary')
check('negative_inputs_clamp_to_zero', engine.Scenario('n', -1, 10, xp_per_90=1).modeled_xp() == 0, 'model input handling')
result = {'all_pass': all(c['passed'] for c in checks), 'checks': checks, 'summary': {'count': len(checks), 'passed': sum(c['passed'] for c in checks), 'validation_scope': 'offline illustrative-model checks; no game reverse-engineering validation', 'exact_formula_recovered': False}}
(HERE / 'verify_result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
raise SystemExit(0 if result['all_pass'] else 1)
