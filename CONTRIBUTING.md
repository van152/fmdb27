# Contributing

Contributions are welcome: interoperability metadata, offline tests, parser fixes, and clearer documentation are especially useful.

- Do not submit proprietary game files, extracted databases, localization dumps, executable code, IDA projects, or decompiler output.
- Do not include personal paths, credentials, private identifiers, or internal logs.
- Keep tools parameterized through environment variables or CLI options; never hardcode local installation paths.
- Add offline synthetic-byte tests for codec changes and run `python scripts/audit_oss_cleanliness.py` before submitting.
- Run the test suite with `python -m unittest discover -s tests -v`.
- By contributing, you agree to release your original contribution under CC0-1.0.
