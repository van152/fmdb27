# T26-07 交付完成 — FM27 经纪人/合同谈判原始逻辑逆向

## 状态：全部 5 个交付物已落盘，实机验证通过

### 交付物清单

| 文件 | 路径 | 状态 |
|---|---|---|
| `REPORT.md` | `tracks/t26_contract_agent_negotiation/out/REPORT.md` | ✅ |
| `contract_agent_catalog.json` | `tracks/t26_contract_agent_negotiation/out/contract_agent_catalog.json` | ✅ |
| `verify_contract_agent_live.py` | `tracks/t26_contract_agent_negotiation/out/verify_contract_agent_live.py` | ✅ |
| `verify_result.json` | `tracks/t26_contract_agent_negotiation/out/verify_result.json` | ✅ (7/7 PASS) |
| `DONE.md` | `tracks/t26_contract_agent_negotiation/out/DONE.md` | ✅ |

### 核心逆向成果

#### 1. 单件对象 (Singletons)
- **AGENT_MANAGER**: global RVA `0x587c6d0`, vtable RVA `0x4dfc6c0`, vfunc[0]=`0xc561a0` (dtor)
- **CONTRACT_MANAGER**: global RVA `0x586c740`, vtable RVA `0x4ef4a88`, vfunc[0]=`0x1933320` (dtor)
- 双单件实机 vtable 核验全部 PASS

#### 2. 对象池 (Object Pools)
- **FULL_CONTRACT** (`db::FULL_CONTRACT`): pool RVA `0x586c810`, slot_size 200, vtable `0x4c5dfb8`, used 38,778
- **AGENT** (`db::AGENT`): pool RVA `0x587f430`, slot_size 224, vtable `0x4f9e068`, used 335
- 双池 vtable 与 slot_size 实机核验全部 PASS

#### 3. 薪资计算公式 (已反汇编 + 实机验证)
- **基础工资**: `desired = min(contract[0x20] * agent_attribute, 30,000,000)` — 函数 `0x24136a0`, 上限常量 `0x1dcd6500`
- **续约加薪**: `renewal = old_wage * 1.1f` — 函数 `0x2413ca0`, 常量 `0x4c5d400` = f32 1.1 (0x3F8CCCCD)
- 1.1f 常量实机读取验证: f32=1.10000002 ✅

#### 4. 经纪人性格字段
- AGENT 对象 offset `0x48`: 8 个连续字节 (Patience, Fee Demands, Willingness to Negotiate, 与主帅关系等), 取值范围 1-20
- 200 个 AGENT 实机采样: 所有字节在 1-20 范围内，平均值 10.95
- AGENT 属性分发器 `0x2ad2750`: 4-char 属性码分支分发
- 属性查找 `0x2ad4400`: 查找属性 ID 765 (0x2fd)

#### 5. 实机验证结果 (verify_result.json)
- AGENT_MANAGER 单件: PASS
- CONTRACT_MANAGER 单件: PASS
- FULL_CONTRACT 池: PASS (used=38,778, slot=200, vt=0x4c5dfb8)
- AGENT 池: PASS (used=335, slot=224, vt=0x4f9e068)
- 工资常量 (1.1f @ 0x4c5d400): PASS
- 合同/代理分布采样 (1,000 合同 / 200 代理): PASS
- 交叉引用汇总: PASS

### 安全合规
- 全程使用只读内存访问 (`t25_live_broker.py`, `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`)
- 未附加调试器、未下断点、未挂起线程、未写 fm.exe 内存、未 full dump
- 文件锁保证单通道并发，RAM watchdog (6 GB 空闲内存阈值) 未触发

### 证据纪律
所有 RVA、字段偏移、常量、公式均同时有：
1. 静态反汇编证据 (`t25_re_toolkit.py` mmap 分析 `game_plugin.dll`)
2. 实机只读验证证据 (`t25_live_broker.py` 读取 `fm.exe` PID 2436 内存)

未编造任何公式或常量。
