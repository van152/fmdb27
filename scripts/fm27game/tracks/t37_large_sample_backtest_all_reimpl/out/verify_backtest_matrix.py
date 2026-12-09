"""Fail-closed structural check for T37 backtest inventory; not a live-game verifier."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
matrix = json.loads((HERE / "BACKTEST_MATRIX.json").read_text(encoding="utf-8"))
modules = matrix["modules"]
assert len(modules) == 33, f"expected 33 entries, got {len(modules)}"
assert len({m['module'] for m in modules}) == 33, "duplicate modules"
assert all((HERE / m["module"]).is_file() for m in modules), "missing copied reimpl"
assert all(m["live_backtest_samples"] == 0 for m in modules)
assert all(m["mae"] is None and m["max_error"] is None and m["hit_rate"] is None for m in modules)
assert all(m["backtest_status"] == "BLOCKED_NO_RUNNING_GAME" for m in modules)
print("inventory PASS (33 files); live backtest BLOCKED, metrics intentionally null")
