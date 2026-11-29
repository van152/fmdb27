#!/usr/bin/env python3
"""Fail closed on private data, proprietary assets, and oversized exports."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".work"}
FORBIDDEN_SUFFIXES = {".dat", ".fmf", ".dbc", ".bin", ".i64", ".idb", ".exe", ".dll", ".sqlite", ".sqlite3", ".db", ".xml", ".c", ".h", ".o", ".lib", ".zip", ".7z", ".rar"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".ini", ".cfg", ".sh", ".ps1", ".bat"}
PRIVATE_TEXT = (
    "Users" + chr(92) + "oak",
    "D:" + chr(92) + "tmp2b",
    "Z:" + chr(92) + "game",
    bytes.fromhex("e4b896e7958c302e332e38").decode(),
    bytes.fromhex("e4b8ade59bbd35e7baa7e88194e8b59b").decode(),
    bytes.fromhex("e8a5bfe58c97e4bd93e882b2").decode(),
    "s1" + "mple",
    "Yat" + "oro",
    "C:" + chr(92) + "Program Files" + chr(92) + "IDA",
)
INTERNAL_TEXT = (
    "gpt" + "-6", "gpt" + "-5", "deep" + "seek", "dev" + "seek", "open" + "ai-codex",
    "nem" + "otron", "sense" + "nova", "hy4" + "flash", "code" + "buddy",
    "pi " + "Worker", "pi " + bytes.fromhex("e5ad90e4bba3e79086").decode(),
    bytes.fromhex("e5a496e983a8").decode() + " " + "IDE",
    bytes.fromhex("e4b8bb").decode() + bytes.fromhex("e68ea7").decode(),
    bytes.fromhex("e68c87e68ca5e5ae98").decode(),
)
SECRET_TEXT = ("sk" + "-", "api" + "_key", "Bearer" + " ", "BEGIN " + "RSA PRIVATE KEY",
               "BEGIN " + "OPENSSH PRIVATE KEY", "BEGIN " + "EC PRIVATE KEY")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
DRIVE_RE = re.compile(r"(?i)\b[A-Z]:[\\/](?:Users|tmp2b|game|Program Files)[\\/]")
INTERNAL_WAVE_RE = re.compile(r"(?i)\bwave[ -]?[0-9]+\b")


def scan(root: Path) -> dict:
    issues = []
    total = 0
    count = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(base) / name
            count += 1
            try:
                size = path.stat().st_size
            except OSError as exc:
                issues.append(f"cannot stat {path.relative_to(root)}: {exc}")
                continue
            total += size
            rel = path.relative_to(root).as_posix()
            if path.suffix.lower() in FORBIDDEN_SUFFIXES:
                issues.append(f"forbidden extension: {rel}")
            if size > 10 * 1024 * 1024:
                issues.append(f"file exceeds 10 MiB: {rel} ({size} bytes)")
            if path.suffix.lower() not in TEXT_SUFFIXES and not name.startswith(".env"):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                issues.append(f"non-UTF-8 text file: {rel}")
                continue
            for kind, needles in (("private", PRIVATE_TEXT), ("internal", INTERNAL_TEXT), ("secret", SECRET_TEXT)):
                for needle in needles:
                    if needle.casefold() in text.casefold():
                        issues.append(f"{kind} marker in {rel}: {needle!r}")
            if EMAIL_RE.search(text):
                issues.append(f"email address in {rel}")
            for match in DRIVE_RE.finditer(text):
                issues.append(f"local absolute path in {rel}: {match.group(0)!r}")
            for match in INTERNAL_WAVE_RE.finditer(text):
                issues.append(f"internal scheduling marker in {rel}: {match.group(0)!r}")
    if total >= 30 * 1024 * 1024:
        issues.append(f"repository payload is {total} bytes; expected less than 30 MiB")
    return {"root": str(root), "files": count, "bytes": total, "issues": issues, "ok": not issues}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable results")
    args = parser.parse_args()
    result = scan(ROOT)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Scanned {result['files']} files, {result['bytes']} bytes")
        for issue in result["issues"]:
            print(f"FAIL: {issue}")
        print("OSS cleanliness: " + ("PASS" if result["ok"] else "FAIL"))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
