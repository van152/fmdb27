# T10 DONE

- UnityFS v8 blocks/header/directory + raw LZ4/LZ4HC parser and writer implemented in `lib/unityfs_codec.py`.
- Unity SerializedFile v22 header, TypeTree, ObjectInfo, ScriptTypes, Externals, ReferenceTypes and generic object tree decoding verified against local UI, texture and audio bundles.
- Repacked modified MonoBehaviour sample to `out/t10_repacked_style_probe.bundle`; round-trip CAB and object-level assertions pass.
- UI 背景 6 个 bundle：147 Texture2D、0 Sprite；AudioClip 205 个，音频资源区间全部验证通过。
- Run: `py -V:3.12 -B scripts/t10_verify.py --selftest` (RC=0).
- No install-directory writes; every generated artifact is inside this repository.
