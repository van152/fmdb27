# A3 Round 3 — position FourCC and caller/callee trace

Static-only; source PE and atlas opened read-only.

## Exact FourCC immediate hits

- `WeGK` (`0x5765474b`) at `0x1415cf0d3` in `0x1415ceef0`: `cmp edx, 0x5765474b`.
- `WeGK` (`0x5765474b`) at `0x1415d05fc` in `0x1415d0290`: `cmp edx, 0x5765474b`.
- `WeGK` (`0x5765474b`) at `0x1415d2978` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x5765474b`.
- `WeDL` (`0x5765444c`) at `0x1415cf0bb` in `0x1415ceef0`: `cmp edx, 0x5765444c`.
- `WeDL` (`0x5765444c`) at `0x1415d02c0` in `0x1415d0290`: `cmp edx, 0x5765444c`.
- `WeDL` (`0x5765444c`) at `0x1415d29a4` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x5765444c`.
- `WeDR` (`0x57654452`) at `0x1415cf0c7` in `0x1415ceef0`: `cmp edx, 0x57654452`.
- `WeDR` (`0x57654452`) at `0x1415d02cc` in `0x1415d0290`: `cmp edx, 0x57654452`.
- `WeDR` (`0x57654452`) at `0x1415d29d0` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57654452`.
- `WeDC` (`0x57654443`) at `0x1415cf2b3` in `0x1415ceef0`: `cmp edx, 0x57654443`.
- `WeDC` (`0x57654443`) at `0x1415d056c` in `0x1415d0290`: `cmp edx, 0x57654443`.
- `WeDC` (`0x57654443`) at `0x1415d29fc` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57654443`.
- `WWBL` (`0x5757424c`) at `0x1415cefd8` in `0x1415ceef0`: `cmp edx, 0x5757424c`.
- `WWBL` (`0x5757424c`) at `0x1415d0380` in `0x1415d0290`: `cmp edx, 0x5757424c`.
- `WWBL` (`0x5757424c`) at `0x1415d2b88` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x5757424c`.
- `WWBR` (`0x57574252`) at `0x1415cf2a7` in `0x1415ceef0`: `cmp edx, 0x57574252`.
- `WWBR` (`0x57574252`) at `0x1415d0560` in `0x1415d0290`: `cmp edx, 0x57574252`.
- `WWBR` (`0x57574252`) at `0x1415d2bb4` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57574252`.
- `WDMC` (`0x57444d43`) at `0x1415cefcc` in `0x1415ceef0`: `cmp edx, 0x57444d43`.
- `WDMC` (`0x57444d43`) at `0x1415d0374` in `0x1415d0290`: `cmp edx, 0x57444d43`.
- `WDMC` (`0x57444d43`) at `0x1415d2a28` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57444d43`.
- `WeML` (`0x57654d4c`) at `0x1415cf1f3` in `0x1415ceef0`: `cmp edx, 0x57654d4c`.
- `WeML` (`0x57654d4c`) at `0x1415d041c` in `0x1415d0290`: `cmp edx, 0x57654d4c`.
- `WeML` (`0x57654d4c`) at `0x1415d2a54` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57654d4c`.
- `WeMR` (`0x57654d52`) at `0x1415cf038` in `0x1415ceef0`: `cmp edx, 0x57654d52`.
- `WeMR` (`0x57654d52`) at `0x1415d0428` in `0x1415d0290`: `cmp edx, 0x57654d52`.
- `WeMR` (`0x57654d52`) at `0x1415d2a80` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57654d52`.
- `WeMC` (`0x57654d43`) at `0x1415cf1e7` in `0x1415ceef0`: `cmp edx, 0x57654d43`.
- `WeMC` (`0x57654d43`) at `0x1415d0608` in `0x1415d0290`: `cmp edx, 0x57654d43`.
- `WeMC` (`0x57654d43`) at `0x1415d2aac` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57654d43`.
- `WAML` (`0x57414d4c`) at `0x1415cf253` in `0x1415ceef0`: `cmp edx, 0x57414d4c`.
- `WAML` (`0x57414d4c`) at `0x1415d04c4` in `0x1415d0290`: `cmp edx, 0x57414d4c`.
- `WAML` (`0x57414d4c`) at `0x1415d2ad8` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57414d4c`.
- `WAMR` (`0x57414d52`) at `0x1415cefc0` in `0x1415ceef0`: `cmp edx, 0x57414d52`.
- `WAMR` (`0x57414d52`) at `0x1415d04d0` in `0x1415d0290`: `cmp edx, 0x57414d52`.
- `WAMR` (`0x57414d52`) at `0x1415d2b04` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57414d52`.
- `WAMC` (`0x57414d43`) at `0x1415cf247` in `0x1415ceef0`: `cmp edx, 0x57414d43`.
- `WAMC` (`0x57414d43`) at `0x1415d04b8` in `0x1415d0290`: `cmp edx, 0x57414d43`.
- `WAMC` (`0x57414d43`) at `0x1415d2b30` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57414d43`.
- `WeST` (`0x57655354`) at `0x1415cf044` in `0x1415ceef0`: `cmp edx, 0x57655354`.
- `WeST` (`0x57655354`) at `0x1415d0698` in `0x1415d0290`: `cmp edx, 0x57655354`.
- `WeST` (`0x57655354`) at `0x1415d2b5c` in `0x1415d2820`: `mov dword ptr [rbp - 0x10], 0x57655354`.

## Seed function map

- `0x1415ceef0`: indexed=True, size=2367, instructions=581, direct callees=44, direct callers=1.
- `0x1415d0290`: indexed=True, size=9610, instructions=2430, direct callees=101, direct callers=0.
- `0x1415d2820`: indexed=True, size=960, instructions=245, direct callees=42, direct callers=1.
- `0x140d92820`: indexed=True, size=646, instructions=183, direct callees=16, direct callers=3.
- `0x1404cb280`: indexed=True, size=765, instructions=215, direct callees=25, direct callers=1.
- `0x1409612e0`: indexed=True, size=4578, instructions=1228, direct callees=48, direct callers=3.
- `0x140fd9b90`: indexed=True, size=1077, instructions=289, direct callees=1, direct callers=1.
- `0x140fd78e0`: indexed=True, size=5413, instructions=1372, direct callees=108, direct callers=1.

Full Capstone bodies, byte sequences, callsites, callers and RIP references are in `a3_round3_position_deep_trace.json`. The one-hop set records direct call graph neighbors only.

## Evidence conclusion

- Exact comparisons and constants establish position-code handling, but do not by themselves establish numeric position-score consumption or RCA weighting.
- Atlas call edges include direct calls only; indirect calls/vtable dispatch and computed table indexing require separate CFG/data-flow analysis.
- The left_foot/right_foot string references in 0x1404CB280 are serialized/config-name references; no proof of a native object load/store or RCA coefficient follows from names alone.
- No proven native RCA/weight consumer or callable Unicorn target identified; do not inject synthetic or real records into a speculative function.

The candidate at `0x1404CB280` references `left_foot`/`right_foot` in a serialized-name context; that is not proof of foot-weight arithmetic. Position switch hits at `0x1415CEEF0`, `0x1415D0290`, and `0x1415D2820` establish code handling/dispatch of position identifiers, not RCA scoring. The direct caller chain does not establish a scoring routine. No Unicorn oracle was run because no target with validated ABI, native-player field offsets, and complete dependency model was found.
