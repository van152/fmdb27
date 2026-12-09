# T25 Delivery Summary — FM27 World-Simulation Reverse Engineering

## Scope
Retirement, Injury, Newgen/Youth Intake, Morale/Cohesion engines in `game_plugin.dll`
(FM27 Steam build 26797085), verified read-only against live `fm.exe` PID 2436.

## Products (all in `tracks/t25_morale_injury_newgen/out/`)
1. `REPORT.md` — full technical report: function RVAs, pseudocode logic, struct fields, constants, live verification stats
2. `world_sim_formulas.json` — structured RVA/constant/offset pool summary
3. `verify_world_sim.py` — re-runnable read-only live verification script
4. `verify_result.json` — live verification results (machine-readable)
5. `DONE.md` — this summary

## Key reverse-engineered results
| System | Global RVA | Instance | Vtable RVA | Main func RVA |
|---|---|---|---|---|
| RETIREMENT_MANAGER | 0x586F870 | 0xAFD2F6A880 | 0x5036CF0 | 0x2F6DDE0 |
| INJURY_MANAGER | 0x586F868 | 0xAFD28921D0 | 0x5035848 | 0x2F09910 |
| REGENERATION_MANAGER (Newgen) | — | — | 0x504B6E0 | 0x31546D0 |
| MORALE_MANAGER | 0x587C6D8 | 0xB0D27A5700 | 0x4F6CBB8 | 0x2511CF0 |

## Recovered formulas / constants
- **Retirement**: max age 76 (0x4C); DOB packed `year<<16\|doy`; days magic `0x5C29`; base year 0x76C; 365 days/year; skip flags `+0x14 & 4`, `+0x16 > 4`; retirement record 0x58 bytes via allocator `0xC62B0`.
- **Injury**: injury proneness attr at player `+0x18F`; f32 factors 0.4 / 20.0 / 0.8 (load/severity/recovery).
- **Morale**: morale byte at player `+0x26C` (0..100); f64 factors 100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2; flags `0x58791CF`, `0x5879199`.
- **Newgen**: intake month == 7 (July); enable flag `0x58791C6`; attribute tables `+0x22C` / `+0x1EC`; 15-entry loop; allocator `0xC62B0`.

## Live verification (1,200 of 32,881 players, read-only)
- CA ≤ PA: 1,200/1,200 pass (0 violations)
- Morale 0..100: 1,200/1,200 pass
- Max age 76 respected: 0 players over 76
- PA > 0: 1,200/1,200
- Manager pointers match task baselines (retirement 0xAFD2F6A880, injury 0xAFD28921D0)
- Current date: 2027-d305 (raw 0x7EB0131)

## Limitations (honest)
- Exact per-field injury probability/severity equation and morale delta equation require deeper call-chain consumption beyond the recovered constants.
- Hidden attribute slots `0x27/0x28/0x42` unresolved (per t21b_attr_space); no scout/UI visibility rule located.
- Team-cohesion scalar offset / daily team-update formula not located.

## Safety
No debugger attach, no breakpoints, no thread suspend, no memory write, no full heap dump. Single broker lock + 6 GB RAM watchdog enforced throughout.
