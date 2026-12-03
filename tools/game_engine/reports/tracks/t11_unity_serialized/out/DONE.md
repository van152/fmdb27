# T11 DONE

- `lib/unity_serialized.py` implemented: v22 SerializedFile + UnityFS v8 CAB parsing, TypeTree decoding, object table, script/external/reference tables.
- `tracks/t11_unity_serialized/out/serialized_file_spec.json` generated.
- `tracks/t11_unity_serialized/out/global_managers_dump.json` generated.
- `tracks/t11_unity_serialized/out/ui_styles_parsed_sample.json` generated.
- `tracks/t11_unity_serialized/out/REPORT.md` written (Simplified Chinese).
- `scripts/t11_verify.py --selftest` passes with RC=0.
- No game execution, no writes to the read-only game directory, no network access.
