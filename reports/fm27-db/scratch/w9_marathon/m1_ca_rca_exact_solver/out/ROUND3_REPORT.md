# 第3轮：权重指纹静态搜索

Generated 280 exact candidate signatures from round-1 observational regressions.

## Binary scan

- game_plugin.dll: 20086 exact byte coincidences (hit list capped at 20,000; not an exhaustive count); SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`; scanned sections: .rodata, .xpdata, .debug$P, .00cfg, .sdata, .debug, .xtls, .tls, .xdata, .xtext, .reloc; 
- editor.exe: 20084 exact byte coincidences (hit list capped at 20,000; not an exhaustive count); SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`; scanned sections: .udata, .text1, .tls$, .edata, .rdata, .xdata, .xcode, .impdata, .rsrc, .00cfg; 

## RVA atlas `<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`

- Weight-name strings: 153; matching direct refs: 91; calls near initializer candidate: 0.

Search uses case-insensitive `WeGK/WeST/WeCA/WeRC/RCA/Current Ability` labels; atlas metadata is not function decompilation.

## Evidence caveats

- The first-round coefficients are predictive regression estimates, not engine weights; using them as signatures is exploratory, not validated identification.
- No exact byte hits do not disprove a weight table. A hit does not establish semantics without cross-references and data-flow confirmation.
- No executable was launched, attached, or modified. All binaries and atlas DB were opened read-only.
