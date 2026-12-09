#!/usr/bin/env python3
"""Fail closed on private data, proprietary assets, and raw reverse-engineering exports.

Policy (2026-12 revision, second pass)
--------------------------------------
* Nothing extracted from the game ships. The prohibited extension list covers containers,
  databases, IDA projects and binaries; localization text, DLL string tables and real entity
  name lists are refused by content, not by extension.
* Raw reverse-engineering data tables do not ship either. Research deliverables are prose
  reports, re-implementation code and the ``verification.json`` a script writes about itself;
  measured dumps (byte heatmaps, per-object profiles, snapshot diffs, offset tables) stay in
  the private worktree and are reproducible with the collectors in ``scripts/``.
* Model identifiers are publishable; access channels, hosts and harnesses are not, so the
  internal marker list blocks vendor/relay names only.
* Personal worktree paths, credentials and email addresses are private by construction; the
  published tree uses ``FM_DYNAMIC_ROOT``-style environment variables instead.
"""
from __future__ import annotations

import argparse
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
    "E:" + chr(92) + "dev" + chr(92) + "tmp2b",
    "E:/dev" + "/" + "tmp2b",
    "Z:" + chr(92) + "game",
    "C:" + chr(92) + "Program Files" + chr(92) + "IDA",
)
# 渠道 / 宿主 / 编排术语：不对外。模型名允许出现。
INTERNAL_TEXT = (
    "dev" + "seek", "open" + "ai-codex", "sense" + "nova", "code" + "buddy",
    "dot" + "cloud", "open" + "code", "model" + "-tuner",
    "pi " + "Worker", "pi " + bytes.fromhex("e5ad90e4bba3e79086").decode(),
    bytes.fromhex("e5a496e983a8").decode() + " " + "IDE",
    bytes.fromhex("e4b8bb").decode() + bytes.fromhex("e68ea7").decode(),
    bytes.fromhex("e68c87e68ca5e5ae98").decode(),
)
# 厂商词本身会合法出现在游戏引擎研究里，因此只在“渠道用法”上下文拦截
INTERNAL_RE = (
    re.compile(r"(?i)\b" + "nvi" + "dia" + r"\s*[/)、（(：:]"),
    re.compile(r"(?i)[（(]\s*" + "nvi" + "dia"),
)
SECRET_TEXT = ("api" + "_key", "Bearer" + " ", "BEGIN " + "RSA PRIVATE KEY",
               "BEGIN " + "OPENSSH PRIVATE KEY", "BEGIN " + "EC PRIVATE KEY")
SECRET_RE = re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
DRIVE_RE = re.compile(r"(?i)\b[A-Z]:[\\/](?:Users|tmp2b|game|Program Files|dev)[\\/]")

FILE_LIMIT = 25 * 1024 * 1024
REPO_LIMIT = 512 * 1024 * 1024
NO_RAW_ROOTS = ("reports/dynamic", "reports/fm24-db", "reports/fm27-db", "reports/fm27game")
NO_RAW_SUFFIXES = {".csv", ".tsv", ".parquet", ".xlsx", ".npy", ".npz", ".pkl"}
NO_RAW_JSON_EXEMPT = {"verification.json"}


def check_no_raw_exports(root: Path, issues: list[str]) -> None:
    for sub in NO_RAW_ROOTS:
        target = root / sub
        if not target.is_dir():
            continue
        for base, dirs, files in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                p = Path(base) / name
                rel = p.relative_to(root).as_posix()
                ext = p.suffix.lower()
                if ext in NO_RAW_SUFFIXES:
                    issues.append(f"raw export table under {sub}: {rel}")
                elif ext == ".json" and name not in NO_RAW_JSON_EXEMPT:
                    issues.append(f"data blob under {sub} (only verification.json ships): {rel}")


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
            if size > FILE_LIMIT:
                issues.append(f"file exceeds {FILE_LIMIT // 1048576} MiB: {rel} ({size} bytes)")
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
            if SECRET_RE.search(text):
                issues.append(f"secret marker in {rel}: api key shape")
            for pattern in INTERNAL_RE:
                hit = pattern.search(text)
                if hit:
                    issues.append(f"internal marker in {rel}: channel form {hit.group(0)!r}")
            if EMAIL_RE.search(text):
                issues.append(f"email address in {rel}")
            for match in DRIVE_RE.finditer(text):
                issues.append(f"local absolute path in {rel}: {match.group(0)!r}")
    if total >= REPO_LIMIT:
        issues.append(f"repository payload is {total} bytes; expected less than {REPO_LIMIT} bytes")
    check_no_raw_exports(root, issues)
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
