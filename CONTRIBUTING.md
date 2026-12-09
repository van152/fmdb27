# Contributing

Contributions are welcome: interoperability metadata, offline tests, parser fixes, and clearer documentation are especially useful.

- Do not submit proprietary game files, extracted databases, localization text, executable code, IDA projects, or decompiler output.
- Small derived measurement tables are welcome. Keep each file at or below 256 KiB, register it in
  `reports/dynamic/RAW_DATA_MANIFEST.json` with `path`, `bytes` and `sha256`, and keep the whole batch
  under 4 MiB. Tables must carry your own measurements — offsets, strides, counts, fitted constants —
  not localization strings, real entity names, or byte dumps of shipped files.
- Model identifiers may appear in research reports. Access channels, hosts and harnesses must be
  written as `CH-*` aliases; the mapping is kept private.
- Do not include personal paths, credentials, private identifiers, or internal logs.
- Keep tools parameterized through environment variables or CLI options; never hardcode local installation paths.
- Add offline synthetic-byte tests for codec changes and run `python scripts/audit_oss_cleanliness.py` before submitting.
- Run the test suite with `python -m unittest discover -s tests -v`.
- By contributing, you agree to release your original contribution under CC0-1.0.
