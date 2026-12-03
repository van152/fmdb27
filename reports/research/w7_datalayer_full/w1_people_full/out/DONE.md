# W1 people full — completion status

- Full-file readers executed: people, basic_people, history, language.
- Passed: people 701,095 rows / diff 0 / Oracle mismatches 0; basic_people 701,095 rows / rebuild diff 0; histories 25/25 checks; language 800/800 members byte-exact.
- Evidence boundary: L1/L2/L3 as stated in `REPORT.md`; L4 not performed.
- **Status: PARTIAL** against the requested acceptance scope. Complete name-pool join and flattened export of all people_db fields/attributes, and a full per-person history join/SQLite warehouse, were not produced. No unknown branches were skipped or inferred.
- Artifacts and detailed limitations: `REPORT.md`.
