# 本轮共享依赖与路径（协调者实测）

2026-11-17 13:50 +08:00。

- Python：`py -V:3.12 -I`，解释器 `<home>\AppData\Local\Programs\Python\Python312\python.exe`。
- `frida` / `pefile` / `capstone`：隔离模式可直接 import，安装于上述 Python 的系统 site-packages。
- `zstandard`：不在全局。已安装可信本地包 `<work-root>\tools\python\zstandard`，0.25.0，cp312；隔离模式下显式加入这个工具路径即可，不需联网安装，不需全盘搜索。

```python
# For scripts that explicitly accept this trusted local tools path.
import sys
sys.path.insert(0, r"<work-root>\tools\python")
import zstandard
```

新 worktree 不复制主树 junction，因此旧脚本硬编码 `ROOT/tools/python` 可能找不到。为本任务脚本加显式 `--tools-python` 或可信source路径，不创建junction，不写主树，不去掉隔离模式来碰运气。

- Editor现存进程：PID7652（仍须操作时核对），`<steam-lib>\steamapps\common\Football Manager 2024 Editor\editor.exe`，版本24.4.1+2064704。
- 本轮Terra核对该Editor SHA256：`b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`；静态 input/editor.exe 与目标是否一致由hook各自guard，不盲用地址。
- 共享 `ida/editor.i64` 已坏；`ida/editor_merge_v2.i64` 只读。新任务优先PE/已有导出，不写共享IDB。
- GPT Terra扩展：`Z:\aiproject\pi-extend\extensions\codex-windows-cua\index.ts` 显式加载；旧 `Z:\aiproject\cua\mytask\pi-cua` 已不存在。
- 截图以原生image记录在 b56/logs/round_*.jsonl，协调者可离线提取；已提取一批至 cua_evidence_1349/index.json。没有直接截图保存工具不是CUA阻塞。
