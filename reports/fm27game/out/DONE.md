# T35-06 交付状态

**已生成**：
- `out/reimpl_aob_relocator.py`
- `out/engine_logic_catalog.json`（142 函数签名；136 当前 build 唯一，6 歧义；5 全局数据指纹）
- `out/engine_logic_callgraph.json`（局部证据图，完整性明确标记 false）
- `out/REPORT.md`
- `out/verify_aob_relocator.py`
- `out/verify_result.json`

`python out/verify_aob_relocator.py` 的 5 项离线/结构检查通过，`all_pass=true`。这不是 100% 特征命中声明：实际全量自扫描 141/147 条精确核对通过，其余 6 条函数签名重复。验证摘要中 `native_exact_1_to_1=false`。本轮未获得跨版本样本，也未执行 PID 29412 地址回归。

**未达到原任务覆盖目标**：当前目录仅覆盖 T35 证据可映射的目标；没有证明覆盖 T25–T34 全部 80+ 核心入口、50+ 全局单例/活跃池，也未形成完整每日 Tick 跨子系统调用图。`REPORT.md` 记录了原因和后续所需证据；未伪造完整度、精确命中率或实机校验结果。

AOB 扫描采用 mmap/find 锚点定位再局部掩码检查；已满足算法形态要求，但没有建立跨机器 `<5s` 性能基准，故不宣称该时限已实测达标。
