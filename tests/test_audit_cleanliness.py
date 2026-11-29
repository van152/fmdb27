from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "audit_oss_cleanliness.py"
SPEC = importlib.util.spec_from_file_location("audit_oss_cleanliness", MODULE_PATH)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class CleanlinessAuditTests(unittest.TestCase):
    def test_clean_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tool.py").write_text("print('hello')\n", encoding="utf-8")
            (root / "README.md").write_text("# Example\n", encoding="utf-8")
            result = audit.scan(root)
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(result["files"], 2)

    def test_private_path_and_secret_markers_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = "Users" + chr(92) + "oak"
            (root / "leak.txt").write_text(marker + "\n", encoding="utf-8")
            result = audit.scan(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("private marker" in issue for issue in result["issues"]))

    def test_forbidden_game_asset_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "asset.dat").write_bytes(b"synthetic")
            result = audit.scan(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("forbidden extension" in issue for issue in result["issues"]))

    def test_oversized_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (root / "large.json").open("wb") as handle:
                handle.truncate(10 * 1024 * 1024 + 1)
            result = audit.scan(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("exceeds 10 MiB" in issue for issue in result["issues"]))

    def test_work_directory_is_not_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".work").mkdir()
            (root / ".work" / "private.dat").write_bytes(b"x")
            result = audit.scan(root)
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(result["files"], 0)

    def test_internal_scheduling_marker_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = "wave" + " 2"
            (root / "internal.txt").write_text(marker, encoding="utf-8")
            result = audit.scan(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("internal scheduling marker" in issue for issue in result["issues"]))

    def test_git_directory_is_not_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / ".git" / "private.dat").write_bytes(b"x")
            result = audit.scan(root)
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(result["files"], 0)


if __name__ == "__main__":
    unittest.main()
