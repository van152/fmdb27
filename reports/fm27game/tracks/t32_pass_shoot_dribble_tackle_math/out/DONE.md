# T32-02 第一阶段交付摘要

路径：`tracks/t32_pass_shoot_dribble_tackle_math/out/`

交付：`REPORT.md`、`me_core_duels_formulas.json`、`verify_me_core_duels_live.py`、`verify_result.json`、`reimpl_me_duels_engine.py`。

只读实机/签名/对象链路与重实现自检：**7/7 PASS**。5,000 个输入仅为确定性软件自检，非原生输出回测。可复现实现仅覆盖 RVA `0x1B6691–0x1B66BE` 已证实的 packed-f32 二维距离累计算术块；它不是五类对抗的完整 1:1 模拟器。

五类对抗概率与球路公式尚未闭合，详见 `REPORT.md` / JSON 的 `unresolved` 标记。此限制不可由验证检查的 PASS 代替。
