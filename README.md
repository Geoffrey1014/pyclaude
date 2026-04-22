# Claude Code Python 重写项目

> **学习性质的项目**：把 Anthropic 官方的 Claude Code（TypeScript + Ink，
> 约 1884 文件）按核心架构用 Python 重写一遍，同时扩展为可接任意 LLM 后端
> 的多模型 agent harness。
>
> 状态：Phase 1（基础 REPL + 多 LLM Provider 抽象）已完成。

## 这是什么

一个从零构建的 **agent harness**，目标对标 Claude Code：

- 交互式 REPL，流式输出，Ctrl+C 可中断
- 支持 **Claude**（Anthropic SDK）+ **OpenAI 兼容**的全部主流厂商
  （DeepSeek / Qwen / Moonshot / Kimi / GLM / Yi / Ollama / OpenAI）
- 工具调用（Phase 2 中）：Bash / Read / Edit / Write / Glob / Grep
- 权限系统、CLAUDE.md 上下文、斜杠命令、成本追踪

技术栈：Python 3.11+ asyncio / pydantic v2 / click / prompt_toolkit / rich。

## 目录结构

```
claude_code/
├── README.md                              ← 本文件
├── LICENSE                                ← MIT
├── MVP_Plan.md                            ← 当前权威实施计划
│
├── pyclaude/                              ← 实际代码
│   ├── README.md
│   ├── pyproject.toml
│   ├── src/pyclaude/                      ← 源码
│   ├── tests/                             ← 测试（45 tests，覆盖率 70%）
│   └── docs/
│       ├── decisions/                     ← 架构决策记录（ADR）
│       │   ├── README.md
│       │   ├── 0001-0004-*.md             ← 战略层
│       │   └── 0005-0007-*.md             ← 实现层
│       ├── lessons.md                     ← 踩坑日志
│       └── knowledge-workflow.md          ← 知识沉淀工作流
│
├── Claude_Code_Python_Rewrite_Plan.md     ← v1 设计草案（历史档案）
├── Multi_LLM_Architecture.md              ← v1 多 LLM 架构（历史档案）
└── Claude_Code_Architecture_Guide.html    ← 参考资料
```

**注意**：原版 Claude Code 的 TypeScript 源码在开发时放在 `src/` 下作为
参考，但已在 `.gitignore` 中排除，不随本仓库发布。

## 快速开始

```bash
cd pyclaude
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Claude（需要 API key）
export ANTHROPIC_API_KEY=sk-ant-...
pyclaude --model claude-sonnet-4-6

# DeepSeek（推荐日常开发，便宜 10-20 倍）
export DEEPSEEK_API_KEY=sk-...
pyclaude --model deepseek-chat

# 本地 Ollama（无需 key）
pyclaude --model ollama:llama3.1

# 测试
pytest -m "not e2e"
ruff check
mypy src/
```

更多支持的模型见 [`pyclaude/README.md`](pyclaude/README.md)。

## 设计哲学

**Harness 质量 > Prompt 工程**。让 LLM 真的能干活，80% 的功夫不在 prompt，
而在围绕 LLM 的工具、反馈、权限、eval 等基础设施。关键设计决策：

- [ADR 0001](pyclaude/docs/decisions/0001-harness-two-layer-quality.md) —
  双层质量模型（代码质量 + Agent 视角）
- [ADR 0002](pyclaude/docs/decisions/0002-tool-errors-as-teaching.md) —
  工具错误信息作为教学材料
- [ADR 0003](pyclaude/docs/decisions/0003-eval-suite-design.md) —
  Eval 套件设计（8 维度 × 3 难度 × 6 judge）
- [ADR 0004](pyclaude/docs/decisions/0004-model-strategy.md) —
  模型策略：DeepSeek 主力 + Claude 校准

## 路线图

见 [`MVP_Plan.md`](MVP_Plan.md)。当前进度：

- [x] Phase 0：项目骨架 + Provider 抽象
- [x] Phase 1：两个 Provider 实现 + 无工具 REPL
- [ ] Phase 2：6 个核心工具 + 权限
- [ ] Phase 2.5：Harness 质量基线（eval + 日志 + 工具设计规范）
- [ ] Phase 3：上下文（CLAUDE.md / git）+ 命令 + 成本
- [ ] v2 扩展：会话持久化、自动压缩、AgentTool、MCP、Hook、Skill

## 许可

MIT License，见 [LICENSE](LICENSE)。

本项目受 Anthropic 的 [Claude Code](https://www.anthropic.com/claude-code) 启发；
并非其 fork，也与 Anthropic 无官方关联。
