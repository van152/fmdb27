# EXT-1 DONE

Acceptance completed on 2026-11-28.

- `ext1_basic_people.py --selftest`: exit 0; 701,095 rows; rebuild diff 0.
- `ext1_people_unicorn.py --selftest`: exit 0; 5,000 native rows; person types 1–5.
- `ext1_people_pure_py.py --selftest`: exit 0; 701,095 rows + 28-byte footer; diff 0; 5,000/5,000 Oracle row boundaries match.
- `ext1_people_attributes_l3.py --selftest`: exit 0; 54/54 player core GET/SET proofs; 37/38 internal non-player GET/SET proofs; 31 current public coach properties; 20 stars including 6 women; 18 managers.

Final reports:

- `reports/ext1_people_l3_schema.json`
- `reports/ext1_people_report.md`

Evidence level is L3. No L4 claim. Documented negative results include the type-9 isolated Unicorn construction failure, the absent NDec setter, three unsupported FM24 legacy coach codes, the Oracle string-comparison stub, and schema-only expanded fields without direct editor 4CC references. Bit-exact round-trip writing was not completed.
