# 0006 — REPL 用 `prompt_toolkit` 而非 `input()`

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

REPL 需要**同时**支持：

1. **流式输出** —— token 异步到达，实时渲染
2. **Ctrl+C 中断生成**，但**不退出 REPL**
3. **Ctrl+D 退出**
4. **（未来）流式过程中弹权限询问** —— Phase 2 引入
   `Allow Bash? [y/n/always]` 可能在流式输出的中途出现
5. **行编辑 + 历史**（方向键、Home/End）

Python 内建的 `input()` 是**阻塞的同步调用**。和 asyncio 流式混用时，
它俩会抢 stdin/stdout：prompt 可能吞掉或涂抹流式输出，而打断生成又
需要额外的 plumbing。

## 决策

使用 **`prompt_toolkit.PromptSession.prompt_async()`** 接收用户输入，
配合 `patch_stdout()`，让并发的 `rich.Console` 输出不会破坏 prompt 这一行。

## 后果

### 正面
- 输入和流式输出**完全解耦**——各自在自己的 asyncio task 里运行
- Ctrl+C 通过 `asyncio.CancelledError` 自然打断流式任务，REPL 本身不受影响
- 免费获得行编辑、历史、completion hook
- Phase 2 的权限询问直接复用同一个 `PromptSession`——可以在流式过程中
  弹出 `[y/n/always]` 询问，无需额外基础设施

### 负面
- 多一个依赖（但 `prompt_toolkit` 是非常成熟的库，风险低）
- 学习成本略高于 `input()`

## 已拒绝的替代方案

### A. 裸 `input()` + 后台线程
线程 + asyncio 混合会让错误处理变得复杂；Ctrl+C 行为在不同平台不一致；
流式中弹询问没有干净的路径。

### B. `aioconsole.ainput()`
更轻量，但：
- 没有行编辑、历史
- 没有 `patch_stdout` 这样的 hack 解决输出/输入冲突
- 权限询问还是得自己造轮子

### C. `Textual`（`rich` 团队出的完整 TUI 框架）
整屏接管，把 pyclaude 从 CLI 变成 TUI 应用。超出 MVP 范围。
以后如果需要多窗格 UI，值得回来重新评估。

## 关键代码模式

```python
from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout

session = PromptSession()
while True:
    with patch_stdout():
        user_input = await session.prompt_async("> ")
    # 流式过程中，其他 stdout 写入（print/rich）不会破坏 prompt 行
    async for chunk in engine.submit(user_input):
        ...
```

## 重新评估的触发条件

- Phase 4+ 引入多窗格 UI、进度条或实时状态栏 → 考虑迁到 `Textual`

## 相关

- [`src/pyclaude/cli/repl.py`](../../src/pyclaude/cli/repl.py)
