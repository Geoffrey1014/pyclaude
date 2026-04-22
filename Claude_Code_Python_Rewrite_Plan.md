# Claude Code Python 重写完整计划

> ⚠️ **状态：历史档案（已被取代）**
>
> 此文件是 pyclaude 项目的 **v1 设计草案**（2026-04-19）。经过 Phase 1 实施
> 和架构反思（2026-04-22），已被 **`MVP_Plan.md`** 取代。
>
> 主要变化：
> - 10 Phase 完整版（20-28 周）→ 4 Phase MVP（6-8 周）+ v2 扩展
> - 单层测试（Phase 10 集中） → 双层质量（代码 + Harness，每 Phase 配套）
> - Multi-LLM 独立设计 → Provider 抽象 Phase 0 就做
>
> 保留此文件用于：
> - **对照参考**（看"过度设计 → MVP"的思维演化）
> - 原版 Claude Code 的架构拆解（v2 计划里被压缩的部分）
>
> **当前权威计划见 [`MVP_Plan.md`](MVP_Plan.md)**，架构决策见 [`pyclaude/docs/decisions/`](pyclaude/docs/decisions/)。

---

## 项目概述

将 Claude Code（Anthropic 官方 AI CLI 工具）从 TypeScript/React 完整重写为 Python。原项目约 1,884 个 TypeScript 文件，34MB 源码。Python 版本定位为**学习研究项目**，采用纯命令行界面。

**项目名称建议：** `pyclaude` 或 `claude-py`

**技术栈选型：**

| 层面 | TypeScript 原版 | Python 重写方案 |
|------|----------------|----------------|
| 运行时 | Bun/Node.js | Python 3.11+ (asyncio) |
| UI 框架 | Ink (终端React) | 纯 print/input + rich (彩色输出) |
| API SDK | @anthropic-ai/sdk | anthropic (官方 Python SDK) |
| MCP SDK | @modelcontextprotocol/sdk | mcp (官方 Python SDK) |
| Schema 校验 | Zod v4 | Pydantic v2 |
| CLI 框架 | Commander.js | Click 或 Typer |
| 异步 | Promise/async-await | asyncio + aiofiles |
| 进程管理 | child_process | subprocess + asyncio.create_subprocess |
| 配置管理 | 自定义 JSON | Pydantic Settings |
| 测试 | Jest/Vitest | pytest + pytest-asyncio |

---

## 整体架构

```
pyclaude/
├── pyproject.toml              # 项目配置
├── src/
│   └── pyclaude/
│       ├── __init__.py
│       ├── main.py             # CLI 入口
│       ├── query_engine.py     # 核心对话引擎
│       ├── query.py            # API 调用 & 消息标准化
│       ├── tool.py             # 工具抽象层
│       ├── task.py             # 任务抽象
│       ├── state.py            # 全局状态管理
│       ├── context.py          # 系统上下文构建
│       ├── history.py          # 会话历史管理
│       │
│       ├── cli/                # CLI 界面
│       │   ├── __init__.py
│       │   ├── repl.py         # 交互式 REPL
│       │   ├── display.py      # 消息渲染
│       │   └── input.py        # 用户输入处理
│       │
│       ├── tools/              # 内置工具
│       │   ├── __init__.py
│       │   ├── base.py         # 工具基类
│       │   ├── bash_tool.py
│       │   ├── file_read_tool.py
│       │   ├── file_edit_tool.py
│       │   ├── file_write_tool.py
│       │   ├── glob_tool.py
│       │   ├── grep_tool.py
│       │   ├── agent_tool.py
│       │   ├── web_search_tool.py
│       │   ├── web_fetch_tool.py
│       │   ├── notebook_edit_tool.py
│       │   ├── todo_write_tool.py
│       │   └── task_output_tool.py
│       │
│       ├── commands/           # Slash 命令
│       │   ├── __init__.py
│       │   ├── base.py         # 命令基类
│       │   ├── help.py
│       │   ├── compact.py
│       │   ├── config.py
│       │   ├── commit.py
│       │   ├── review.py
│       │   ├── context.py
│       │   ├── cost.py
│       │   ├── diff.py
│       │   ├── memory.py
│       │   ├── session.py
│       │   ├── clear.py
│       │   ├── mcp.py
│       │   ├── login.py
│       │   └── skills.py
│       │
│       ├── services/           # 服务层
│       │   ├── __init__.py
│       │   ├── api/            # Anthropic API
│       │   │   ├── __init__.py
│       │   │   ├── client.py   # SDK 客户端工厂
│       │   │   ├── streaming.py # 流式响应
│       │   │   ├── retry.py    # 重试逻辑
│       │   │   └── errors.py   # 错误分类
│       │   │
│       │   ├── mcp/            # MCP 协议
│       │   │   ├── __init__.py
│       │   │   ├── client.py   # MCP 客户端管理
│       │   │   ├── config.py   # MCP 配置加载
│       │   │   └── types.py    # MCP 类型定义
│       │   │
│       │   ├── compact/        # 上下文压缩
│       │   │   ├── __init__.py
│       │   │   ├── compact.py  # 压缩逻辑
│       │   │   └── auto.py     # 自动压缩
│       │   │
│       │   ├── permissions/    # 权限管理
│       │   │   ├── __init__.py
│       │   │   ├── manager.py  # 权限管理器
│       │   │   └── rules.py    # 权限规则
│       │   │
│       │   └── session/        # 会话持久化
│       │       ├── __init__.py
│       │       ├── storage.py
│       │       └── memory.py
│       │
│       ├── agents/             # 多 Agent 系统
│       │   ├── __init__.py
│       │   ├── runner.py       # Agent 运行器
│       │   ├── definitions.py  # Agent 定义加载
│       │   ├── builtin.py      # 内置 Agent
│       │   ├── fork.py         # Fork 子 Agent
│       │   ├── worktree.py     # Git worktree 隔离
│       │   └── swarm.py        # Swarm 多 Agent 协作
│       │
│       ├── skills/             # 技能系统
│       │   ├── __init__.py
│       │   ├── loader.py       # 技能加载
│       │   └── executor.py     # 技能执行
│       │
│       ├── plugins/            # 插件系统
│       │   ├── __init__.py
│       │   ├── loader.py
│       │   └── registry.py
│       │
│       ├── hooks/              # Hook 系统
│       │   ├── __init__.py
│       │   ├── manager.py
│       │   └── types.py
│       │
│       ├── utils/              # 工具库
│       │   ├── __init__.py
│       │   ├── git.py          # Git 操作
│       │   ├── tokens.py       # Token 计算
│       │   ├── messages.py     # 消息处理
│       │   ├── config.py       # 配置管理
│       │   ├── auth.py         # 认证
│       │   ├── errors.py       # 错误处理
│       │   ├── bash.py         # Shell 命令解析
│       │   ├── file_ops.py     # 文件操作
│       │   ├── claude_md.py    # claude.md 记忆文件
│       │   └── model.py        # 模型选择
│       │
│       └── types/              # 类型定义
│           ├── __init__.py
│           ├── message.py
│           ├── tool.py
│           └── command.py
│
└── tests/
    ├── test_query_engine.py
    ├── test_tools/
    ├── test_services/
    └── test_agents/
```

---

## 分阶段实施计划

### Phase 1: 基础框架 (预计 2-3 周)

**目标：** 搭建项目骨架，实现最基本的对话循环

#### 1.1 项目初始化
- 创建 pyproject.toml，配置依赖
- 设置 pytest、mypy、ruff (linter) 等开发工具
- 创建基础目录结构

```toml
# pyproject.toml 核心依赖
[project]
dependencies = [
    "anthropic>=0.40.0",
    "click>=8.0",
    "rich>=13.0",
    "pydantic>=2.0",
    "aiofiles>=23.0",
]
```

#### 1.2 类型系统 (`types/`)

**对应原版：** `src/types/message.ts`, `src/Tool.ts`

定义核心数据模型：

```python
# types/message.py
from pydantic import BaseModel
from typing import Literal, Union
from datetime import datetime

class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str

class ToolUseBlock(BaseModel):
    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict

class ToolResultBlock(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: str | list

class UserMessage(BaseModel):
    type: Literal["user"] = "user"
    uuid: str
    content: str | list[TextBlock | ToolResultBlock]
    timestamp: datetime

class AssistantMessage(BaseModel):
    type: Literal["assistant"] = "assistant"
    uuid: str
    content: list[TextBlock | ToolUseBlock]
    request_id: str | None = None

Message = Union[UserMessage, AssistantMessage, SystemMessage]
```

#### 1.3 状态管理 (`state.py`)

**对应原版：** `src/state/AppStateStore.ts` (120+ 字段的 AppState)

Python 版简化为 dataclass + 观察者模式：

```python
# state.py
from dataclasses import dataclass, field
from typing import Callable

@dataclass
class ToolPermissionContext:
    mode: str = "normal"  # normal, auto, plan, bypass
    allowed_tools: set[str] = field(default_factory=set)
    denied_tools: set[str] = field(default_factory=set)

@dataclass
class AppState:
    messages: list = field(default_factory=list)
    model: str = "claude-sonnet-4-20250514"
    verbose: bool = False
    tool_permission_context: ToolPermissionContext = field(default_factory=ToolPermissionContext)
    tasks: dict = field(default_factory=dict)
    mcp_clients: list = field(default_factory=list)
    # ... 其他字段

class StateStore:
    """简化版状态存储，替代 React Context"""
    def __init__(self, initial: AppState):
        self._state = initial
        self._listeners: list[Callable] = []

    def get_state(self) -> AppState:
        return self._state

    def set_state(self, updater: Callable[[AppState], AppState]):
        old = self._state
        self._state = updater(old)
        for listener in self._listeners:
            listener(old, self._state)
```

#### 1.4 工具抽象层 (`tool.py`)

**对应原版：** `src/Tool.ts` (792行)

```python
# tool.py
from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import Any, Generic, TypeVar

Input = TypeVar("Input", bound=BaseModel)
Output = TypeVar("Output")

class ToolUseContext:
    """工具执行上下文"""
    messages: list  # 当前对话历史
    abort_controller: "AbortController"
    get_app_state: Callable
    set_app_state: Callable
    tool_use_id: str
    options: dict

class ToolDefinition(ABC, Generic[Input, Output]):
    """工具基类"""
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def get_prompt(self, **kwargs) -> str: ...

    @abstractmethod
    def get_input_schema(self) -> dict: ...

    @abstractmethod
    async def call(
        self, input: Input, context: ToolUseContext
    ) -> Output: ...

    def is_read_only(self) -> bool:
        return False

    def needs_permission(self, input: Input) -> bool:
        return not self.is_read_only()
```

#### 1.5 API 客户端 (`services/api/`)

**对应原版：** `src/services/api/client.ts`, `src/services/api/withRetry.ts`

```python
# services/api/client.py
import anthropic

async def get_anthropic_client(
    api_key: str | None = None,
    max_retries: int = 10,
) -> anthropic.AsyncAnthropic:
    """创建 Anthropic 客户端
    支持: 直接API, AWS Bedrock, Vertex AI, Azure Foundry
    """
    provider = get_api_provider()
    if provider == "bedrock":
        return anthropic.AsyncAnthropicBedrock(...)
    elif provider == "vertex":
        return anthropic.AsyncAnthropicVertex(...)
    else:
        return anthropic.AsyncAnthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"),
            max_retries=max_retries,
        )
```

```python
# services/api/retry.py
BASE_DELAY_MS = 500
MAX_529_RETRIES = 3

async def query_with_retry(
    client, messages, model, tools, system,
    max_retries=10, abort_signal=None
):
    """带重试的 API 调用
    处理: 429 限流, 529 过载, 401 认证刷新, 网络错误
    """
    for attempt in range(max_retries):
        try:
            async with client.messages.stream(...) as stream:
                async for event in stream:
                    yield event
        except anthropic.RateLimitError:
            delay = BASE_DELAY_MS * (2 ** attempt) / 1000
            await asyncio.sleep(delay)
        except anthropic.OverloadedError:
            if attempt >= MAX_529_RETRIES:
                raise
            await asyncio.sleep(1)
```

#### 1.6 核心查询引擎 (`query_engine.py`)

**对应原版：** `src/QueryEngine.ts` (1,295行) — 这是整个系统的心脏

```python
# query_engine.py
class QueryEngineConfig:
    cwd: str
    tools: list[ToolDefinition]
    commands: list[Command]
    mcp_clients: list
    agents: list
    can_use_tool: Callable  # 权限检查函数
    get_app_state: Callable
    set_app_state: Callable
    model: str
    max_turns: int = 200
    thinking_config: dict | None = None

class QueryEngine:
    """
    管理对话生命周期的核心引擎
    一个 QueryEngine 对应一次对话会话
    """
    def __init__(self, config: QueryEngineConfig):
        self.config = config
        self.messages: list[Message] = config.initial_messages or []
        self.abort_controller = AbortController()
        self.total_usage = Usage()

    async def submit_message(self, user_input: str):
        """处理用户输入，驱动完整的对话循环"""
        # 1. 构建用户消息（附加上下文）
        user_msg = await self._build_user_message(user_input)
        self.messages.append(user_msg)

        # 2. 获取系统提示
        system_prompt = await self._build_system_prompt()

        # 3. 进入 API 循环
        turn = 0
        while turn < self.config.max_turns:
            # 3a. 调用 API
            response = await self._query_api(system_prompt)

            # 3b. 处理响应中的工具调用
            tool_uses = self._extract_tool_uses(response)
            if not tool_uses:
                break  # 纯文本回复，结束循环

            # 3c. 执行工具
            tool_results = await self._execute_tools(tool_uses)
            self.messages.append(tool_results)

            # 3d. 检查是否需要自动压缩
            await self._maybe_auto_compact()

            turn += 1

    async def _query_api(self, system_prompt):
        """调用 Anthropic API"""
        normalized = normalize_messages(self.messages)
        return await query(
            client=self.client,
            messages=normalized,
            model=self.config.model,
            tools=self._get_tool_schemas(),
            system=system_prompt,
        )

    async def _execute_tools(self, tool_uses):
        """执行工具调用，处理权限"""
        results = []
        for tool_use in tool_uses:
            tool = self._find_tool(tool_use.name)
            # 权限检查
            permission = await self.config.can_use_tool(tool, tool_use.input)
            if permission.allowed:
                result = await tool.call(tool_use.input, self._context())
                results.append(ToolResult(id=tool_use.id, content=result))
            else:
                results.append(ToolResult(id=tool_use.id, content=permission.denial_message))
        return results
```

#### 1.7 CLI REPL (`cli/repl.py`)

**对应原版：** `src/components/REPL.tsx` (React/Ink 终端 UI)

Python 版用纯 print + rich 实现：

```python
# cli/repl.py
from rich.console import Console
from rich.markdown import Markdown
from rich.live import Live

console = Console()

class REPL:
    def __init__(self, engine: QueryEngine):
        self.engine = engine

    async def run(self):
        console.print("[bold]Claude Code (Python)[/bold]")
        console.print(f"Model: {self.engine.config.model}")

        while True:
            try:
                user_input = input("\n> ")
            except (EOFError, KeyboardInterrupt):
                break

            if user_input.startswith("/"):
                await self._handle_command(user_input)
                continue

            # 流式输出
            async for event in self.engine.submit_message(user_input):
                if event.type == "text":
                    console.print(event.text, end="")
                elif event.type == "tool_use":
                    console.print(f"\n[dim]⚡ {event.name}[/dim]")
                elif event.type == "tool_result":
                    console.print(f"[green]✓[/green] Done")
```

**Phase 1 交付物：** 能与 Claude API 进行基本对话，无工具调用。

---

### Phase 2: 工具系统 (预计 3-4 周)

**目标：** 实现核心工具，让 Claude 能读写文件、执行命令

#### 2.1 BashTool

**对应原版：** `src/tools/BashTool/` (含命令语义分析、安全校验、沙箱支持)

```python
# tools/bash_tool.py
class BashToolInput(BaseModel):
    command: str
    description: str | None = None
    timeout: int | None = 120000  # ms

class BashTool(ToolDefinition[BashToolInput, str]):
    name = "Bash"

    async def call(self, input: BashToolInput, ctx: ToolUseContext) -> str:
        # 安全检查
        self._validate_command(input.command)

        # 执行命令
        proc = await asyncio.create_subprocess_shell(
            input.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=ctx.cwd,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=input.timeout / 1000
            )
        except asyncio.TimeoutError:
            proc.kill()
            return f"Command timed out after {input.timeout}ms"

        return self._format_output(stdout, stderr, proc.returncode)

    def _validate_command(self, command: str):
        """命令安全校验：检测危险操作"""
        dangerous_patterns = [
            r'rm\s+-rf\s+/',
            r'chmod\s+777',
            r'>\s*/dev/sd',
        ]
        # ...
```

#### 2.2 FileReadTool

**对应原版：** `src/tools/FileReadTool/` (支持 PDF、图片、Notebook)

```python
# tools/file_read_tool.py
class FileReadToolInput(BaseModel):
    file_path: str
    offset: int | None = None
    limit: int | None = None

class FileReadTool(ToolDefinition[FileReadToolInput, str]):
    name = "Read"

    async def call(self, input: FileReadToolInput, ctx) -> str:
        path = Path(input.file_path)

        if path.suffix == '.pdf':
            return await self._read_pdf(path)
        elif path.suffix in ('.png', '.jpg', '.jpeg', '.gif'):
            return await self._read_image(path)
        elif path.suffix == '.ipynb':
            return await self._read_notebook(path)
        else:
            return await self._read_text(path, input.offset, input.limit)

    async def _read_text(self, path, offset=None, limit=None):
        async with aiofiles.open(path) as f:
            lines = await f.readlines()
        start = offset or 0
        end = start + (limit or 2000)
        numbered = [f"{i+start+1}\t{line}" for i, line in enumerate(lines[start:end])]
        return "".join(numbered)
```

#### 2.3 FileEditTool

**对应原版：** `src/tools/FileEditTool/` (精确字符串替换)

```python
class FileEditToolInput(BaseModel):
    file_path: str
    old_string: str
    new_string: str
    replace_all: bool = False

class FileEditTool(ToolDefinition):
    name = "Edit"

    async def call(self, input, ctx):
        content = Path(input.file_path).read_text()
        count = content.count(input.old_string)

        if count == 0:
            raise ToolError(f"old_string not found in {input.file_path}")
        if count > 1 and not input.replace_all:
            raise ToolError(f"old_string found {count} times. Use replace_all or provide more context.")

        if input.replace_all:
            new_content = content.replace(input.old_string, input.new_string)
        else:
            new_content = content.replace(input.old_string, input.new_string, 1)

        Path(input.file_path).write_text(new_content)
        return f"Edited {input.file_path}"
```

#### 2.4 GlobTool & GrepTool

```python
# tools/glob_tool.py — 基于 pathlib.glob
class GlobTool(ToolDefinition):
    name = "Glob"
    async def call(self, input, ctx):
        matches = sorted(Path(input.path or ctx.cwd).glob(input.pattern),
                        key=lambda p: p.stat().st_mtime, reverse=True)
        return "\n".join(str(m) for m in matches[:200])

# tools/grep_tool.py — 基于 subprocess 调用 rg
class GrepTool(ToolDefinition):
    name = "Grep"
    async def call(self, input, ctx):
        args = ["rg", input.pattern]
        if input.glob: args.extend(["--glob", input.glob])
        if input.output_mode == "content": args.append("-n")
        else: args.append("-l")
        proc = await asyncio.create_subprocess_exec(*args, ...)
        stdout, _ = await proc.communicate()
        return stdout.decode()[:100000]
```

#### 2.5 其他工具

| 工具 | Python 实现要点 |
|------|----------------|
| FileWriteTool | `Path.write_text()` / `aiofiles.open('w')` |
| WebSearchTool | 调用 Anthropic 的搜索 API 或 SerpAPI |
| WebFetchTool | `httpx.AsyncClient` 抓取 + `markdownify` 转换 |
| NotebookEditTool | `nbformat` 库操作 .ipynb |
| TodoWriteTool | 内存中维护 todo list，纯数据操作 |
| TaskOutputTool | 将 Agent 结果写入磁盘文件 |

#### 2.6 工具注册表 (`tools/__init__.py`)

**对应原版：** `src/tools.ts` (工具池组装)

```python
# tools/__init__.py
def assemble_tool_pool(permission_context, mcp_tools=None):
    """组装工具池，根据权限过滤"""
    core_tools = [
        BashTool(), FileReadTool(), FileEditTool(),
        FileWriteTool(), GlobTool(), GrepTool(),
        AgentTool(), WebSearchTool(), WebFetchTool(),
        NotebookEditTool(), TodoWriteTool(),
    ]

    # 过滤被禁用的工具
    allowed = [t for t in core_tools
               if t.name not in permission_context.denied_tools]

    # 添加 MCP 工具
    if mcp_tools:
        allowed.extend(mcp_tools)

    return allowed
```

**Phase 2 交付物：** Claude 能读写文件、执行命令、搜索代码。

---

### Phase 3: 命令系统 & 上下文管理 (预计 2-3 周)

#### 3.1 命令框架

**对应原版：** `src/commands.ts` (87个命令的注册表)

```python
# commands/base.py
from dataclasses import dataclass
from typing import Callable, Awaitable

@dataclass
class Command:
    name: str              # 如 "compact"
    description: str
    aliases: list[str] = field(default_factory=list)
    hidden: bool = False
    run: Callable[..., Awaitable[str | None]] = None

    def matches(self, input: str) -> bool:
        cmd = input.lstrip("/").split()[0]
        return cmd == self.name or cmd in self.aliases

# commands/__init__.py
def get_all_commands() -> list[Command]:
    return [
        help_command, clear_command, compact_command,
        config_command, commit_command, review_command,
        context_command, cost_command, diff_command,
        memory_command, session_command, mcp_command,
        login_command, skills_command, # ...
    ]
```

#### 3.2 上下文构建 (`context.py`)

**对应原版：** `src/context.ts` (git 状态、claude.md 记忆)

```python
# context.py
import asyncio
from functools import lru_cache

async def get_git_status() -> str | None:
    """获取 git 状态快照 — 会话开始时调用一次"""
    if not await is_git_repo():
        return None

    branch, main_branch, status, log, user = await asyncio.gather(
        get_branch(),
        get_default_branch(),
        run_git("status", "--short"),
        run_git("log", "--oneline", "-n", "5"),
        run_git("config", "user.name"),
    )

    return "\n".join([
        "Git status (snapshot, won't update during conversation):",
        f"Current branch: {branch}",
        f"Main branch: {main_branch}",
        f"Git user: {user}" if user else "",
        f"Status:\n{status[:2000]}",
        f"Recent commits:\n{log}",
    ])

async def get_user_context() -> dict[str, str]:
    """构建用户上下文（注入到每条消息前）"""
    parts = {}
    git_status = await get_git_status()
    if git_status:
        parts["git_status"] = git_status

    memory = await load_claude_md_files()
    if memory:
        parts["memory"] = memory

    return parts

async def get_system_context() -> dict[str, str]:
    """构建系统上下文（注入到消息末尾）"""
    return {
        "cwd": os.getcwd(),
        "date": datetime.now().strftime("%Y-%m-%d"),
        "platform": platform.system(),
    }
```

#### 3.3 上下文压缩 (`services/compact/`)

**对应原版：** `src/services/compact/compact.ts`, `autoCompact.ts`

核心概念：当对话历史接近模型的上下文窗口限制时，自动调用 Claude 生成摘要替换旧消息。

```python
# services/compact/auto.py
AUTOCOMPACT_BUFFER_TOKENS = 13_000

def get_auto_compact_threshold(model: str) -> int:
    """计算自动压缩阈值"""
    context_window = get_context_window(model)  # 如 200k
    max_output = get_max_output_tokens(model)
    effective = context_window - max_output
    return effective - AUTOCOMPACT_BUFFER_TOKENS

async def maybe_auto_compact(messages, model, engine):
    """检查并执行自动压缩"""
    token_count = estimate_token_count(messages)
    threshold = get_auto_compact_threshold(model)

    if token_count > threshold:
        summary = await compact_conversation(messages, model)
        return apply_compaction(messages, summary)
    return messages

# services/compact/compact.py
async def compact_conversation(messages, model):
    """调用 Claude 生成对话摘要"""
    compact_prompt = build_compact_prompt(messages)
    response = await query(
        messages=[{"role": "user", "content": compact_prompt}],
        model=model,
        max_tokens=20000,
    )
    return parse_compact_response(response)
```

#### 3.4 会话历史 (`history.py`)

**对应原版：** `src/history.ts`

```python
# history.py
from pathlib import Path
import json

HISTORY_FILE = Path.home() / ".claude" / "history.jsonl"

@dataclass
class HistoryEntry:
    session_id: str
    command: str
    timestamp: str
    cwd: str

async def append_history(entry: HistoryEntry):
    async with aiofiles.open(HISTORY_FILE, "a") as f:
        await f.write(json.dumps(asdict(entry)) + "\n")

async def get_recent_history(limit=100) -> list[HistoryEntry]:
    """逆序读取最近的历史记录"""
    lines = Path(HISTORY_FILE).read_text().splitlines()
    return [HistoryEntry(**json.loads(l)) for l in lines[-limit:]]
```

**Phase 3 交付物：** 支持 slash 命令、自动上下文压缩、会话持久化。

---

### Phase 4: 权限系统 (预计 1-2 周)

#### 4.1 权限管理器

**对应原版：** `src/hooks/useCanUseTool.tsx`, `src/utils/permissions/`

```python
# services/permissions/manager.py
from enum import Enum

class PermissionMode(Enum):
    NORMAL = "normal"         # 每次询问
    AUTO = "auto"             # 只读操作自动允许
    ACCEPT_EDITS = "acceptEdits"  # 文件编辑自动允许
    BYPASS = "bypass"         # 全部自动允许
    PLAN = "plan"             # 规划模式

class PermissionDecision:
    allowed: bool
    reason: str | None = None

class PermissionManager:
    def __init__(self, mode: PermissionMode = PermissionMode.NORMAL):
        self.mode = mode
        self._rules: list[PermissionRule] = []
        self._session_allowed: set[str] = set()  # 本次会话已允许的

    async def check_permission(
        self, tool: ToolDefinition, input: dict
    ) -> PermissionDecision:
        # 1. 只读工具直接通过
        if tool.is_read_only():
            return PermissionDecision(allowed=True)

        # 2. bypass 模式全部通过
        if self.mode == PermissionMode.BYPASS:
            return PermissionDecision(allowed=True)

        # 3. auto 模式：安全操作通过
        if self.mode == PermissionMode.AUTO:
            if self._is_safe_operation(tool, input):
                return PermissionDecision(allowed=True)

        # 4. 检查规则
        for rule in self._rules:
            decision = rule.evaluate(tool, input)
            if decision is not None:
                return decision

        # 5. 交互式询问用户
        return await self._ask_user(tool, input)

    async def _ask_user(self, tool, input) -> PermissionDecision:
        response = input(f"Allow {tool.name}? [y/n/always] ")
        if response == "always":
            self._session_allowed.add(tool.name)
        return PermissionDecision(allowed=response in ("y", "always"))
```

**Phase 4 交付物：** 完整的权限控制，支持 auto/bypass 模式。

---

### Phase 5: MCP 协议集成 (预计 2-3 周)

#### 5.1 MCP 类型定义

**对应原版：** `src/services/mcp/types.ts`

```python
# services/mcp/types.py
from pydantic import BaseModel
from typing import Literal

class McpStdioConfig(BaseModel):
    type: Literal["stdio"] = "stdio"
    command: str
    args: list[str] = []
    env: dict[str, str] | None = None

class McpSSEConfig(BaseModel):
    type: Literal["sse"] = "sse"
    url: str
    headers: dict[str, str] | None = None

class McpHTTPConfig(BaseModel):
    type: Literal["http"] = "http"
    url: str
    headers: dict[str, str] | None = None

McpServerConfig = McpStdioConfig | McpSSEConfig | McpHTTPConfig
ConfigScope = Literal["local", "user", "project", "enterprise"]

class MCPServerConnection:
    name: str
    config: McpServerConfig
    scope: ConfigScope
    type: Literal["connected", "pending", "failed"]
    client: "Client | None"
    capabilities: dict | None
```

#### 5.2 MCP 客户端管理

**对应原版：** `src/services/mcp/client.ts` (memoized 连接、工具发现)

```python
# services/mcp/client.py
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.sse import sse_client

class MCPManager:
    def __init__(self):
        self._connections: dict[str, MCPServerConnection] = {}
        self._tools: list[ToolDefinition] = []

    async def connect_server(self, name: str, config: McpServerConfig):
        """连接到 MCP 服务器"""
        if name in self._connections:
            return self._connections[name]

        if isinstance(config, McpStdioConfig):
            params = StdioServerParameters(
                command=config.command,
                args=config.args,
                env=config.env,
            )
            session = await stdio_client(params).__aenter__()
        elif isinstance(config, McpSSEConfig):
            session = await sse_client(config.url).__aenter__()
        # ...

        # 发现工具
        tools_result = await session.list_tools()
        for tool_info in tools_result.tools:
            self._tools.append(MCPToolWrapper(name, tool_info, session))

        self._connections[name] = MCPServerConnection(
            name=name, type="connected", client=session
        )

    async def connect_all_from_config(self):
        """从配置文件加载所有 MCP 服务器"""
        configs = load_mcp_configs()  # .mcp.json + 全局配置
        for name, config in configs.items():
            try:
                await self.connect_server(name, config)
            except Exception as e:
                self._connections[name] = MCPServerConnection(
                    name=name, type="failed", error=str(e)
                )
```

#### 5.3 MCP 配置加载

**对应原版：** `src/services/mcp/config.ts` (多源配置合并)

```python
# services/mcp/config.py
def load_mcp_configs() -> dict[str, McpServerConfig]:
    """从多个源加载 MCP 配置，按优先级合并"""
    configs = {}

    # 1. 企业级配置 (最低优先级)
    enterprise_path = get_managed_mcp_path()
    if enterprise_path.exists():
        configs.update(load_json(enterprise_path))

    # 2. 用户全局配置
    global_path = Path.home() / ".claude" / "settings.json"
    if global_path.exists():
        settings = load_json(global_path)
        configs.update(settings.get("mcpServers", {}))

    # 3. 项目配置 (.mcp.json) (最高优先级)
    project_path = Path.cwd() / ".mcp.json"
    if project_path.exists():
        project_config = load_json(project_path)
        configs.update(project_config.get("mcpServers", {}))

    return configs
```

**Phase 5 交付物：** 能连接 MCP 服务器，使用 MCP 工具。

---

### Phase 6: 多 Agent 系统 (预计 3-4 周)

这是整个项目最复杂的部分。

#### 6.1 Agent 定义与加载

**对应原版：** `src/tools/AgentTool/loadAgentsDir.ts`, `builtInAgents.ts`

```python
# agents/definitions.py
@dataclass
class AgentDefinition:
    agent_type: str
    when_to_use: str
    tools: list[str]  # ["*"] = 所有工具
    model: str | None = None  # None = 继承父级
    max_turns: int = 200
    permission_mode: str = "acceptEdits"
    source: str = "built-in"
    system_prompt_fn: Callable[[], str] = lambda: ""

# agents/builtin.py
GENERAL_PURPOSE_AGENT = AgentDefinition(
    agent_type="general-purpose",
    when_to_use="General-purpose agent for complex tasks",
    tools=["*"],
    system_prompt_fn=lambda: (
        "You are an agent for Claude Code. "
        "Complete the task fully—don't gold-plate, but don't leave it half-done."
    ),
)

EXPLORE_AGENT = AgentDefinition(
    agent_type="Explore",
    when_to_use="Fast agent for exploring codebases",
    tools=["Glob", "Grep", "Read", "Bash"],
)

PLAN_AGENT = AgentDefinition(
    agent_type="Plan",
    when_to_use="Software architect for implementation plans",
    tools=["Glob", "Grep", "Read", "Bash"],
)

def load_custom_agents(directory: Path) -> list[AgentDefinition]:
    """从用户目录加载自定义 Agent（markdown frontmatter 格式）"""
    agents = []
    for md_file in directory.glob("**/*.md"):
        frontmatter, body = parse_frontmatter(md_file.read_text())
        agents.append(AgentDefinition(
            agent_type=frontmatter.get("name", md_file.stem),
            when_to_use=frontmatter.get("description", ""),
            tools=frontmatter.get("tools", ["*"]),
            model=frontmatter.get("model"),
            system_prompt_fn=lambda b=body: b,
            source="user",
        ))
    return agents
```

#### 6.2 Agent 运行器

**对应原版：** `src/tools/AgentTool/runAgent.ts` (完整的子 Agent 生命周期)

```python
# agents/runner.py
class AgentRunner:
    """运行子 Agent 的核心引擎"""

    async def run_agent(
        self,
        agent_def: AgentDefinition,
        prompt: str,
        parent_context: ToolUseContext,
        model_override: str | None = None,
        worktree_path: str | None = None,
    ) -> AgentResult:
        # 1. 解析模型
        model = resolve_agent_model(agent_def.model, model_override)

        # 2. 构建系统提示
        system_prompt = agent_def.system_prompt_fn()

        # 3. 解析工具集
        tools = resolve_agent_tools(agent_def.tools, parent_context)

        # 4. 初始化 Agent 专属 MCP
        agent_mcp = await init_agent_mcp(agent_def)

        # 5. 创建子引擎
        agent_id = generate_agent_id()
        sub_engine = QueryEngine(QueryEngineConfig(
            cwd=worktree_path or parent_context.cwd,
            tools=tools + agent_mcp.tools,
            model=model,
            max_turns=agent_def.max_turns,
        ))

        # 6. 运行对话循环
        try:
            result = await sub_engine.submit_message(prompt)
            return AgentResult(status="completed", data=result)
        except Exception as e:
            return AgentResult(status="failed", error=str(e))
        finally:
            await agent_mcp.cleanup()
```

#### 6.3 AgentTool (统一入口)

**对应原版：** `src/tools/AgentTool/AgentTool.tsx` (路由不同执行模式)

```python
# tools/agent_tool.py
class AgentToolInput(BaseModel):
    prompt: str
    description: str
    subagent_type: str | None = None
    model: Literal["sonnet", "opus", "haiku"] | None = None
    isolation: Literal["worktree"] | None = None
    run_in_background: bool = False

class AgentTool(ToolDefinition[AgentToolInput, dict]):
    name = "Agent"

    async def call(self, input: AgentToolInput, ctx: ToolUseContext):
        # 路由逻辑
        agent_def = self._resolve_agent(input.subagent_type)

        # Worktree 隔离
        worktree_path = None
        if input.isolation == "worktree":
            worktree_path = await create_agent_worktree(f"agent-{uuid4().hex[:8]}")

        # 同步 vs 异步
        if input.run_in_background:
            return await self._run_async(agent_def, input, ctx, worktree_path)
        else:
            return await self._run_sync(agent_def, input, ctx, worktree_path)

    async def _run_sync(self, agent_def, input, ctx, worktree_path):
        runner = AgentRunner()
        result = await runner.run_agent(
            agent_def, input.prompt, ctx, worktree_path=worktree_path
        )
        # Worktree 清理
        if worktree_path:
            await cleanup_worktree_if_no_changes(worktree_path)
        return result.data

    async def _run_async(self, agent_def, input, ctx, worktree_path):
        task_id = generate_task_id("local_agent")
        # 在后台 asyncio Task 中运行
        asyncio.create_task(
            self._background_agent(task_id, agent_def, input, ctx, worktree_path)
        )
        return {"status": "async_launched", "agent_id": task_id}
```

#### 6.4 Git Worktree 隔离

**对应原版：** `src/utils/worktree.ts`

```python
# agents/worktree.py
async def create_agent_worktree(slug: str) -> str:
    """创建 Git worktree 用于 Agent 隔离"""
    validate_slug(slug)

    repo_root = await find_git_root()
    worktree_dir = Path(repo_root) / ".claude" / "worktrees"
    worktree_path = worktree_dir / slug.replace("/", "+")
    branch_name = f"worktree-{slug.replace('/', '+')}"

    # 快速恢复：已存在直接返回
    if worktree_path.exists():
        head = await read_head_sha(worktree_path)
        if head:
            return str(worktree_path), branch_name, head

    # 创建 worktree
    worktree_dir.mkdir(parents=True, exist_ok=True)
    default_branch = await get_default_branch()

    await run_git("worktree", "add", "-B", branch_name,
                  str(worktree_path), f"origin/{default_branch}")

    # 记录 HEAD 用于后续变更检测
    head_commit = await run_git("rev-parse", "HEAD", cwd=str(worktree_path))

    # 符号链接 node_modules 等大目录
    await symlink_large_dirs(repo_root, worktree_path, ["node_modules", ".venv"])

    return str(worktree_path), branch_name, head_commit

async def has_worktree_changes(worktree_path: str, original_head: str) -> bool:
    """检查 worktree 是否有变更"""
    current_head = await run_git("rev-parse", "HEAD", cwd=worktree_path)
    if current_head != original_head:
        return True
    diff = await run_git("diff", "--stat", cwd=worktree_path)
    return bool(diff.strip())

async def remove_agent_worktree(worktree_path: str, branch: str):
    """清理无变更的 worktree"""
    await run_git("worktree", "remove", "--force", worktree_path)
    await run_git("branch", "-D", branch)
```

#### 6.5 Fork 子 Agent

**对应原版：** `src/tools/AgentTool/forkSubagent.ts`

```python
# agents/fork.py
FORK_BOILERPLATE = """<fork-boilerplate>
STOP. READ THIS FIRST.
You are a forked worker process. You are NOT the main agent.
RULES:
1. Do NOT spawn sub-agents; execute directly.
2. Do NOT converse or ask questions.
3. USE tools directly: Bash, Read, Write, etc.
4. Keep your report under 500 words.
5. Your response MUST begin with "Scope:".
</fork-boilerplate>"""

def build_forked_messages(directive: str, assistant_msg) -> list:
    """构建 fork 子 Agent 的消息
    关键：所有 fork 子 Agent 的前缀必须字节级相同，以最大化 prompt cache 命中率
    """
    # 克隆 assistant 消息
    tool_uses = [b for b in assistant_msg.content if b.type == "tool_use"]

    # 为每个 tool_use 生成相同的占位 tool_result
    tool_results = [
        {"type": "tool_result", "tool_use_id": tu.id,
         "content": "Fork started — processing in background"}
        for tu in tool_uses
    ]

    return [
        assistant_msg,
        UserMessage(content=[
            *tool_results,
            {"type": "text", "text": f"{FORK_BOILERPLATE}\n\nFork directive: {directive}"}
        ])
    ]

def is_in_fork_child(messages: list) -> bool:
    """防递归：检查是否已在 fork 子 Agent 中"""
    return any("<fork-boilerplate>" in str(m.content)
               for m in messages if m.type == "user")
```

#### 6.6 Swarm 多 Agent 协作

**对应原版：** `src/utils/swarm/`, `src/tools/shared/spawnMultiAgent.ts`

```python
# agents/swarm.py
class SwarmBackend(ABC):
    """多 Agent 后端抽象"""
    @abstractmethod
    async def spawn(self, config: TeammateConfig) -> SpawnResult: ...
    @abstractmethod
    async def send_message(self, agent_id: str, message: str): ...
    @abstractmethod
    async def kill(self, agent_id: str): ...

class SubprocessBackend(SwarmBackend):
    """每个 teammate 是独立的 pyclaude 进程"""
    async def spawn(self, config):
        proc = await asyncio.create_subprocess_exec(
            "pyclaude", "--teammate",
            "--name", config.name,
            "--team", config.team_name,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
        )
        return SpawnResult(agent_id=config.name, process=proc)

class InProcessBackend(SwarmBackend):
    """同进程内运行，通过独立的 QueryEngine 实例"""
    async def spawn(self, config):
        engine = QueryEngine(QueryEngineConfig(
            model=config.model,
            cwd=config.cwd,
        ))
        task = asyncio.create_task(engine.submit_message(config.prompt))
        return SpawnResult(agent_id=config.name, task=task)
```

**Phase 6 交付物：** 完整的多 Agent 系统，支持 worktree 隔离和后台执行。

---

### Phase 7: 技能 & 插件系统 (预计 2 周)

#### 7.1 技能加载

**对应原版：** `src/skills/loadSkillsDir.ts`

```python
# skills/loader.py
class SkillDefinition:
    name: str
    description: str
    when_to_use: str
    content: str  # Markdown 内容（延迟加载）
    source: str   # "user" | "project" | "plugin" | "bundled"

def load_skills() -> list[SkillDefinition]:
    """从多个目录加载技能"""
    skills = []

    # 用户全局技能
    user_dir = Path.home() / ".claude" / "skills"
    skills.extend(load_from_dir(user_dir, "user"))

    # 项目技能
    project_dir = Path.cwd() / ".claude" / "skills"
    skills.extend(load_from_dir(project_dir, "project"))

    return skills

def load_from_dir(dir: Path, source: str) -> list[SkillDefinition]:
    """从目录加载 SKILL.md 文件"""
    skills = []
    for skill_dir in dir.iterdir():
        skill_file = skill_dir / "SKILL.md"
        if skill_file.exists():
            frontmatter, body = parse_frontmatter(skill_file.read_text())
            skills.append(SkillDefinition(
                name=skill_dir.name,
                description=frontmatter.get("description", ""),
                when_to_use=frontmatter.get("when_to_use", ""),
                content=body,
                source=source,
            ))
    return skills
```

#### 7.2 插件系统

**对应原版：** `src/plugins/builtinPlugins.ts`

```python
# plugins/registry.py
class PluginDefinition:
    name: str
    description: str
    skills: list[SkillDefinition]
    mcp_servers: list[McpServerConfig]
    hooks: dict

class PluginRegistry:
    _plugins: dict[str, PluginDefinition] = {}

    def register(self, plugin: PluginDefinition):
        self._plugins[plugin.name] = plugin

    def get_enabled_plugins(self) -> list[PluginDefinition]:
        settings = load_settings()
        return [p for p in self._plugins.values()
                if p.name in settings.get("enabled_plugins", [])]
```

**Phase 7 交付物：** 可扩展的技能和插件系统。

---

### Phase 8: Hook 系统 & 高级功能 (预计 2 周)

#### 8.1 Hook 系统

**对应原版：** `src/utils/hooks.ts`, `src/utils/hooks/` (pre/post 命令钩子)

```python
# hooks/manager.py
class HookType(Enum):
    PRE_TOOL = "pre_tool"       # 工具执行前
    POST_TOOL = "post_tool"     # 工具执行后
    PRE_COMPACT = "pre_compact" # 压缩前
    POST_COMPACT = "post_compact"
    SESSION_START = "session_start"
    WORKTREE_CREATE = "worktree_create"

class HookManager:
    _hooks: dict[HookType, list[Callable]] = defaultdict(list)

    def register(self, hook_type: HookType, handler: Callable):
        self._hooks[hook_type].append(handler)

    async def execute(self, hook_type: HookType, context: dict):
        for handler in self._hooks[hook_type]:
            result = await handler(context)
            if result and result.get("abort"):
                return result
        return None
```

#### 8.2 Token 计算

**对应原版：** `src/utils/tokens.ts`, `src/services/tokenEstimation.ts`

```python
# utils/tokens.py
def estimate_token_count(text: str) -> int:
    """粗略估算 token 数量 (4 字符 ≈ 1 token)"""
    return len(text) // 4

def get_context_window(model: str) -> int:
    windows = {
        "claude-sonnet-4-20250514": 200_000,
        "claude-opus-4-20250514": 200_000,
        "claude-haiku-4-5-20251001": 200_000,
    }
    return windows.get(model, 200_000)
```

#### 8.3 记忆系统 (`utils/claude_md.py`)

**对应原版：** `src/utils/claudemd.ts`

```python
# utils/claude_md.py
def load_claude_md_files() -> str:
    """加载所有层级的 claude.md 记忆文件"""
    contents = []

    # 用户级
    user_md = Path.home() / ".claude" / "CLAUDE.md"
    if user_md.exists():
        contents.append(f"# User Memory\n{user_md.read_text()}")

    # 项目级
    project_md = Path.cwd() / "CLAUDE.md"
    if project_md.exists():
        contents.append(f"# Project Memory\n{project_md.read_text()}")

    # 遍历父目录
    for parent in Path.cwd().parents:
        md = parent / "CLAUDE.md"
        if md.exists() and md != project_md and md != user_md:
            contents.append(f"# {parent.name} Memory\n{md.read_text()}")

    return "\n\n".join(contents)
```

**Phase 8 交付物：** Hook 系统、记忆系统、token 管理。

---

### Phase 9: 会话持久化 & 迁移 (预计 1 周)

#### 9.1 会话存储

```python
# services/session/storage.py
SESSION_DIR = Path.home() / ".claude" / "sessions"

class SessionStorage:
    def __init__(self, session_id: str):
        self.session_dir = SESSION_DIR / session_id
        self.session_dir.mkdir(parents=True, exist_ok=True)

    async def save_transcript(self, messages: list[Message]):
        path = self.session_dir / "transcript.jsonl"
        async with aiofiles.open(path, "a") as f:
            for msg in messages:
                await f.write(msg.model_dump_json() + "\n")

    async def load_transcript(self) -> list[Message]:
        path = self.session_dir / "transcript.jsonl"
        if not path.exists():
            return []
        messages = []
        async with aiofiles.open(path) as f:
            async for line in f:
                messages.append(Message.model_validate_json(line))
        return messages
```

#### 9.2 配置管理

```python
# utils/config.py
from pydantic_settings import BaseSettings

class ClaudeConfig(BaseSettings):
    model: str = "claude-sonnet-4-20250514"
    api_key: str | None = None
    auto_compact: bool = True
    permission_mode: str = "normal"
    theme: str = "default"

    model_config = SettingsConfigDict(
        env_prefix="CLAUDE_",
        json_file=Path.home() / ".claude" / "settings.json",
    )
```

**Phase 9 交付物：** 会话恢复 (--resume)、配置持久化。

---

### Phase 10: 集成测试 & 打磨 (预计 2 周)

#### 10.1 端到端测试

```python
# tests/test_e2e.py
import pytest

@pytest.mark.asyncio
async def test_basic_conversation():
    engine = QueryEngine(config)
    result = await engine.submit_message("What is 2+2?")
    assert "4" in result.text

@pytest.mark.asyncio
async def test_file_operations():
    engine = QueryEngine(config)
    await engine.submit_message("Create a file hello.py with print('hello')")
    assert Path("hello.py").exists()

@pytest.mark.asyncio
async def test_agent_worktree():
    path, branch, head = await create_agent_worktree("test-agent")
    assert Path(path).exists()
    assert not await has_worktree_changes(path, head)
    await remove_agent_worktree(path, branch)
```

#### 10.2 CLI 打磨

```python
# main.py
import click

@click.command()
@click.option("--model", "-m", default=None, help="Model to use")
@click.option("--resume", "-r", is_flag=True, help="Resume last session")
@click.option("--verbose", "-v", is_flag=True)
@click.option("--auto", is_flag=True, help="Auto-approve safe operations")
@click.argument("prompt", required=False)
def main(model, resume, verbose, auto, prompt):
    """Claude Code - Python Edition"""
    config = build_config(model=model, verbose=verbose, auto=auto)

    if resume:
        engine = resume_session(config)
    else:
        engine = QueryEngine(config)

    if prompt:
        asyncio.run(engine.submit_message(prompt))
    else:
        asyncio.run(REPL(engine).run())
```

---

## 关键架构决策

### 1. 异步模型
原版用 Node.js Promise，Python 版全面使用 `asyncio`。所有 IO 操作（API 调用、文件读写、子进程）都是异步的。

### 2. 状态管理
原版用 React Context + Store 模式。Python 版用简单的 dataclass + 观察者模式，不需要 React 的响应式更新。

### 3. UI 层
原版用 Ink（终端 React 渲染器，146个组件）。Python 版用 `rich` 库做彩色输出 + 原生 `input()` 做用户输入，大幅简化。

### 4. 特性门控
原版通过 `bun:bundle` 做编译时死代码消除。Python 版用简单的 `if` 判断 + 环境变量，不需要编译期优化。

### 5. 循环依赖
原版大量使用 lazy require 打破循环依赖。Python 版通过更好的模块划分 + `TYPE_CHECKING` 导入避免循环。

---

## 工作量估算

| Phase | 内容 | 预计时间 | 文件数 |
|-------|------|---------|--------|
| 1 | 基础框架 | 2-3 周 | ~15 |
| 2 | 工具系统 | 3-4 周 | ~20 |
| 3 | 命令 & 上下文 | 2-3 周 | ~20 |
| 4 | 权限系统 | 1-2 周 | ~5 |
| 5 | MCP 集成 | 2-3 周 | ~10 |
| 6 | 多 Agent | 3-4 周 | ~15 |
| 7 | 技能 & 插件 | 2 周 | ~8 |
| 8 | Hook & 高级 | 2 周 | ~10 |
| 9 | 持久化 | 1 周 | ~5 |
| 10 | 测试 & 打磨 | 2 周 | ~15 |
| **总计** | | **20-28 周** | **~123 文件** |

**总代码量预估：** ~15,000 - 20,000 行 Python（原版 TypeScript 约 150,000 行，Python 版因无 UI 框架和编译时门控大幅缩减）

---

## 依赖清单

```toml
[project]
dependencies = [
    # 核心
    "anthropic>=0.40.0",       # Anthropic API SDK
    "mcp>=1.0.0",              # MCP 协议 SDK
    "pydantic>=2.0",           # 数据校验
    "click>=8.0",              # CLI 框架
    "rich>=13.0",              # 终端彩色输出

    # IO
    "aiofiles>=23.0",          # 异步文件操作
    "httpx>=0.25.0",           # HTTP 客户端
    "markdownify>=0.12.0",     # HTML 转 Markdown

    # 工具
    "nbformat>=5.0",           # Jupyter Notebook
    "pyyaml>=6.0",             # YAML 解析（frontmatter）
    "python-frontmatter>=1.0", # Markdown frontmatter
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "mypy>=1.8",
    "ruff>=0.3",
]
```

---

## 快速启动指南

从 Phase 1 开始，按以下顺序创建文件：

1. `pyproject.toml` → 项目配置
2. `src/pyclaude/types/message.py` → 消息类型
3. `src/pyclaude/tool.py` → 工具抽象
4. `src/pyclaude/state.py` → 状态管理
5. `src/pyclaude/services/api/client.py` → API 客户端
6. `src/pyclaude/query.py` → API 调用
7. `src/pyclaude/query_engine.py` → 查询引擎
8. `src/pyclaude/cli/repl.py` → REPL 界面
9. `src/pyclaude/main.py` → 入口

完成这 9 个文件后，你就有了一个能对话的最小可用版本。然后按 Phase 顺序逐步添加功能。
