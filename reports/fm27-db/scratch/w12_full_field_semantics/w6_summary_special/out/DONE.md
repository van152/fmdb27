# W6 状态：差值已闭合，语义部分 held

- **30,598 B 已精确调和**：32/32 body 在 W2/O2 中 offset、length、typed、opaque 均相同；O2 为 body-only，W2 whole-file 多计 header 36 B、32×5 B delimiters、tail 32,765 B。opaque 差额 = tail opaque 30,386 + tail 未分类前缀 16 + header 36 + delimiters 160；typed 差额 = tail typed 2,363。
- **RTTI/调用链**：atlas 匹配 26 个 RTTI、29 个 vftables；`DATABASE_SUMMARY` vtable `0x141D25918` 只有一个析构槽 `0x140C86880`。真实静态 reader `0x140C82870` 由 `0x140711870` 调用。`SIMPLE_VARS` RTTI 匹配为 0。
- **Hex-Rays**：任务私有 IDB 上完成 27 个目标函数反编译。
- **L4**：独立 Frida hooks-ready，但最终目标 ReadFile 栈 0。PID 27880 不存在；另见 PID 33188 未 attach/干预。未绕过 mutex/ExitProcess。
- server `simple_vars`、`table_extra_3`、`table_extra_9` 以及部分 summary 字段业务语义仍 held，未声称全字段闭合。
- 详细比较与证据：`REPORT.md`、`summary_body_accounting_reconciliation.json`、`atlas_summary_audit.json`。
