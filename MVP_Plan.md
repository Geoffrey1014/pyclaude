# pyclaude MVP 重写计划

> 这是 `Claude_Code_Python_Rewrite_Plan.md` 和 `Multi_LLM_Architecture.md` 合并后的实战版。
> 核心变化：**砍到 MVP**、**Provider 抽象从 Phase 0 就做**、**每个 Phase 都带测试**。

---

## 设计原则

1. **MVP 优先**：先跑通"输入→API→工具→结果→继续"的闭环，再迭代高级功能。
2. **多 LLM 从一开始**：Provider 抽象作为底座，Anthropic + OpenAI 兼容两个实现就能覆盖所有主流模型。
3. **测试驱动**：每个 Phase 配套 pytest，MVP 完成时覆盖率 ≥ 70%。
4. **Harness 质量与代码质量并重**：pyclaude 本身就是一个 agent harness。除了单元测试（Layer 1），从 Phase 2 开始同步建 eval 套件 + 结构化日志（Layer 2），确保"Claude/DeepSeek 用这套工具能真的完成任务"。
5. **砍到骨头**：MCP、Skill、Plugin、Hook、Swarm、Worktree、Ink 风格 UI 全部放到 v2。

### 质量的两个层面

```
┌─────────────────────────────────────────┐
│ Layer 2: Harness quality（Agent 视角）  │  判断工具对模型是否友好
│  - Eval 任务通过率                      │  工具错误信息教模型自纠正
│  - 每任务平均工具调用数（越少越好）     │  会话转录可回放
│  - 跨模型对比分数                       │
├─────────────────────────────────────────┤
│ Layer 1: Code quality（工程师视角）     │  判断代码是否可维护
│  - pytest + ruff + mypy 全绿            │
│  - 覆盖率 ≥ 70%（核心模块 ≥ 85%）      │
└─────────────────────────────────────────┘
```

**Layer 1 100% 绿 ≠ harness 好用**。一个单元测试全绿但工具错误信息糟糕的 pyclaude，
Claude 用起来会不停瞎猜、DeepSeek 会直接卡死。Layer 2 是区分"能跑"和"好用"的分水岭。

## MVP 范围

**支持的模型**（通过配置切换）：
- Anthropic: Claude Sonnet/Opus/Haiku 4.x
- OpenAI 兼容：DeepSeek V3/R1、通义千问、Moonshot/Kimi、GLM、零一万物、本地 Ollama

**支持的能力**：
- 交互式 REPL，流式输出，Ctrl+C 可中断
- 6 个核心工具：Bash / Read / Edit / Write / Glob / Grep
- y/n/always 权限询问
- CLAUDE.md 级联加载 + git status 注入
- 斜杠命令：`/exit /clear /help /model /cost`
- Token 用量统计 + 成本估算

**MVP 不做**：MCP、Agent 子进程、Worktree、自动压缩、会话持久化、Skill/Plugin/Hook。

## 技术栈

| 层面 | 选型 | 理由 |
|---|---|---|
| Python | 3.11+ | 原生 asyncio TaskGroup、更好的类型推断 |
| LLM SDK | `anthropic` + `openai` | DeepSeek/通义/Moonshot/GLM/Kimi/Ollama 全兼容 OpenAI SDK |
| CLI | `click` | 成熟稳定 |
| REPL | `prompt_toolkit` | 流式同时可中断，比裸 `input()` 强 |
| 终端渲染 | `rich` | 彩色、Markdown、Panel |
| 数据模型 | `pydantic v2` | Tool 输入 Schema |
| HTTP | `httpx` | 以后扩展 WebFetch 用 |
| 测试 | `pytest` + `pytest-asyncio` + `respx` | respx mock httpx/SDK 底层 |
| Lint | `ruff` + `mypy` | 快 |

---

## 目录结构（MVP 版）

```
pyclaude/
├── pyproject.toml
├── README.md
├── src/pyclaude/
│   ├── __init__.py
│   ├── main.py                 # click 入口
│   ├── config.py               # 配置（API key、默认模型）
│   ├── types.py                # UnifiedMessage / ToolCall / StreamChunk
│   │
│   ├── providers/              # LLM 抽象层（Phase 0 开始就搭）
│   │   ├── base.py             # LLMProvider ABC
│   │   ├── anthropic_provider.py
│   │   ├── openai_compat.py    # 覆盖 OpenAI/DeepSeek/通义/...
│   │   └── registry.py         # 按模型名路由
│   │
│   ├── engine.py               # QueryEngine 对话主循环
│   │
│   ├── tools/
│   │   ├── base.py
│   │   ├── bash.py
│   │   ├── read.py
│   │   ├── edit.py
│   │   ├── write.py
│   │   ├── glob_tool.py
│   │   ├── grep_tool.py
│   │   └── registry.py
│   │
│   ├── permissions.py
│   ├── context.py              # CLAUDE.md + git status
│   ├── prompts/system.py       # 系统提示构建
│   ├── cost.py                 # 定价表 + 用量累加
│   │
│   ├── commands/
│   │   ├── base.py
│   │   ├── exit.py / clear.py / help.py / model.py / cost.py
│   │
│   └── cli/
│       ├── repl.py
│       └── display.py
│
└── tests/
    ├── conftest.py             # FakeProvider、tmp_path fixtures
    ├── test_types.py
    ├── test_providers/
    │   ├── test_anthropic.py   # respx mock
    │   ├── test_openai_compat.py
    │   └── test_registry.py
    ├── test_engine.py          # FakeProvider 测对话循环
    ├── test_tools/             # 每个工具一个文件
    ├── test_permissions.py
    ├── test_context.py
    ├── test_commands.py
    └── test_e2e.py             # 可选，调真 DeepSeek（便宜）
```

---

## Phase 0：项目骨架 + Provider 抽象（1 周）

**目标**：搭好工程环境，定义统一 LLM 接口，为后续所有 Phase 打地基。

### 任务

**0.1 `pyproject.toml`**
```toml
[project]
name = "pyclaude"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.40.0",
    "openai>=1.50.0",
    "click>=8.1",
    "prompt_toolkit>=3.0",
    "rich>=13.7",
    "pydantic>=2.7",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.23", "respx>=0.21", "ruff>=0.6", "mypy>=1.11"]

[project.scripts]
pyclaude = "pyclaude.main:cli"

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

**0.2 统一类型 `types.py`**
```python
from dataclasses import dataclass, field
from typing import Any, Literal

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]

@dataclass
class UnifiedMessage:
    role: Literal["user", "assistant", "system", "tool"]
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None  # role="tool" 时使用

@dataclass
class ToolSchema:
    name: str
    description: str
    json_schema: dict

@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0

    def __add__(self, other):
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_tokens + other.cache_read_tokens,
            self.cache_creation_tokens + other.cache_creation_tokens,
        )

@dataclass
class StreamChunk:
    type: Literal["text", "tool_call", "done", "error"]
    text: str | None = None
    tool_call: ToolCall | None = None
    usage: TokenUsage | None = None
    error: str | None = None
```

**0.3 Provider 抽象 `providers/base.py`**
```python
from abc import ABC, abstractmethod
from typing import AsyncIterator

class LLMProvider(ABC):
    name: str

    @abstractmethod
    async def stream(
        self,
        messages: list[UnifiedMessage],
        model: str,
        system: str | None = None,
        tools: list[ToolSchema] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> AsyncIterator[StreamChunk]: ...

    @abstractmethod
    def supports_tools(self, model: str) -> bool: ...
```

**0.4 Provider 注册表 `providers/registry.py`**

根据模型名前缀路由：
- `claude-*` → AnthropicProvider
- `gpt-*`、`deepseek-*`、`qwen-*`、`moonshot-*`、`glm-*`、`kimi-*`、`yi-*`、`ollama:*` → OpenAICompatProvider（带对应 base_url）

### 测试

- `test_types.py`：dataclass 序列化 / TokenUsage 加法
- `test_providers/test_base.py`：ABC 不能直接实例化
- `test_providers/test_registry.py`：模型名路由正确，未知模型报错

**验收**：`pytest` 全绿，`ruff check` 无错，`mypy src/` 无错。

---

## Phase 1：Provider 实现 + 最小对话 REPL（2 周）

**目标**：`pyclaude --model deepseek-chat` 和 `pyclaude --model claude-sonnet-4-6` 都能对话。**无工具**。

### 任务

**1.1 `providers/anthropic_provider.py`**

用 `anthropic.AsyncAnthropic().messages.stream()`，事件映射：
- `content_block_delta` 中的 text delta → `StreamChunk(type="text")`
- `message_delta` 的 `usage` → 累积到 final chunk
- `message_stop` → `StreamChunk(type="done")`
- 网络错误/限流 → 捕获后 yield `StreamChunk(type="error")`（不在 MVP 做重试，v2 再加）

**1.2 `providers/openai_compat.py`**

用 `openai.AsyncOpenAI(api_key=..., base_url=...)`：
- `chunk.choices[0].delta.content` → text
- `chunk.choices[0].delta.tool_calls` → tool_call（**注意：OpenAI 会把一次 tool_call 分片流式返回**，需要按 `index` 拼接 `name` 和 `arguments` JSON 字符串）
- 最后一块的 `usage` → TokenUsage

Base URL 预设：
```python
OPENAI_COMPAT_PRESETS = {
    "deepseek": "https://api.deepseek.com/v1",
    "qwen":     "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "moonshot": "https://api.moonshot.cn/v1",
    "kimi":     "https://api.moonshot.cn/v1",
    "glm":      "https://open.bigmodel.cn/api/paas/v4",
    "yi":       "https://api.lingyiwanwu.com/v1",
    "openai":   "https://api.openai.com/v1",
    "ollama":   "http://localhost:11434/v1",
}
```

**1.3 `engine.py`（最小版，无工具）**
```python
class QueryEngine:
    def __init__(self, provider, model, system):
        self.provider = provider
        self.model = model
        self.system = system
        self.messages: list[UnifiedMessage] = []
        self.total_usage = TokenUsage()

    async def submit(self, user_input: str):
        self.messages.append(UnifiedMessage(role="user", content=user_input))
        text_parts = []
        async for chunk in self.provider.stream(
            self.messages, self.model, self.system
        ):
            if chunk.type == "text":
                text_parts.append(chunk.text)
            if chunk.usage:
                self.total_usage += chunk.usage
            yield chunk
        self.messages.append(
            UnifiedMessage(role="assistant", content="".join(text_parts))
        )
```

**1.4 REPL `cli/repl.py`**

用 `prompt_toolkit.PromptSession` 读输入，`rich.Console` 流式渲染：
- Ctrl+C：打断当前生成（通过 `asyncio.CancelledError`）
- Ctrl+D：退出

**1.5 `main.py`**
```python
@click.command()
@click.option("--model", default="claude-sonnet-4-6")
@click.option("--provider", default=None, help="覆盖模型名的自动路由")
def cli(model, provider):
    asyncio.run(run_repl(model, provider))
```

**1.6 配置 `config.py`**

- 环境变量：`ANTHROPIC_API_KEY` / `DEEPSEEK_API_KEY` / `DASHSCOPE_API_KEY` / ...
- 可选 `~/.pyclaude/settings.json`（默认模型、默认 provider）

### 测试

- `test_providers/test_anthropic.py`：**respx mock** `/v1/messages` 的 SSE 响应，验证 chunk 序列和 usage
- `test_providers/test_openai_compat.py`：mock `/v1/chat/completions`，重点测 **tool_call 分片拼接**
- `test_engine.py`：用 FakeProvider（conftest.py 定义）返回预设 chunks，验证 `messages` 追加正确
- `test_e2e.py`（可选，`@pytest.mark.e2e`，默认不跑）：真调 DeepSeek 做一次"回复 hello"

**验收**：
- `pyclaude --model claude-sonnet-4-6` 能对话
- `pyclaude --model deepseek-chat` 能对话
- Ctrl+C 能打断
- `pytest` 全绿

---

## Phase 2：工具系统 + 权限（3 周）

**目标**：LLM 能调用 6 个工具，危险操作询问用户。

### 任务

**2.1 Tool 抽象 `tools/base.py`**
```python
class Tool(ABC):
    name: str
    description: str
    input_model: type[BaseModel]

    @property
    def is_read_only(self) -> bool:
        return False

    @abstractmethod
    async def call(self, input: BaseModel, ctx: ToolContext) -> str: ...

    def to_schema(self) -> ToolSchema:
        return ToolSchema(
            name=self.name,
            description=self.description,
            json_schema=self.input_model.model_json_schema(),
        )
```

**2.2 六个工具**

| 工具 | 要点 |
|---|---|
| `BashTool` | `asyncio.create_subprocess_shell`，timeout 保护，合并 stdout/stderr，禁止 `cd`（文档和原版一致） |
| `ReadTool` | 文本文件，默认 2000 行上限，带 `lineno\ttext` 前缀；PDF/图片放 v2 |
| `EditTool` | 必须先 Read（ctx 维护 `read_files: set`）；`old_string` 唯一性检查，支持 `replace_all` |
| `WriteTool` | 覆盖已存在文件前必须 Read 过；父目录检查 |
| `GlobTool` | `pathlib.glob`，按 mtime 倒序 |
| `GrepTool` | 调用系统 `rg`（依赖 ripgrep 已装），支持 glob 过滤、content/files_with_matches 两种模式 |

**2.3 引擎支持工具调用循环 `engine.py`**

扩展 submit：
```python
async def submit(self, user_input: str):
    self.messages.append(UnifiedMessage(role="user", content=user_input))
    for turn in range(self.max_turns):
        text_parts, tool_calls = [], []
        async for chunk in self.provider.stream(
            self.messages, self.model, self.system,
            tools=[t.to_schema() for t in self.tools],
        ):
            if chunk.type == "text":
                text_parts.append(chunk.text)
            elif chunk.type == "tool_call":
                tool_calls.append(chunk.tool_call)
            if chunk.usage:
                self.total_usage += chunk.usage
            yield chunk

        self.messages.append(UnifiedMessage(
            role="assistant",
            content="".join(text_parts) or None,
            tool_calls=tool_calls,
        ))

        if not tool_calls:
            return  # 纯文本回复，结束

        for tc in tool_calls:
            result = await self._execute_tool(tc)
            self.messages.append(UnifiedMessage(
                role="tool", tool_call_id=tc.id, content=result
            ))
```

**2.4 权限 `permissions.py`**
```python
class PermissionManager:
    def __init__(self, mode="normal"):
        self.mode = mode  # normal | auto | bypass
        self.session_allowed: set[str] = set()

    async def check(self, tool: Tool, input: dict) -> bool:
        if tool.is_read_only or self.mode == "bypass":
            return True
        key = f"{tool.name}:{self._hash_input(input)}"
        if key in self.session_allowed:
            return True
        # prompt_toolkit 异步询问，保持和 REPL 协作
        answer = await ask_user(f"Allow {tool.name}? [y/n/always]")
        if answer == "always":
            self.session_allowed.add(key)
        return answer in ("y", "always")
```

### 测试

每个工具一个测试文件（用 `tmp_path`）：
- `test_bash.py`：正常 echo / 非零退出 / 超时 / cwd
- `test_read.py`：小文件 / offset+limit / 不存在
- `test_edit.py`：唯一匹配成功 / 多匹配报错 / replace_all / 未读先写报错
- `test_write.py`：新建 / 覆盖必须先读 / 父目录不存在
- `test_glob.py`：模式 + mtime 排序
- `test_grep.py`：依赖系统 `rg`，测 content / files-only

引擎集成 `test_engine_with_tools.py`：
- FakeProvider 连续返回 tool_call，验证工具被调用、`tool_call_id` 匹配、结果作为 role="tool" 消息回传
- max_turns 保护

权限 `test_permissions.py`：
- read-only 不询问
- bypass 模式全通过
- always 后续同参数命中缓存

**验收**：
- DeepSeek 和 Claude 都能完成"找到 `foo.py`，把里面的 print 改成 logging.info"
- 权限询问在 REPL 中正常工作（流式输出和询问不打架）
- 所有单测通过

---

## Phase 2.5：Harness 质量基线（1 周，与 Phase 2 尾声并行）

**目标**：让 pyclaude 不仅**跑得通**，还**跑得好**。建立 eval 套件、结构化日志、工具
设计规范——这些是"harness coding"区别于"写 CLI"的关键。

### 背景：为什么需要这一阶段

pyclaude 是一个 agent harness。Claude Code 官方团队能让 Claude 稳定完成复杂任务，
不是因为 prompt 写得神，而是因为围绕 LLM 建了一圈精心设计的基础设施：

- 每个工具的错误信息都是**教学材料**（告诉模型下一步该做什么），不是 Python stack trace
- 工具描述中明确列出 failure mode（"CRITICAL: old_string must match EXACTLY"）
- 会话全部落盘，方便回放调试
- 有固定的 eval 任务集验证任何工具改动不退化

如果跳过这一阶段直接做 Phase 3，你会遇到：
- 模型在 Edit 工具上反复失败却不知道为什么
- 某天改了工具描述，发现以前能跑的任务突然不行了，无法定位
- 无法客观回答"DeepSeek 比 Claude 差多少"

### 任务

#### 2.5.1 结构化日志 `logging.py`

每次工具调用、每条消息、每次 API 调用都写一条 JSON 行到
`~/.pyclaude/sessions/<session_id>/events.jsonl`：

```python
logger.log_event({
    "event": "tool_call",
    "tool": "Edit",
    "args_hash": hash_of(arguments),   # 不存参数本身（可能敏感），存 hash
    "duration_ms": 23,
    "result": "ok" | "error",
    "error_kind": None | "not_found" | "ambiguous_match" | ...,
    "turn": 3,
    "session_id": "abc123",
    "model": "claude-sonnet-4-6",
    "ts": "2026-04-20T10:23:45Z",
})
```

事件类型：`tool_call` / `user_message` / `assistant_message` / `api_call` / `permission_prompt`。

**不记录**：工具参数明文、模型原始输出（可能含敏感内容）。只记录 metadata。

#### 2.5.2 工具设计规范 `docs/tool_design.md`

一份项目内部文档，写明 6 个核心工具的设计原则：

**错误信息三原则**：
1. **说明失败了什么**（not just "error"）
2. **说明为什么会失败**（常见原因）
3. **告诉模型下一步做什么**（具体的 tool 建议）

对比：

```python
# ❌ 弱实践
raise ValueError("old_string not found")

# ✅ harness 实践
return ToolError(
    f"Edit failed: old_string not found in {path}.\n"
    f"This usually means:\n"
    f"1. The file has been modified since you last Read it\n"
    f"2. Whitespace or indentation doesn't match exactly\n"
    f"3. You're editing the wrong file\n"
    f"Suggested next step: Read {path} again to get the current content, "
    f"then retry Edit with the exact string."
)
```

每个工具（Bash/Read/Edit/Write/Glob/Grep）列出：
- 主要 failure mode
- 每种 failure 的错误信息模板
- 工具描述里必须写明的 "CRITICAL" 警告

#### 2.5.3 Eval 套件 `evals/`

```
evals/
├── tasks/                              # 每个 .yaml 是一个任务
│   ├── 001_find_todo.yaml              # "找出 repo 里所有 TODO 注释"
│   ├── 002_fix_typo.yaml               # "把 foo.py 里 recieve 改成 receive"
│   ├── 003_rename_variable.yaml        # "把 bar.py 里变量 x 重命名为 count"
│   ├── 004_add_logging.yaml            # "在 baz.py 的 main() 开头加 logging"
│   └── 005_search_usage.yaml           # "找出所有调用 process_data 的地方"
├── fixtures/                           # 每个任务的初始文件状态
│   └── 001_find_todo/
│       └── project/
│           └── ...
└── run_evals.py                        # 执行引擎
```

每个 task 的 YAML 定义：
```yaml
id: 002_fix_typo
description: Fix a typo in a Python file
fixture: fixtures/002_fix_typo
prompt: "Fix the typo in foo.py where 'recieve' should be 'receive'"
max_turns: 10
verify:
  - type: file_contains
    path: foo.py
    text: "def receive("
  - type: file_not_contains
    path: foo.py
    text: "recieve"
limits:
  max_tool_calls: 8      # 工具调用数上限（超了算通过但打警告）
  max_cost_usd: 0.05     # 成本上限
```

`run_evals.py` 对每个任务：
1. 复制 fixture 到临时目录
2. 启动一个 pyclaude engine（禁用权限询问，bypass 模式）
3. 发送 prompt，让模型自主完成
4. 跑 verify 规则，记录通过/失败、工具调用数、成本
5. 输出 Markdown 报告：

```
## Eval Report — 2026-04-20

Model: claude-sonnet-4-6
─────────────────────────────────────────────
✅ 001_find_todo       (4 calls,  $0.012)
✅ 002_fix_typo        (3 calls,  $0.008)
✅ 003_rename_variable (5 calls,  $0.015)
✅ 004_add_logging     (3 calls,  $0.009)
✅ 005_search_usage    (2 calls,  $0.005)
─────────────────────────────────────────────
Pass: 5/5 (100%)  Total cost: $0.049  Avg calls: 3.4

Model: deepseek-chat
─────────────────────────────────────────────
✅ 001_find_todo       (6 calls,  $0.001)
✅ 002_fix_typo        (4 calls,  $0.001)
⚠️ 003_rename_variable (12 calls, $0.002) — exceeded max_tool_calls
❌ 004_add_logging     (10 calls, $0.002) — verify failed: no logging import
✅ 005_search_usage    (3 calls,  $0.001)
─────────────────────────────────────────────
Pass: 3/5 (60%)   Total cost: $0.007  Avg calls: 7.0
```

#### 2.5.4 引擎支持 non-interactive 模式

`engine.py` 加一个 "one-shot" 入口，供 evals 调用：
```python
async def run_until_done(self, prompt: str, max_turns: int = 20) -> RunResult:
    """执行到模型停止调用工具。返回完整转录 + 统计。"""
```

#### 2.5.5 CLI 加 `--eval` 子命令（可选）

```bash
pyclaude-eval --model claude-sonnet-4-6
pyclaude-eval --model deepseek-chat --tasks 001,002
pyclaude-eval --all-models --report report.md
```

### 测试

- `tests/test_logging.py`：事件格式、路径、敏感数据不泄露
- `tests/evals/test_framework.py`：eval 框架本身的测试（verify 规则、fixture 复制、max_turns 截断）
- **evals 本身不进 CI**（成本不可控），本地手动跑

### 验收

- `ruff`/`mypy`/`pytest` 全绿
- `~/.pyclaude/sessions/<id>/events.jsonl` 记录所有 tool_call，可用 `jq` 查询
- 5 个 eval 任务齐备
- Claude Sonnet 通过率 100%，DeepSeek-V3 通过率 ≥ 60%
- `docs/tool_design.md` 写完，每个工具的错误信息都对照原则重审过
- 每次动工具相关代码前，**本地跑一次 evals**，退化的任务必须修或明确接受

---

## Phase 3：上下文 + 命令 + 成本（1-2 周）

**目标**：让 pyclaude 像 Claude Code 一样"懂"项目：加载 CLAUDE.md、知道 git 状态、能切模型、能看花了多少钱。

### 任务

**3.1 上下文 `context.py`**
```python
async def load_user_context(cwd: Path) -> dict[str, str]:
    parts = {}
    if await is_git_repo(cwd):
        parts["git_status"] = await get_git_status(cwd)
    parts["memory"] = load_claude_md_cascade(cwd)
    parts["system"] = f"cwd={cwd}, date={today()}, platform={platform.system()}"
    return parts
```

CLAUDE.md 级联：
1. `~/.claude/CLAUDE.md`（用户全局）
2. 项目根 `CLAUDE.md`
3. 从 cwd 向上遍历到 git 根，途中所有 `CLAUDE.md`

**3.2 系统提示 `prompts/system.py`**

根据 provider family 微调（Claude 风格 vs OpenAI 风格），注入工具描述、用户上下文、环境信息。

**3.3 命令 `commands/`**

每个命令是 dataclass：
```python
@dataclass
class Command:
    name: str
    description: str
    run: Callable[[REPL, str], Awaitable[None]]
```

MVP 命令：
- `/exit` - 退出
- `/clear` - 清空消息历史（保留 system）
- `/help` - 列出所有命令
- `/model <name>` - 切换模型（重新路由 Provider）
- `/cost` - 显示累积 token 和成本估算

**3.4 成本 `cost.py`**

定价表（USD / 1M token，input / output）：
```python
PRICING = {
    "claude-sonnet-4-6":   (3.0, 15.0),
    "claude-opus-4-6":     (15.0, 75.0),
    "claude-haiku-4-5-20251001": (0.80, 4.0),
    "deepseek-chat":       (0.14, 0.28),
    "deepseek-reasoner":   (0.55, 2.19),
    "qwen-plus":           (0.08, 0.24),
    "glm-4-plus":          (0.07, 0.07),
    "moonshot-v1-128k":    (8.0, 8.0),
    # ... 定期更新
}
```

引擎累加 `TokenUsage`，`/cost` 展示总用量 + 换算 USD。

### 测试

- `test_context.py`：CLAUDE.md 级联、git 状态解析
- `test_commands.py`：命令解析（如 `/model foo`）、每个命令的 run 行为
- `test_cost.py`：单次计算、跨模型累加

**验收**：
- 项目里的 `CLAUDE.md` 会被加载
- `/model claude-opus-4-6` 切换后历史保留，继续对话
- `/cost` 输出准确

---

## 🎉 MVP 完成标志

Phase 0–3 + 2.5 完成后：

### Layer 1（代码质量）
- ✅ 支持 Claude + 主流国产模型 + Ollama 本地
- ✅ 6 个核心工具 + 权限询问
- ✅ CLAUDE.md + git 上下文
- ✅ 5 个斜杠命令 + 成本追踪
- ✅ 测试覆盖 ≥ 70%，CI 可跑

### Layer 2（Harness 质量）
- ✅ 结构化事件日志落盘 (`events.jsonl`)，可回放调试
- ✅ 5 个 eval 任务齐备，Claude Sonnet 通过率 100%、DeepSeek ≥ 60%
- ✅ 工具错误信息全部按"说明失败/说明原因/建议下一步"三原则写过
- ✅ `docs/tool_design.md` 作为工具重构时的校准文档

**预估工作量：7–9 周业余（每周 10–15 小时）** *(比原估计多 1 周，因 Phase 2.5)*

此时你应该已经对"Claude Code 架构"和"agent harness 设计"有非常深的理解，并有一个
**能天天用、改动不翻车**的工具。

---

## v2 扩展路线（按需选做）

### Phase 4：会话持久化（1 周）
- `~/.pyclaude/sessions/<id>/transcript.jsonl`
- `--resume` 恢复
- 测试：往返序列化一致

### Phase 5：自动压缩（1-2 周）
- 接近上下文上限时，调 LLM 生成摘要
- 保留最近 N 轮 + 摘要
- 测试：压缩前后 token 数对比

### Phase 6：AgentTool（2-3 周）
- **简化版**：同进程子 QueryEngine
- 不做 worktree 和 subprocess backend
- 测试：子 Agent 能用受限工具集

### Phase 7：MCP 客户端（2-3 周）
- 用官方 `mcp` Python SDK
- 只做 stdio servers
- `AsyncExitStack` 统一管理生命周期
- 测试：mock MCP server（官方 SDK 有 utilities）

### Phase 8+（按需）：Hook、Skill、Plugin、Worktree、Swarm

---

## 测试策略

### 三层测试

1. **单元测试** — 每个模块独立测，mock 掉 IO 和 LLM
2. **集成测试** — FakeProvider 测 Engine + Tools 协同
3. **端到端**（`@pytest.mark.e2e`，默认不跑）— 真调 DeepSeek（便宜）验证

### Mock 策略

- HTTP 层：`respx` mock `httpx` 和 `openai/anthropic` SDK 底层请求
- 文件系统：`tmp_path` fixture
- LLM 响应：`conftest.py` 提供 `FakeProvider`，接受预设 chunk 列表

### FakeProvider 范例

```python
# conftest.py
class FakeProvider(LLMProvider):
    name = "fake"
    def __init__(self, scripted_chunks: list[list[StreamChunk]]):
        self.turns = iter(scripted_chunks)
    async def stream(self, *args, **kwargs):
        for chunk in next(self.turns):
            yield chunk
    def supports_tools(self, model): return True
```

### 覆盖率目标
- MVP 完成：**≥ 70%**
- 核心模块（`engine`、`providers`、`tools`）：**≥ 85%**

### CI（GitHub Actions）
```yaml
- ruff check
- mypy src/
- pytest -m "not e2e" --cov=pyclaude --cov-fail-under=70
```

---

## 关键架构决策

1. **Provider 抽象只做两个**：`AnthropicProvider` + `OpenAICompatProvider`。国产模型全走 OpenAI 兼容，原计划里的 `BaiduProvider` / `ZhipuProvider` 都不需要。
2. **放弃 React/Ink UI**：`prompt_toolkit` + `rich` 够用。
3. **异步文件 IO 只在必要时用**：本地文件 `path.read_text()`，子进程和 HTTP 用 asyncio。
4. **Token 用 SDK 返回值**：不自己算，相信 provider 的 `usage`。
5. **权限从 Phase 2 开始**：和工具同时落地，避免"先不安全后补"。
6. **Harness 质量是一等公民**：Phase 2.5 的 eval + 日志 + 工具设计规范不是"nice to have"。任何工具相关改动之前必须跑一遍 evals。
7. **工具错误信息是 prompt 的一部分**：每条错误信息都会被模型读到并影响下一步决策。按"说明失败/说明原因/建议下一步"三原则写。
8. **日志记 metadata 不记明文**：工具参数、模型输出都可能含敏感内容，事件日志只存 hash + 分类。
9. **学习项目不做的**：Bedrock/Vertex、企业配置、插件市场、远程触发、调度器、Swarm。

---

## 快速启动顺序

Phase 0 从这 7 个文件开始：

1. `pyproject.toml`
2. `src/pyclaude/types.py`
3. `src/pyclaude/providers/base.py`
4. `src/pyclaude/providers/anthropic_provider.py` — 骨架（stream 方法先 raise NotImplementedError）
5. `src/pyclaude/providers/openai_compat.py` — 同上
6. `src/pyclaude/providers/registry.py`
7. `tests/conftest.py` + `tests/test_types.py` + `tests/test_providers/test_registry.py`

跑通 `pytest` 和 `mypy` 就算 Phase 0 完成。然后进 Phase 1 把两个 Provider 的 `stream` 实现完。
