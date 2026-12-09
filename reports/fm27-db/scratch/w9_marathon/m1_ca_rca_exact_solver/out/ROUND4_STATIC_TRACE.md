# 第4轮：editor.exe CA/PA 静态追踪

- Binary: `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`
- SHA-256: `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`; ImageBase `0x140000000`
- Named-string occurrences: 12; executable RIP-relative references: 0

## CA/PA string references (Capstone x64)

## Interpretation

- This traces references to named strings only; indirect vtable dispatch and stripped numeric-only routines may not reference strings.
- A nearby instruction sequence is not a complete function body. This is static evidence, not proof of CA computation.
- No validated candidate weight table/function was found in round 3, so no constants are interpreted as engine weights.

Round-3 exact byte matches were high-volume coincidences and did not nominate a validated table; therefore this round follows named CA/PA strings in editor.exe rather than disassembling a speculative candidate.
