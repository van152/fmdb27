# DONE — 部分交付

IDA/Hex-Rays 164 函数伪 C 已通过 `scripts/w12_analyze_decompiled.py` 建立索引并复核；STADIUM 精确属性/member 映射见报告及 JSON。只读 attach PID 27880 得 976 个 CLUB vtable 候选（ordinal 0–100431），正常 detach，未 kill；无法扩大内存读取，故没有 held 字段的动态值验证。原生 spawn 子进程约 0.25 秒退出，无 reader hit，已清理。仍部分交付：CLUB/STADIUM held 为 91/9/7/3；table_extra_3 缺逐字段业务语义、偏移与双语名称闭合。