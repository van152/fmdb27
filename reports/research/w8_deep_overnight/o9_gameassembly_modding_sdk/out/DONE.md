# O9 更新验收

- [x] `o9_modding.py --help`。
- [x] `o9_modding.py --help` / `--selftest`：token checks、LTC byte-exact roundtrip、indexed Zstd、合成 FMF member patch/repack/readback、未改 member 帧逐字节不变。
- [x] `o9_skin_static.py --help` / `--selftest`：配置导入与 Capstone x64 decoder smoke test。
- [x] 用 `afe_codec.py` + `ltc_codec.py` 对实际只读 FM27 `languages.fmf` 执行端到端一条词条差分改写；26成员中25个未改压缩帧 byte-exact；目标 LTC 明文回读一致。输出仅 `out/test/languages_o9_probe.fmf`。
- [x] 通过 `usym_parser.py`、`il2cpp_v39.py` 与 Capstone 生成 `skin_static_disasm.json`，覆盖相关类型、函数指令、USYM nearest call labels和 direct callsite；确认 TryParse → `UnityEngine.JsonUtility.FromJson`。
- [x] `FM27_MODDING_SPEC.md` 与 `REPORT.md` 已根据本次 v27.0.1 hashes 更新，并清楚区分已证事实、推断和仍未知项。
- [x] 保留 `minimal_skin/` 模板样例。

**仍 held**：skin绝对根目录上游值、全部动态/虚调用者、目录/同名优先级、serializer完整属性策略、reload具体用户触发源、UXML skin sheet支持、L4加载、通用Unity资源/Addressables替换。未启动游戏、未写游戏源。
