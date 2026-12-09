# T35-04 delivery status

**Verification update: 18/18 checks pass, including read-only validation against the live PID 29412.** This is a partial evidence-bounded delivery, not a completed full competition-engine reverse engineering.

Created in this directory:
- `reimpl_competition_rules.py` — evidence-bounded implementation for five previously documented GRM predicates / rules; includes a generic opt-in standings helper, not claimed as game logic.
- `REPORT.md` — findings, provenance and unresolved domains.
- `competition_rules_catalog.json` — structured evidence and explicit gaps.
- `verify_competition_rules.py` and `verify_result.json` — model tests, 5,000 synthetic cases, and 11 read-only live checks.

Live evidence: PID `29412`, module base `0x7ff9bede0000`, GRM pointer and alias `0x8249022fd0`, vtable `0x7ff9c3bf9468`, state `GRM+0x29A=1`, rule version `1684`, date raw `0x7EB0131`. Verification reports 18/18 checks passing and `all_pass: true`. The process was only read through `t25_live_broker.py`; no native game function was called. The 5,000 cases are synthetic, not live objects. Full comparator, registration eligibility, scheduling, finance/qualification chains and two corrective rounds remain outstanding; do not interpret `all_pass` as full-engine completion.
