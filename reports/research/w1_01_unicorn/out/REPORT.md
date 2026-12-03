# FM27 numbered table wire trace

`editor.exe` factory `0x1406fcab0`. L4=0.
SHA-256: `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`.

79/79 meet their trace criterion: {'sample_fixed': 22, 'sample_variable': 14, 'closed': 43}.

## FM27 reader and boundaries

- L3: The archive caller reads the factory flag at `0x1406e532f`, calls the factory at `0x1406e5346`, and invokes `[vptr+0x88]` (slot 17) at `0x1406e5374`. Therefore the tracer starts with slot 17, not the FM24 slot-19 assumption. A bounded slot-19 comparison is recorded when slot 17 fails its criterion; see the per-table reader below.
- Numbered payload version is `0x0fa0`. The outer `0x0ea9/9` pair also feeds reader context `+0x720/+0x722` (see `0x140ad4740` and `0x1407ef69d`). Global revision gates include `0x140fbb49d` and `0x140fbb69c`.
- `closed`: all declared rows traced, exact cursor at the 9-byte footer, and footer marker `00 00 00 00 01` verified. The final u32 is retained verbatim; its semantics are not asserted.
- `sample_fixed`: at least 50 machine-decoded rows with one observed stride and the exact full-table size equation; unsampled rows were not replayed.
- `sample_variable`: at least 50 machine-decoded rows with multiple lengths and each sampled ordinal / equal dbid and uid verified from the trailing 12-byte object identity read; no full-table closure is claimed.
- The emulator supplies zeroed pools, empty cross-reference vectors, a non-interning string reader and selected host stubs. This is not a claim that all runtime state or resolved objects match the live editor.

| Table | Status | Slot | Rows (traced / target / declared) | End / footer | Error |
|---|---|---:|---|---|---|
| server/0 | sample_fixed | 17 | 50 / 50 / 3902 | 3863 / 300467 |   |
| server/2 | sample_fixed | 17 | 50 / 50 / 58475 | 2163 / 2514438 |   |
| server/3 | sample_variable | 17 | 50 / 50 / 100432 | 38052 / 19568855 |   |
| server/5 | closed | 17 | 7 / 7 / 7 | 349 / 349 |   |
| server/6 | closed | 17 | 136 / 136 / 136 | 6541 / 6541 |   |
| server/7 | closed | 17 | 180 / 180 / 180 | 19298 / 19298 |   |
| server/8 | closed | 17 | 126 / 126 / 126 | 5239 / 5239 |   |
| server/9 | closed | 17 | 502 / 502 / 502 | 437093 / 437093 |   |
| server/10 | closed | 17 | 251 / 251 / 251 | 512253 / 512253 |   |
| server/12 | sample_variable | 17 | 50 / 50 / 33608 | 6139 / 4385544 |   |
| server/18 | sample_variable | 17 | 50 / 50 / 1681 | 2943 / 112313 |   |
| server/19 | closed | 17 | 28 / 28 / 28 | 2225 / 2225 |   |
| server/21 | sample_fixed | 17 | 50 / 50 / 52406 | 9063 / 9485499 |   |
| server/22 | closed | 17 | 691 / 691 / 691 | 54602 / 54602 |   |
| server/23 | closed | 17 | 288 / 288 / 288 | 4045 / 4045 |   |
| server/24 | sample_variable | 17 | 512 / 512 / 100930 | 98194 / 10436301 |   |
| server/25 | sample_variable | 17 | 50 / 50 / 8084 | 17734 / 1690902 |   |
| server/26 | sample_fixed | 17 | 50 / 50 / 111809 | 3463 / 7714834 |   |
| server/27 | closed | 17 | 398 / 398 / 398 | 52076 / 52076 |   |
| server/29 | sample_fixed | 19 | 50 / 50 / 11796 | 3963 / 931897 |   |
| server/30 | sample_fixed | 17 | 50 / 50 / 104712 | 1713 / 3560221 |   |
| server/31 | sample_fixed | 17 | 50 / 50 / 27632 | 1063 / 580285 |   |
| server/32 | closed | 17 | 144 / 144 / 144 | 11791 / 11791 |   |
| server/33 | sample_fixed | 17 | 50 / 50 / 35522 | 3963 / 2806251 |   |
| server/34 | sample_fixed | 17 | 50 / 50 / 9097 | 2213 / 400281 |   |
| server/35 | closed | 17 | 924 / 924 / 924 | 13873 / 13873 |   |
| server/36 | sample_variable | 17 | 50 / 50 / 8276 | 4974 / 706289 |   |
| server/37 | sample_fixed | 17 | 50 / 50 / 558864 | 2013 / 22354573 |   |
| server/38 | sample_fixed | 17 | 50 / 50 / 3577 | 1963 / 139516 |   |
| server/39 | closed | 17 | 127 / 127 / 127 | 5347 / 5347 |   |
| server/41 | closed | 17 | 173 / 173 / 173 | 77325 / 77325 |   |
| server/42 | sample_fixed | 17 | 50 / 50 / 19641 | 1313 / 510679 |   |
| server/43 | closed | 17 | 1290 / 1290 / 1290 | 59353 / 59353 |   |
| server/45 | sample_variable | 17 | 50 / 50 / 99066 | 4654 / 8908517 |   |
| server/46 | closed | 17 | 7 / 7 / 7 | 188 / 188 |   |
| server/47 | sample_variable | 17 | 50 / 50 / 2532 | 2723 / 111580 |   |
| server/48 | sample_variable | 17 | 50 / 50 / 5974 | 4308 / 513031 |   |
| server/49 | sample_fixed | 17 | 50 / 50 / 1038650 | 1813 / 37391413 |   |
| server/50 | closed | 17 | 69 / 69 / 69 | 1807 / 1807 |   |
| server/51 | closed | 17 | 31 / 31 / 31 | 726 / 726 |   |
| server/52 | closed | — | 0 / 0 / 0 | 13 / 13 |   |
| server/56 | closed | 17 | 6 / 6 / 6 | 91 / 91 |   |
| server/57 | closed | — | 0 / 0 / 0 | 13 / 13 |   |
| server/58 | closed | 17 | 6 / 6 / 6 | 283 / 283 |   |
| server/59 | sample_variable | 17 | 50 / 50 / 11226 | 1233 / 257165 |   |
| server/60 | closed | 17 | 61 / 61 / 61 | 1416 / 1416 |   |
| server/61 | closed | — | 0 / 0 / 0 | 13 / 13 |   |
| server/62 | sample_fixed | 17 | 50 / 50 / 41414 | 2113 / 1739401 |   |
| server/63 | closed | 17 | 2 / 2 / 2 | 53 / 53 |   |
| server/64 | sample_fixed | 17 | 50 / 50 / 8728 | 1063 / 183301 |   |
| server/65 | sample_fixed | 17 | 50 / 50 / 2663 | 1563 / 82566 |   |
| server/66 | closed | 17 | 901 / 901 / 901 | 21637 / 21637 |   |
| server/67 | sample_fixed | 17 | 50 / 50 / 6767 | 1563 / 209790 |   |
| server/68 | closed | 17 | 253 / 253 / 253 | 7856 / 7856 |   |
| server/69 | closed | 17 | 788 / 788 / 788 | 24441 / 24441 |   |
| server/70 | sample_fixed | 17 | 50 / 50 / 13408 | 2013 / 536333 |   |
| server/71 | sample_variable | 17 | 50 / 50 / 581205 | 6536 / 61577540 |   |
| server/72 | closed | 17 | 459 / 459 / 459 | 31075 / 31075 |   |
| server/73 | closed | — | 0 / 0 / 0 | 13 / 13 |   |
| client/0 | sample_fixed | 17 | 50 / 50 / 3902 | 3863 / 300467 |   |
| client/2 | sample_fixed | 17 | 50 / 50 / 58475 | 2163 / 2514438 |   |
| client/3 | sample_variable | 17 | 50 / 50 / 100432 | 4394 / 8263106 |   |
| client/5 | closed | 17 | 7 / 7 / 7 | 251 / 251 |   |
| client/6 | closed | 17 | 136 / 136 / 136 | 2189 / 2189 |   |
| client/7 | closed | 17 | 180 / 180 / 180 | 18038 / 18038 |   |
| client/8 | closed | 17 | 126 / 126 / 126 | 5239 / 5239 |   |
| client/9 | closed | 17 | 502 / 502 / 502 | 42273 / 42273 |   |
| client/10 | closed | 17 | 251 / 251 / 251 | 27813 / 27813 |   |
| client/18 | sample_variable | 17 | 50 / 50 / 1681 | 2943 / 112313 |   |
| client/19 | closed | 17 | 28 / 28 / 28 | 2169 / 2169 |   |
| client/21 | sample_fixed | 17 | 50 / 50 / 52406 | 1913 / 1991441 |   |
| client/22 | closed | 17 | 691 / 691 / 691 | 8996 / 8996 |   |
| client/23 | closed | 17 | 288 / 288 / 288 | 4045 / 4045 |   |
| client/25 | sample_fixed | 17 | 50 / 50 / 8084 | 6363 / 1026681 |   |
| client/27 | closed | 17 | 398 / 398 / 398 | 52076 / 52076 |   |
| client/35 | closed | 17 | 924 / 924 / 924 | 13873 / 13873 |   |
| client/41 | closed | 17 | 173 / 173 / 173 | 77325 / 77325 |   |
| client/47 | sample_variable | 17 | 50 / 50 / 2532 | 2723 / 111580 |   |
| client/56 | closed | 17 | 6 / 6 / 6 | 91 / 91 |   |
