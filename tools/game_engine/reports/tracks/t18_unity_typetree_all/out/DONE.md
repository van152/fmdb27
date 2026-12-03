# T18 DONE

- `lib/unity_typetree.py` implements recursive Unity TypeTree values and runtime managed-reference type resolution.
- Nine requested UI MonoBehaviour bundles were decoded object-by-object with exact payload consumption.
- Real Texture2D, Sprite, Font, AudioClip, Mesh, Shader and TextAsset samples are decoded; external resource ranges/FSB5 signature are verified.
- Reports: `out/ui_layouts_architecture.json`, `out/asset_types_decoded_samples.json`, `out/strict_decode_coverage.json`, `out/REPORT.md`.
- Selftest: `py -V:3.12 -B scripts/t18_verify.py --selftest` (RC=0).
- The game installation directory remained read-only.
