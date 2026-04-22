# 架构决策记录（ADR）

本目录记录 pyclaude 开发过程中**为什么**做出特定架构选择。它与 `MVP_Plan.md`
（描述**我们在做什么**）互为补充——ADR 描述的是**背后的推理**。

## 格式

我们采用轻量级 ADR（Architecture Decision Record）格式。每个文件：

- 命名为 `NNNN-kebab-case-title.md`（4 位数字顺序编号）
- 包含：**状态 / 日期 / 上下文 / 决策 / 后果 / 相关** 六节
- 保持精简（目标 < 200 行）
- 一旦"已采纳"就不可变——变更需要新 ADR 来取代旧的

## 当前 ADR 列表

### 战略层 / 方法论（优先阅读）

| 编号 | 标题 | 一句话 |
|---|---|---|
| [0001](0001-harness-two-layer-quality.md) | Harness 双层质量模型 | 代码测试 ≠ Harness 质量，两层都要测 |
| [0002](0002-tool-errors-as-teaching.md) | 工具错误信息作为教学材料 | 每条错误信息遵循三原则 |
| [0003](0003-eval-suite-design.md) | Eval 套件设计 | 8 维度 × 3 难度 × 6 种 Judge |
| [0004](0004-model-strategy.md) | 模型策略：DeepSeek 主力 + Claude 校准 | 成本友好的开发与测试 |

### 实现层（改相关代码时才需要读）

| 编号 | 标题 | 一句话 |
|---|---|---|
| [0005](0005-provider-abstraction.md) | Provider 抽象只做两个实现 | `AnthropicProvider` + `OpenAICompatProvider` 覆盖全部 |
| [0006](0006-prompt-toolkit-over-input.md) | REPL 用 `prompt_toolkit` 而非 `input()` | 流式输出与中断必须共存 |
| [0007](0007-openai-sdk-type-cast.md) | 绕过 OpenAI SDK 的严格类型 | 仅在 SDK 调用点一处 `cast(Any, model)` |

## 何时该写新 ADR

需要写的时候：
- 正在做一个非显而易见的架构选择
- 对一个"看起来显然"的选项说 *不*（记录**为什么**不要）
- 六个月后的自己会问"为什么这么做？"

不需要写的时候：
- 已经在 `MVP_Plan.md` 里说明的选择
- 纯粹的实现细节（应该放在代码注释里）
- 没有真正权衡的个人偏好

## 新人阅读顺序建议

1. `MVP_Plan.md`（我们在建什么、为什么建）
2. ADR 0001–0004（设计哲学）
3. ADR 0005–0007（需要动相关代码时再读）
4. 代码本身
