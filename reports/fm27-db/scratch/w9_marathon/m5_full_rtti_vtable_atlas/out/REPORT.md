# FM27 game_plugin.dll RTTI/vftable atlas

Static read-only analysis.

- **binary:** `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
- **sha256:** `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- **size_bytes:** `398661632`
- **image_base:** `0x180000000`
- **size_of_image:** `0x17cb9000`
- **type_descriptors:** `6411`
- **raw_exception_entries:** `144550`
- **valid_exception_function_starts:** `144550`
- **valid_cols:** `5987`
- **hierarchy_rows:** `5987`
- **vftables:** `4138`
- **slot_count:** `7432`
- **slot_validation:** `Each recorded slot target equals an exact BeginAddress in parsed IMAGE_DIRECTORY_ENTRY_EXCEPTION (RUNTIME_FUNCTION).`

COL recognition requires signature=1, pSelf==COL RVA, and pTypeDescriptor matching a decorated RTTI TypeDescriptor. Hierarchy rows follow CHD base-array order. Vftable slots are recorded only while targets exactly match exception-directory function starts; trailing nulls, thunks without RUNTIME_FUNCTION starts, and unrecognized/non-function entries terminate a table. This is a conservative exact-slot atlas, not proof that every possible ABI table shape was found.

## O4 cross-atlas joins

- **o4_database:** `<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`
- **rtti_database:** `<fm27-db>\scratch\w9_marathon\m5_full_rtti_vtable_atlas\out\v2701_rtti_vtables.sqlite`
- **o4_functions:** `144550`
- **o4_rip_refs:** `907362`
- **o4_calls:** `1032759`
- **string_reference_rows:** `78440`
- **external_call_rows:** `218679`
- **constructor_vftable_lea_sites:** `13596`
- **constructor_class_links:** `13596`
- **size_candidates:** `42`
- **size_inference_note:** `Only low-confidence immediate-to-RCX/ECX near a direct out-of-function call is stored as allocation-size candidate. The O4 call table lacks indirect call resolution; size is not asserted as class size without argument/dataflow proof.`

## 第4轮：CLI 查询与最终校验

查询工具：`query_rtti.py`（位于本目录）。用法示例：

```text
py -V:3.12 -B query_rtti.py --class TRANSFER_MANAGER
py -V:3.12 -B query_rtti.py --class REGEN --limit 30 --json
py -V:3.12 -B query_rtti.py --selftest
```

模糊查询结果包含继承树、COL/vftable、槽位函数 RVA、函数引用的字符串、外部直接调用记录、O4 中调用该虚函数的函数/callsite，以及安装 vftable 的构造函数候选。调用者列表最多显示 100 条/槽位；`--json` 输出结构化结果。SQLite 使用类型名、虚函数 RVA 和 target function 等索引完成关联查询。

全套 `--selftest`：**11/11 通过**，包括表/索引存在性、所有已记录虚表槽命中 Exception Directory、vftable→COL 参照完整、虚函数槽与联表记录数量一致、O4 函数/引用/调用总数与基线一致，以及架构 JSON/Markdown 存在性。
