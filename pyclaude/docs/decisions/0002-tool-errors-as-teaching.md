# 0002 — 工具错误信息作为教学材料

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

Agent harness 里的工具错误信息是**给 LLM 看的**，不是给人类开发者看的。
这些错误信息会进入下一轮对话的上下文，直接影响模型下一步的决策。

这和传统的错误信息（写 stderr、给工程师看）有**本质区别**。从工具的
角度看是"错误"，从 agent 的角度看是"输入"——它在告诉模型出了什么问题、
下一步该怎么做。

一条糟糕的错误信息会导致模型困惑地反复重试，浪费好几个 turn。一条好的
错误信息能让模型一次就 recover。

## 决策

所有工具的错误信息都必须遵循**三原则**：

1. **说明失败了什么** —— 不是"error"、"invalid input"这种空话
2. **说明为什么可能失败** —— 以假设的形式列出常见原因
3. **建议下一步做什么** —— 给出具体的工具动作，不是"再试试别的"

## 示例

### ❌ 错误示范

```python
raise ValueError("old_string not found")
```

### ✅ 正确示范

```python
return ToolError(
    f"Edit failed: old_string not found in {path}.\n"
    f"Likely causes:\n"
    f"1. The file was modified since you last Read it\n"
    f"2. Whitespace or indentation in old_string doesn't match exactly\n"
    f"3. You're editing the wrong file\n"
    f"Suggested next step: Read {path} again to get current content, "
    f"then retry Edit with the exact string."
)
```

### ❌ 错误示范

```python
return "Bash exited with code 1"
```

### ✅ 正确示范

```python
return ToolError(
    f"Command failed with exit code 1.\n"
    f"stdout: {stdout[:500]}\n"
    f"stderr: {stderr[:500]}\n"
    f"If the command is idempotent, you can retry. Otherwise, inspect the "
    f"error message above for the specific cause."
)
```

## 后果

- 工具错误字符串在代码 review 时**像 prompt 一样被审查**，而不是像日志消息
- 每个工具都要在 `docs/tool_design.md` 里记录自己的 failure mode
- 改错误信息是**语义层面的破坏性变更**——必须重新跑 eval 套件
- `ToolError` 是一个独立的返回类型（不是抛出的异常），让引擎能统一地把它
  格式化成 `tool_result` 消息

## 如何验证

Eval 任务 `T4_edit_ambiguous_string`（见 [0003](0003-eval-suite-design.md)）
专门测试模型在 `Edit` 遇到歧义匹配失败后能不能正确 recover。如果失败后
模型直接用 Write 覆盖整个文件，就说明错误信息没把它引导好 → 改错误信息。

## 相关

- [0001](0001-harness-two-layer-quality.md) — 这件事为什么重要
- [0003](0003-eval-suite-design.md) — 怎么测试这件事
- `docs/tool_design.md` — 各工具的 failure mode 目录
