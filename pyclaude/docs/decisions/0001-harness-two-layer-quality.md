# 0001 — Harness 双层质量模型

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

pyclaude 是一个 **agent harness**，不是聊天 UI。它的任务是通过提供工具、
上下文和 guardrails，让 LLM（Claude、DeepSeek 等）有能力完成真实的软件
工程任务。

Python 标准的代码质量指标（`pytest` 通过、`mypy` 全绿、覆盖率 70%）衡量
的是**代码**能不能跑，而**不**衡量 **harness** 对 agent 来说好不好用。

一个 100% 测试覆盖、零 `mypy` 错误的 harness，如果 LLM 用起来没法稳定
完成任务，它仍然是个糟糕的 harness。这不是假设：Claude Code（优秀的
harness）和"裸调 API 循环"这种朴素实现之间的差距，99% 来自 harness 质量，
1% 来自 prompt。

## 决策

质量在**两个层面**衡量，两层都绿才算改动完成：

### Layer 1 — 代码质量（工程师视角）

- `pytest` 通过
- `ruff check` 无错
- `mypy` 无错
- 覆盖率 ≥ 70%，其中 `engine/` / `providers/` / `tools/` ≥ 85%
- 便宜：每次 commit 都能在 CI 跑

### Layer 2 — Harness 质量（Agent 视角）

- 每个模型的 eval 套件通过率（见 [0003](0003-eval-suite-design.md)）
- 每任务成本（效率信号）
- 工具调用次数分布（越少说明工具设计越好）
- 贵：烧真钱的 API 调用，工具改动时才跑

## 后果

- `MVP_Plan.md` 里的 Phase 2.5 就是为 Layer 2 基础设施而存在的
- 任何工具相关的代码改动都要跑两层才算合并
- 工具**描述**的改动也要跑 Layer 2，即使代码没变——
  因为描述也是模型看到的 prompt 的一部分
- Layer 2 的额外时间和金钱成本是我们接受的代价，换取的是"确认 harness
  真的好用"这件事

## 为什么只有 Layer 1 不够（示例）

假设 `Edit` 工具的错误信息是这样写的：
```python
raise ValueError("old_string not found")
```

这在 Layer 1 下轻松通过（可以单元测试）。但实际上 LLM 看到这条消息时
完全不知道下一步该怎么办——它可能用同样的字符串重试、瞎猜变体、或者
直接放弃。

换成：
```
Edit failed: old_string not found in {path}.
Likely causes: file changed since Read, or whitespace mismatch.
Suggested: Read the file again, then retry with exact current content.
```

**同样一组 Layer 1 测试都通过**，但任务完成率能提升 20-40%。
这类问题只有 Layer 2 才能发现。

## 相关

- [0002](0002-tool-errors-as-teaching.md) — Layer 2 的具体实践
- [0003](0003-eval-suite-design.md) — Layer 2 怎么量化
- `MVP_Plan.md` Phase 2.5
