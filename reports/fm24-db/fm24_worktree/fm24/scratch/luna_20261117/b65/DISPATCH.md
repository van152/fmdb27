# b65 派发记录：静态定位 DAT 行序列化器

2026-11-17 20:57 用户授权：派 1 路做静态逆向找 row serializer，模型 `logfare/deepseek-v4.1-flash-1017`。

## 启动

| 项 | 值 |
|---|---|
| 通道 | b65 |
| 模型 | `logfare/deepseek-v4.1-flash-1017` |
| PID | 25204 |
| 工作树 | `<work-root>\fm24_worktree\b65`（分支 `work/b65-row-serializer`，基线 `bca88d3`） |
| 日志 | `<work-root>\fm24\scratch\luna_20261117\b65\logs\run_01.log` |
| 任务书 | `<work-root>\fm24\scratch\luna_20261117\b65\prompt.md` |

## 为什么选这条路

字段级布局是当前最大瓶颈（2144 字段约 5% 有偏移）。间接推断已到边际：
b63 一轮 12 张表只定 69 个偏移。

序列化函数里的 `mov [reg+N]` 天然等于字段偏移，找到它就等于拿到权威布局。

## 交给它的关键前提（避免重复劳动）

- exe 里**没有**表名字符串（已实测，`table_3`/`client_db` 均 -1）
- 有 `CreateFileW`/`WriteFile`/`MoveFileExW`，有 `create database`/`save database` 字符串
- 行模板已解：`rdui@stride-13`，业务区 = stride-13
- 已知 stride：t21 server 181 / client 38、t2 43、t25 127、t56 13
- b38 已有 17 子系统、2,935 RTTI、50,141 unwind 函数

## 交叉验证要求

找到候选后，必须能推出 t21 stadium 的已知偏移才能算强证据：
`Scti@3`、`Slat@17`(float32)、`Slon@21`(float32)、`rdui@25`、`duni@29`。

## 边界

- 只做静态。不启动 Editor/游戏、不 attach、不 Frida。
- 共享 IDB `ida\editor_merge_v2.i64` 只读，要改注释必须复制到自己 scratch。
- 允许只交"已排除路径 + 下一步入口"，但负结果必须可复现。
