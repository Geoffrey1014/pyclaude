# 0005 — Provider 抽象只做两个实现

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

pyclaude 需要支持多个 LLM：Claude、DeepSeek、Qwen、Moonshot/Kimi、
GLM、Yi、OpenAI GPT、本地 Ollama。原始的多 LLM 架构文档计划为每家
厂商做一个独立的 Provider 类（`AnthropicProvider`、`OpenAIProvider`、
`BaiduProvider`、`ZhipuProvider` 等）。

实际情况是：**除 Anthropic 之外**所有主流厂商——包括每一家国产 LLM
服务——都提供 **OpenAI Chat Completions API** 兼容端点。差异仅在
`base_url` 和 auth header 名字，协议形状完全一致。

## 决策

**只做两个** Provider 实现：

1. **`AnthropicProvider`** —— 用官方 `anthropic` SDK
2. **`OpenAICompatProvider`** —— 用官方 `openai` SDK，通过改变 `base_url`
   连接任何兼容端点

一个 `vendor` 字符串（如 `"deepseek"`、`"qwen"`、`"ollama"`）选择 base URL
预设和 env var 名字。**不为每家厂商做代码分叉**。

详见 [`providers/registry.py`](../../src/pyclaude/providers/registry.py)
的模型名 → provider 路由逻辑。

## 后果

### 正面
- **新增一家厂商只需一行代码**（在 `OPENAI_COMPAT_PRESETS` 加 URL + env key）
- **只维护两套 SDK mock**，不是八套
- **符合行业现实**：阿里、字节、月之暗面、智谱、零一、DeepSeek 都有
  OpenAI 兼容端点
- 上层代码（引擎、REPL、工具）完全不知道下面是哪家——它们只看到一个
  `LLMProvider`

### 负面
- 通过 OpenAI 兼容层**无法使用厂商独有能力**：
  - Anthropic 的 prompt caching、extended thinking（所以保留在 `AnthropicProvider`）
  - Gemini 的长上下文 + native tool use（目前暂不支持）
- 如果某家厂商停止提供 OpenAI 兼容，需要临时加一个 bespoke provider

## 已拒绝的替代方案

### A. 每家一个 Provider
过度设计。在 OpenAI 兼容层下，厂商间的 API 行为差异可忽略；建八个类
就是维护负担。

### B. 一个统一的 Provider（把 Anthropic 也收进来）
Anthropic 的 content block、tool use 形态、`thinking` block、cache control
设计和 OpenAI 差距太大，硬塞在一起要么抽象泄漏、要么放弃有用的功能。
**保留 `AnthropicProvider` 独立**，是"抽象的大小"刚好合适的选择。

## 重新评估的触发条件

- 某家我们想支持的厂商不再提供 OpenAI 兼容
- 某家厂商独有的能力（例如跨厂商的 structured output 规范）价值大到
  值得做专属 provider
- 在 OpenAI 兼容层下出现明显的厂商 quirk（例如 Qwen 的 tool call 形态
  悄悄偏离标准）强迫我们做 per-vendor 处理

## 相关

- [0004](0004-model-strategy.md) — 我们实际用哪些模型
- [`src/pyclaude/providers/base.py`](../../src/pyclaude/providers/base.py)
- [`src/pyclaude/providers/anthropic_provider.py`](../../src/pyclaude/providers/anthropic_provider.py)
- [`src/pyclaude/providers/openai_compat.py`](../../src/pyclaude/providers/openai_compat.py)
- [`src/pyclaude/providers/registry.py`](../../src/pyclaude/providers/registry.py)
