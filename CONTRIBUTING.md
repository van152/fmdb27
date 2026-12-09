# Contributing

Contributions are welcome: interoperability metadata, offline tests, parser fixes, and clearer documentation are especially useful.

- Do not submit proprietary game files, extracted databases, localization text, executable code, IDA projects, or decompiler output.
- Do not submit raw reverse-engineering exports: byte heatmaps, per-object memory profiles, snapshot diffs, offset grids or per-player tables. Ship the report, the re-implementation and the `verification.json` your own script wrote; put the numbers that matter inline in the report and leave the bulk data in your worktree.
- Model identifiers may appear in research reports. Access channels, hosts and harnesses must be
  written as `CH-*` aliases; the mapping is kept private.
- Do not include personal paths, credentials, private identifiers, or internal logs.
- Keep tools parameterized through environment variables or CLI options; never hardcode local installation paths.
- Add offline synthetic-byte tests for codec changes and run `python scripts/audit_oss_cleanliness.py` before submitting.
- Run the test suite with `python -m unittest discover -s tests -v`.
- By contributing, you agree to release your original contribution under CC0-1.0.
