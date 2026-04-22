# 0004 — 模型策略：DeepSeek 主力，Claude 校准

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

开发与测试的模型选择受几个约束影响：

- Claude Pro/Max 订阅的额度**不能**折抵 API 消费。
  API 调用在 `console.anthropic.com` 是**独立**的计费项。
- Claude Sonnet/Opus 的 API 贵（$3/$15 per 1M tokens 输入/输出）。
  每次改动都跑 eval 会烧光预算。
- pyclaude 本身就要支持多 LLM——那不如直接用便宜的选项做日常工作
- 需要一个**可持续**的策略，不需要每月 $500 的开发预算

## 决策

采用**三档模型策略**：

### 主力开发 & 测试模型：**DeepSeek V3**（`deepseek-chat`）

- **成本**：约 $0.14/$0.28 per 1M tokens 输入/输出（比 Claude Sonnet 便宜 10–20 倍）
- **能力**：tool use 够用，长上下文处理合理
- **用于**：日常开发测试、大部分 eval 运行、smoke test
- **预算**：约 $50 的 DeepSeek 额度够 1–2 个月活跃开发

### 校准模型：**Claude Sonnet 4.x**（`claude-sonnet-4-6`)

- **成本**：$3/$15 per 1M tokens
- **能力**：顶级参考质量
- **用于**：eval 基线、验证"这是模型问题还是 harness 问题？"、
  困难的 frontier 任务
- **频率**：每周全量跑一次；重大 harness 改动后跑一次

### 对抗 / 弱模型压测：**Qwen Plus** 或 **GLM-4 Air**

- **成本**：$0.07–$0.08 per 1M tokens（最便宜）
- **能力**：刻意受限——糟糕的工具设计它就会挂
- **用于**：工具人体工学压测（T4 这一类任务）
- **原因**：如果一个工具在弱模型上能用，那在强模型上肯定能用。
  **信号在下限处更强**。

## 明确拒绝的方案

### 单独的 `BaiduProvider`、`ZhipuProvider` 等

所有主要的国产 LLM 厂商都提供 OpenAI 兼容 API。一个
`OpenAICompatProvider` 通过不同的 `base_url` 设置就覆盖了 DeepSeek、
Qwen/DashScope、Moonshot/Kimi、智谱/GLM、零一/Yi、本地 Ollama。
原计划里的每厂商独立 Provider 是不必要的重复。

### Bedrock / Vertex / Azure Foundry

`anthropic` Python SDK 通过 `AsyncAnthropicBedrock`、`AsyncAnthropicVertex`
这些类就支持。真有需求时再加。现在就做属于 scope creep，不建。

### OpenAI GPT-* 作为主力开发模型

价格和 Claude 差不多。省不了多少，不值得。

## 后果

- 工具设计以**"DeepSeek 能通过"**为基线，不是"Claude 能通过"。
  这是刻意的——Claude 会包容糟糕的工具设计，DeepSeek 会暴露它。
  **为更弱的模型优化，会提升所有模型下的 harness 质量**。
- Eval 报告**总是包含至少两个模型**（DeepSeek + Claude）。
  单模型数字没有行动价值。
- 模型路由（见 [`providers/registry.py`](../../src/pyclaude/providers/registry.py)）
  让切换完全透明——引擎不知道自己在和哪个模型说话。
- 月度成本估算（活跃开发期）：DeepSeek $20–40、Claude $5–15、
  Qwen/GLM $1–5。总计远低于 $100/月。

## 相关

- [0003](0003-eval-suite-design.md) — 跨模型对比是 eval 设计的一部分
- [0005](0005-provider-abstraction.md) — 为什么单个 OpenAI 兼容 provider 能覆盖所有厂商
- `MVP_Plan.md` — Provider 小节
- `src/pyclaude/providers/registry.py` — 模型名 → provider 路由
- `src/pyclaude/providers/openai_compat.py` — 覆盖所有非 Anthropic 厂商
