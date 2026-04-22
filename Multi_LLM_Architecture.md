# 多 LLM 适配层架构设计

> ⚠️ **状态：历史档案（已被取代）**
>
> 此文件是 pyclaude 项目 v1 的**多 LLM 架构独立设计文档**（2026-04-19）。
> 核心内容已被以下文档吸收并简化：
>
> - [`MVP_Plan.md`](MVP_Plan.md) — 统一的 v2 实施计划
> - [`pyclaude/docs/decisions/0005-provider-abstraction.md`](pyclaude/docs/decisions/0005-provider-abstraction.md) — Provider 抽象决策
> - [`pyclaude/docs/decisions/0004-model-strategy.md`](pyclaude/docs/decisions/0004-model-strategy.md) — 模型策略（DeepSeek 主力）
>
> 主要变化：v1 计划为每家厂商做独立 Provider（`BaiduProvider` / `ZhipuProvider` 等），
> 实施时发现国产模型几乎全部提供 OpenAI 兼容端点，最终简化为**两个 Provider 实现**
> （`AnthropicProvider` + `OpenAICompatProvider`）就覆盖全部。
>
> 保留此文件用于：
> - **对照参考**（看"抽象泛滥 → 够用就好"的反思过程）
> - 里面关于**消息格式/工具调用/流式响应**三个层面差异的分析仍然有参考价值
>
> **当前权威架构见 [`MVP_Plan.md`](MVP_Plan.md) 和 [`pyclaude/docs/decisions/`](pyclaude/docs/decisions/)。**

---

## 核心挑战

Claude Code 原版深度绑定 Anthropic API，具体体现在三个层面：

1. **消息格式** — Anthropic 的 `messages` API 有独特的结构（user/assistant 交替、content blocks、tool_use/tool_result 格式）
2. **工具调用协议** — Claude 的 tool use 返回格式与 OpenAI function calling、国产模型各不相同
3. **流式响应** — 每家的 SSE 事件格式不同

Python 重写版需要一个**统一抽象层**，屏蔽这些差异。

---

## 架构设计

```
用户输入
  │
  ▼
QueryEngine (统一接口)
  │
  ▼
LLMProvider (抽象层)          ◄── 这是新增的关键层
  │
  ├── AnthropicProvider       ── Claude 系列
  ├── OpenAICompatProvider    ── GPT / 通义千问 / DeepSeek / Moonshot / 零一万物
  ├── LocalProvider           ── Ollama / vLLM / llama.cpp
  ├── BaiduProvider           ── 文心一言
  ├── ZhipuProvider           ── 智谱 GLM
  └── CustomProvider          ── 用户自定义
```

---

## 统一接口定义

```python
# src/pyclaude/providers/base.py

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncIterator, Any

# ─── 统一消息格式 ───

@dataclass
class ToolParameter:
    name: str
    type: str
    description: str
    required: bool = False
    enum: list[str] | None = None

@dataclass
class ToolSchema:
    """统一的工具定义，与具体 LLM 无关"""
    name: str
    description: str
    parameters: list[ToolParameter]
    
    def to_json_schema(self) -> dict:
        """转为 JSON Schema（大多数 LLM 都用这个格式）"""
        properties = {}
        required = []
        for p in self.parameters:
            properties[p.name] = {"type": p.type, "description": p.description}
            if p.enum:
                properties[p.name]["enum"] = p.enum
            if p.required:
                required.append(p.name)
        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }

@dataclass
class UnifiedMessage:
    """统一消息格式 — 所有 Provider 都转换为这个格式"""
    role: str  # "user" | "assistant" | "system" | "tool"
    content: str | None = None
    tool_calls: list["ToolCall"] | None = None
    tool_call_id: str | None = None  # 当 role="tool" 时
    name: str | None = None  # 工具名称

@dataclass
class ToolCall:
    """统一的工具调用"""
    id: str
    name: str
    arguments: dict[str, Any]

@dataclass
class StreamChunk:
    """统一的流式响应块"""
    type: str  # "text" | "tool_use_start" | "tool_use_delta" | "tool_use_end" | "done" | "error"
    text: str | None = None
    tool_call: ToolCall | None = None
    usage: "TokenUsage | None" = None

@dataclass 
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0

@dataclass
class ModelCapabilities:
    """模型能力声明"""
    supports_tool_use: bool = False
    supports_streaming: bool = True
    supports_system_prompt: bool = True
    supports_vision: bool = False
    supports_thinking: bool = False  # Claude 的 extended thinking
    max_context_window: int = 128_000
    max_output_tokens: int = 4_096

# ─── Provider 抽象基类 ───

class LLMProvider(ABC):
    """所有 LLM 提供商的抽象基类"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """提供商名称，如 'anthropic', 'openai', 'deepseek'"""
        ...
    
    @abstractmethod
    def get_capabilities(self, model: str) -> ModelCapabilities:
        """返回指定模型的能力"""
        ...
    
    @abstractmethod
    async def stream_message(
        self,
        messages: list[UnifiedMessage],
        model: str,
        tools: list[ToolSchema] | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        **kwargs,
    ) -> AsyncIterator[StreamChunk]:
        """流式生成回复 — 所有 Provider 必须实现"""
        ...
    
    async def complete_message(
        self,
        messages: list[UnifiedMessage],
        model: str,
        tools: list[ToolSchema] | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        **kwargs,
    ) -> tuple[UnifiedMessage, TokenUsage]:
        """非流式生成 — 默认实现基于 stream_message 拼接"""
        chunks = []
        usage = TokenUsage()
        async for chunk in self.stream_message(
            messages, model, tools, system, max_tokens, **kwargs
        ):
            if chunk.type == "text":
                chunks.append(chunk.text)
            if chunk.usage:
                usage = chunk.usage
        
        return UnifiedMessage(
            role="assistant",
            content="".join(c for c in chunks if c),
        ), usage
    
    def validate_model(self, model: str) -> bool:
        """检查模型名是否合法"""
        return model in self.list_models()
    
    @abstractmethod
    def list_models(self) -> list[str]:
        """列出支持的模型"""
        ...
```

---

## 各 Provider 实现

### 1. Anthropic Provider

```python
# src/pyclaude/providers/anthropic_provider.py

import anthropic
from .base import LLMProvider, StreamChunk, UnifiedMessage, ToolSchema, ModelCapabilities, ToolCall, TokenUsage

class AnthropicProvider(LLMProvider):
    """Claude 系列模型"""
    
    name = "anthropic"
    
    MODELS = {
        "claude-opus-4-20250514":   ModelCapabilities(supports_tool_use=True, supports_vision=True, supports_thinking=True, max_context_window=200_000, max_output_tokens=16_384),
        "claude-sonnet-4-20250514": ModelCapabilities(supports_tool_use=True, supports_vision=True, supports_thinking=True, max_context_window=200_000, max_output_tokens=16_384),
        "claude-haiku-4-5-20251001": ModelCapabilities(supports_tool_use=True, supports_vision=True, max_context_window=200_000, max_output_tokens=8_192),
    }
    # 别名映射
    ALIASES = {"opus": "claude-opus-4-20250514", "sonnet": "claude-sonnet-4-20250514", "haiku": "claude-haiku-4-5-20251001"}
    
    def __init__(self, api_key: str | None = None):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
    
    def get_capabilities(self, model: str) -> ModelCapabilities:
        model = self.ALIASES.get(model, model)
        return self.MODELS.get(model, ModelCapabilities(supports_tool_use=True))
    
    def list_models(self) -> list[str]:
        return list(self.MODELS.keys()) + list(self.ALIASES.keys())
    
    async def stream_message(self, messages, model, tools=None, system=None, max_tokens=4096, **kwargs):
        model = self.ALIASES.get(model, model)
        
        # 转换为 Anthropic 格式
        api_messages = [self._to_anthropic_message(m) for m in messages]
        api_tools = [self._to_anthropic_tool(t) for t in (tools or [])]
        
        params = {
            "model": model,
            "messages": api_messages,
            "max_tokens": max_tokens,
        }
        if system:
            params["system"] = system
        if api_tools:
            params["tools"] = api_tools
        
        async with self.client.messages.stream(**params) as stream:
            async for event in stream:
                yield self._convert_event(event)
    
    def _to_anthropic_message(self, msg: UnifiedMessage) -> dict:
        """UnifiedMessage → Anthropic 格式"""
        if msg.role == "tool":
            return {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": msg.tool_call_id, "content": msg.content}],
            }
        if msg.tool_calls:
            return {
                "role": "assistant",
                "content": [
                    *([ {"type": "text", "text": msg.content} ] if msg.content else []),
                    *[{"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments} for tc in msg.tool_calls],
                ],
            }
        return {"role": msg.role, "content": msg.content}
    
    def _to_anthropic_tool(self, tool: ToolSchema) -> dict:
        return {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.to_json_schema(),
        }
```

### 2. OpenAI 兼容 Provider（覆盖大量国产模型）

这是最重要的一个 Provider，因为**绝大多数国产模型都兼容 OpenAI API 格式**。

```python
# src/pyclaude/providers/openai_compat.py

from openai import AsyncOpenAI
from .base import LLMProvider, StreamChunk, UnifiedMessage, ToolSchema, ModelCapabilities, ToolCall

class OpenAICompatProvider(LLMProvider):
    """
    兼容 OpenAI API 格式的模型
    
    覆盖范围：
    - OpenAI: GPT-4o, GPT-4-turbo, o1, o3
    - 阿里通义千问: qwen-max, qwen-plus, qwen-turbo (base_url: https://dashscope.aliyuncs.com/compatible-mode/v1)
    - DeepSeek: deepseek-chat, deepseek-coder (base_url: https://api.deepseek.com)
    - Moonshot (月之暗面): moonshot-v1-8k/32k/128k (base_url: https://api.moonshot.cn/v1)
    - 零一万物: yi-large, yi-medium (base_url: https://api.lingyiwanwu.com/v1)
    - MiniMax: abab6.5s-chat (base_url: https://api.minimax.chat/v1)
    - Groq: llama-3.3-70b, mixtral-8x7b (base_url: https://api.groq.com/openai/v1)
    - Together AI: 各种开源模型 (base_url: https://api.together.xyz/v1)
    - SiliconFlow (硅基流动): 各种开源模型 (base_url: https://api.siliconflow.cn/v1)
    """
    
    def __init__(
        self,
        provider_name: str = "openai",
        api_key: str | None = None,
        base_url: str | None = None,
        models: dict[str, ModelCapabilities] | None = None,
    ):
        self._name = provider_name
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self._models = models or {}
    
    @property
    def name(self) -> str:
        return self._name
    
    def get_capabilities(self, model: str) -> ModelCapabilities:
        return self._models.get(model, ModelCapabilities(
            supports_tool_use=True, supports_streaming=True,
            max_context_window=128_000, max_output_tokens=4_096,
        ))
    
    def list_models(self) -> list[str]:
        return list(self._models.keys())
    
    async def stream_message(self, messages, model, tools=None, system=None, max_tokens=4096, **kwargs):
        # 转换消息格式
        api_messages = []
        if system:
            api_messages.append({"role": "system", "content": system})
        for msg in messages:
            api_messages.append(self._to_openai_message(msg))
        
        # 转换工具格式
        api_tools = [self._to_openai_tool(t) for t in (tools or [])] or None
        
        stream = await self.client.chat.completions.create(
            model=model,
            messages=api_messages,
            tools=api_tools,
            max_tokens=max_tokens,
            stream=True,
        )
        
        current_tool_call = None
        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue
            
            # 文本内容
            if delta.content:
                yield StreamChunk(type="text", text=delta.content)
            
            # 工具调用
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    if tc.function and tc.function.name:
                        # 新工具调用开始
                        current_tool_call = {"id": tc.id, "name": tc.function.name, "args": ""}
                        yield StreamChunk(type="tool_use_start", tool_call=ToolCall(
                            id=tc.id, name=tc.function.name, arguments={}
                        ))
                    if tc.function and tc.function.arguments:
                        current_tool_call["args"] += tc.function.arguments
            
            # 结束
            if chunk.choices[0].finish_reason:
                if current_tool_call:
                    import json
                    args = json.loads(current_tool_call["args"]) if current_tool_call["args"] else {}
                    yield StreamChunk(type="tool_use_end", tool_call=ToolCall(
                        id=current_tool_call["id"],
                        name=current_tool_call["name"],
                        arguments=args,
                    ))
                yield StreamChunk(
                    type="done",
                    usage=TokenUsage(
                        input_tokens=chunk.usage.prompt_tokens if chunk.usage else 0,
                        output_tokens=chunk.usage.completion_tokens if chunk.usage else 0,
                    ) if chunk.usage else None,
                )
    
    def _to_openai_message(self, msg: UnifiedMessage) -> dict:
        if msg.role == "tool":
            return {"role": "tool", "tool_call_id": msg.tool_call_id, "content": msg.content or ""}
        if msg.tool_calls:
            return {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": json.dumps(tc.arguments, ensure_ascii=False)}}
                    for tc in msg.tool_calls
                ],
            }
        return {"role": msg.role, "content": msg.content or ""}
    
    def _to_openai_tool(self, tool: ToolSchema) -> dict:
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.to_json_schema(),
            },
        }
```

### 3. 本地模型 Provider (Ollama)

```python
# src/pyclaude/providers/ollama_provider.py

import httpx
import json
from .base import LLMProvider, StreamChunk, UnifiedMessage, ToolSchema, ModelCapabilities

class OllamaProvider(LLMProvider):
    """
    Ollama 本地模型
    
    支持: Llama 3, Qwen 2.5, DeepSeek-V3, Gemma, Mistral, CodeLlama 等
    
    前提: 本地运行 ollama serve (默认 http://localhost:11434)
    """
    
    name = "ollama"
    
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip("/")
        self.http = httpx.AsyncClient(base_url=self.base_url, timeout=300)
    
    def get_capabilities(self, model: str) -> ModelCapabilities:
        # Ollama 模型的 tool use 支持有限，大部分只支持文本
        tool_capable = any(k in model for k in ["qwen2.5", "llama3.1", "mistral", "deepseek"])
        return ModelCapabilities(
            supports_tool_use=tool_capable,
            supports_streaming=True,
            supports_system_prompt=True,
            max_context_window=32_768,  # 因模型而异
            max_output_tokens=4_096,
        )
    
    def list_models(self) -> list[str]:
        """从 Ollama 服务获取已下载的模型列表"""
        import httpx
        try:
            resp = httpx.get(f"{self.base_url}/api/tags")
            return [m["name"] for m in resp.json().get("models", [])]
        except Exception:
            return []
    
    async def stream_message(self, messages, model, tools=None, system=None, max_tokens=4096, **kwargs):
        api_messages = []
        if system:
            api_messages.append({"role": "system", "content": system})
        for msg in messages:
            api_messages.append({"role": msg.role, "content": msg.content or ""})
        
        payload = {
            "model": model,
            "messages": api_messages,
            "stream": True,
            "options": {"num_predict": max_tokens},
        }
        
        # Ollama 支持 tool calling (部分模型)
        if tools and self.get_capabilities(model).supports_tool_use:
            payload["tools"] = [
                {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.to_json_schema()}}
                for t in tools
            ]
        
        async with self.http.stream("POST", "/api/chat", json=payload) as resp:
            async for line in resp.aiter_lines():
                if not line:
                    continue
                data = json.loads(line)
                
                if data.get("done"):
                    yield StreamChunk(type="done", usage=TokenUsage(
                        input_tokens=data.get("prompt_eval_count", 0),
                        output_tokens=data.get("eval_count", 0),
                    ))
                    break
                
                msg = data.get("message", {})
                if msg.get("content"):
                    yield StreamChunk(type="text", text=msg["content"])
                
                if msg.get("tool_calls"):
                    for tc in msg["tool_calls"]:
                        yield StreamChunk(type="tool_use_end", tool_call=ToolCall(
                            id=f"call_{uuid4().hex[:8]}",
                            name=tc["function"]["name"],
                            arguments=tc["function"]["arguments"],
                        ))
```

### 4. 百度文心一言 Provider

```python
# src/pyclaude/providers/baidu_provider.py

class BaiduProvider(LLMProvider):
    """
    百度文心一言 (ERNIE Bot)
    
    模型: ernie-4.0-8k, ernie-3.5-8k, ernie-speed-128k
    API 格式独特，不兼容 OpenAI，需要单独适配
    
    认证: 需要 API Key + Secret Key → 获取 access_token
    """
    
    name = "baidu"
    
    MODEL_ENDPOINTS = {
        "ernie-4.0-8k":     "/chat/completions_pro",
        "ernie-3.5-8k":     "/chat/completions",
        "ernie-speed-128k": "/chat/ernie-speed-128k",
    }
    
    def __init__(self, api_key: str, secret_key: str):
        self.api_key = api_key
        self.secret_key = secret_key
        self._access_token: str | None = None
    
    async def _get_access_token(self) -> str:
        if self._access_token:
            return self._access_token
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://aip.baidubce.com/oauth/2.0/token",
                params={
                    "grant_type": "client_credentials",
                    "client_id": self.api_key,
                    "client_secret": self.secret_key,
                },
            )
            self._access_token = resp.json()["access_token"]
            return self._access_token
    
    async def stream_message(self, messages, model, tools=None, system=None, max_tokens=4096, **kwargs):
        token = await self._get_access_token()
        endpoint = self.MODEL_ENDPOINTS.get(model, "/chat/completions")
        url = f"https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop{endpoint}"
        
        api_messages = []
        if system:
            # 文心用 system 字段而不是 system message
            pass
        for msg in messages:
            api_messages.append({"role": msg.role, "content": msg.content})
        
        payload = {"messages": api_messages, "stream": True}
        if system:
            payload["system"] = system
        if tools:
            payload["functions"] = [
                {"name": t.name, "description": t.description, "parameters": t.to_json_schema()}
                for t in tools
            ]
        
        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, params={"access_token": token}, json=payload) as resp:
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = json.loads(line[6:])
                    if data.get("result"):
                        yield StreamChunk(type="text", text=data["result"])
                    if data.get("is_end"):
                        yield StreamChunk(type="done", usage=TokenUsage(
                            input_tokens=data.get("usage", {}).get("prompt_tokens", 0),
                            output_tokens=data.get("usage", {}).get("completion_tokens", 0),
                        ))
```

### 5. 智谱 GLM Provider

```python
# src/pyclaude/providers/zhipu_provider.py

class ZhipuProvider(LLMProvider):
    """
    智谱 AI (GLM 系列)
    
    模型: glm-4-plus, glm-4-flash, glm-4-long
    API 兼容 OpenAI 格式，但认证方式不同 (JWT token)
    
    实际上可以直接用 OpenAICompatProvider + base_url 搞定，
    但 JWT 签名认证需要特殊处理
    """
    
    name = "zhipu"
    
    def __init__(self, api_key: str):
        # 智谱的 api_key 格式: "{id}.{secret}"
        # 需要生成 JWT token
        self.api_key = api_key
        import zhipuai
        self.client = zhipuai.ZhipuAI(api_key=api_key)
    
    # ... 实现类似 OpenAI 格式，但用 zhipuai SDK
```

---

## Provider 注册表 & 工厂

```python
# src/pyclaude/providers/registry.py

from .base import LLMProvider, ModelCapabilities
from .anthropic_provider import AnthropicProvider
from .openai_compat import OpenAICompatProvider
from .ollama_provider import OllamaProvider

# 预定义的 Provider 配置
PROVIDER_PRESETS = {
    # ─── 国际 ───
    "anthropic": {
        "class": AnthropicProvider,
        "env_key": "ANTHROPIC_API_KEY",
    },
    "openai": {
        "class": OpenAICompatProvider,
        "env_key": "OPENAI_API_KEY",
        "base_url": "https://api.openai.com/v1",
        "models": {
            "gpt-4o": ModelCapabilities(supports_tool_use=True, supports_vision=True, max_context_window=128_000),
            "gpt-4-turbo": ModelCapabilities(supports_tool_use=True, supports_vision=True, max_context_window=128_000),
            "o3-mini": ModelCapabilities(supports_tool_use=True, max_context_window=200_000),
        },
    },
    
    # ─── 国产云端 ───
    "deepseek": {
        "class": OpenAICompatProvider,
        "env_key": "DEEPSEEK_API_KEY",
        "base_url": "https://api.deepseek.com",
        "models": {
            "deepseek-chat": ModelCapabilities(supports_tool_use=True, max_context_window=64_000, max_output_tokens=8_192),
            "deepseek-coder": ModelCapabilities(supports_tool_use=True, max_context_window=64_000, max_output_tokens=8_192),
            "deepseek-reasoner": ModelCapabilities(supports_tool_use=False, supports_thinking=True, max_context_window=64_000),
        },
    },
    "qwen": {
        "class": OpenAICompatProvider,
        "env_key": "DASHSCOPE_API_KEY",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": {
            "qwen-max": ModelCapabilities(supports_tool_use=True, supports_vision=True, max_context_window=32_000),
            "qwen-plus": ModelCapabilities(supports_tool_use=True, max_context_window=131_072),
            "qwen-turbo": ModelCapabilities(supports_tool_use=True, max_context_window=131_072),
            "qwen-long": ModelCapabilities(supports_tool_use=True, max_context_window=10_000_000),
            "qwen2.5-coder-32b-instruct": ModelCapabilities(supports_tool_use=True, max_context_window=32_768),
        },
    },
    "moonshot": {
        "class": OpenAICompatProvider,
        "env_key": "MOONSHOT_API_KEY",
        "base_url": "https://api.moonshot.cn/v1",
        "models": {
            "moonshot-v1-8k": ModelCapabilities(supports_tool_use=True, max_context_window=8_000),
            "moonshot-v1-32k": ModelCapabilities(supports_tool_use=True, max_context_window=32_000),
            "moonshot-v1-128k": ModelCapabilities(supports_tool_use=True, max_context_window=128_000),
        },
    },
    "yi": {
        "class": OpenAICompatProvider,
        "env_key": "YI_API_KEY",
        "base_url": "https://api.lingyiwanwu.com/v1",
        "models": {
            "yi-large": ModelCapabilities(supports_tool_use=True, max_context_window=32_768),
            "yi-medium": ModelCapabilities(supports_tool_use=True, max_context_window=16_384),
            "yi-large-turbo": ModelCapabilities(supports_tool_use=True, max_context_window=16_384),
        },
    },
    "minimax": {
        "class": OpenAICompatProvider,
        "env_key": "MINIMAX_API_KEY",
        "base_url": "https://api.minimax.chat/v1",
        "models": {
            "abab6.5s-chat": ModelCapabilities(supports_tool_use=True, max_context_window=245_760),
        },
    },
    "siliconflow": {
        "class": OpenAICompatProvider,
        "env_key": "SILICONFLOW_API_KEY",
        "base_url": "https://api.siliconflow.cn/v1",
        "models": {
            "deepseek-ai/DeepSeek-V3": ModelCapabilities(supports_tool_use=True, max_context_window=64_000),
            "Qwen/Qwen2.5-72B-Instruct": ModelCapabilities(supports_tool_use=True, max_context_window=32_768),
            "meta-llama/Llama-3.3-70B-Instruct": ModelCapabilities(supports_tool_use=True, max_context_window=128_000),
        },
    },
    
    # ─── 本地 ───
    "ollama": {
        "class": OllamaProvider,
        "base_url": "http://localhost:11434",
    },
    "vllm": {
        "class": OpenAICompatProvider,
        "base_url": "http://localhost:8000/v1",
        "env_key": None,  # vLLM 通常不需要 API key
    },
    "lmstudio": {
        "class": OpenAICompatProvider,
        "base_url": "http://localhost:1234/v1",
        "env_key": None,
    },
}


class ProviderRegistry:
    """Provider 注册表"""
    
    def __init__(self):
        self._providers: dict[str, LLMProvider] = {}
    
    def get_or_create(self, provider_name: str, **kwargs) -> LLMProvider:
        """获取或创建 Provider 实例"""
        if provider_name in self._providers:
            return self._providers[provider_name]
        
        preset = PROVIDER_PRESETS.get(provider_name)
        if not preset:
            raise ValueError(f"Unknown provider: {provider_name}. Available: {list(PROVIDER_PRESETS.keys())}")
        
        # 从环境变量获取 API key
        import os
        api_key = kwargs.get("api_key") or (os.environ.get(preset["env_key"]) if preset.get("env_key") else None)
        
        cls = preset["class"]
        if cls == OpenAICompatProvider:
            provider = cls(
                provider_name=provider_name,
                api_key=api_key,
                base_url=kwargs.get("base_url", preset.get("base_url")),
                models=preset.get("models"),
            )
        elif cls == OllamaProvider:
            provider = cls(base_url=kwargs.get("base_url", preset.get("base_url")))
        elif cls == AnthropicProvider:
            provider = cls(api_key=api_key)
        else:
            provider = cls(api_key=api_key, **kwargs)
        
        self._providers[provider_name] = provider
        return provider
    
    def resolve_model(self, model_string: str) -> tuple[LLMProvider, str]:
        """
        解析 'provider:model' 格式的模型字符串
        
        例子:
          'anthropic:sonnet'     → (AnthropicProvider, 'claude-sonnet-4-20250514')
          'deepseek:deepseek-chat' → (OpenAICompatProvider, 'deepseek-chat')
          'ollama:qwen2.5:14b'  → (OllamaProvider, 'qwen2.5:14b')
          'qwen:qwen-max'       → (OpenAICompatProvider, 'qwen-max')
          'sonnet'              → (AnthropicProvider, 'claude-sonnet-4-20250514') # 默认
        """
        if ":" in model_string:
            parts = model_string.split(":", 1)
            provider_name = parts[0]
            model_name = parts[1]
        else:
            # 默认: 尝试从模型名推断 provider
            provider_name, model_name = self._infer_provider(model_string)
        
        provider = self.get_or_create(provider_name)
        return provider, model_name
    
    def _infer_provider(self, model: str) -> tuple[str, str]:
        """从模型名推断 provider"""
        if model.startswith("claude") or model in ("opus", "sonnet", "haiku"):
            return "anthropic", model
        if model.startswith("gpt") or model.startswith("o1") or model.startswith("o3"):
            return "openai", model
        if model.startswith("deepseek"):
            return "deepseek", model
        if model.startswith("qwen"):
            return "qwen", model
        if model.startswith("moonshot"):
            return "moonshot", model
        if model.startswith("yi-"):
            return "yi", model
        if model.startswith("glm"):
            return "zhipu", model
        # 默认 anthropic
        return "anthropic", model


# 全局单例
registry = ProviderRegistry()
```

---

## 配置文件示例

```yaml
# ~/.pyclaude/config.yaml

# 默认模型 (格式: provider:model)
default_model: "anthropic:sonnet"

# Provider 配置
providers:
  anthropic:
    api_key: "sk-ant-..."  # 或设置 ANTHROPIC_API_KEY 环境变量
  
  deepseek:
    api_key: "sk-..."      # 或设置 DEEPSEEK_API_KEY
  
  qwen:
    api_key: "sk-..."      # 或设置 DASHSCOPE_API_KEY
  
  ollama:
    base_url: "http://localhost:11434"
  
  # 自定义 OpenAI 兼容服务
  my-company:
    type: "openai_compat"
    base_url: "https://llm.mycompany.com/v1"
    api_key: "internal-key"
    models:
      internal-model-v2:
        context_window: 32000
        supports_tool_use: true
```

---

## CLI 使用方式

```bash
# 默认使用 Anthropic Claude
pyclaude "帮我重构这个函数"

# 指定模型
pyclaude -m deepseek:deepseek-chat "分析这段代码"
pyclaude -m qwen:qwen-max "写一个排序算法"
pyclaude -m ollama:qwen2.5:14b "本地运行，读取这个文件"
pyclaude -m openai:gpt-4o "用 GPT-4o 帮我 review"

# 交互模式中切换
> /model deepseek:deepseek-chat
Switched to DeepSeek deepseek-chat

> /model ollama:llama3.1:8b
Switched to Ollama llama3.1:8b (local)

# 列出可用模型
> /models
Anthropic:  opus, sonnet, haiku
DeepSeek:   deepseek-chat, deepseek-coder, deepseek-reasoner
Qwen:       qwen-max, qwen-plus, qwen-turbo, qwen-long
Ollama:     qwen2.5:14b, llama3.1:8b (local)
Moonshot:   moonshot-v1-128k
```

---

## 需要特别处理的差异

### 1. 工具调用能力差异

不是所有模型都支持 tool use，需要降级处理：

```python
# 在 QueryEngine 中
async def _query_api(self, system_prompt):
    capabilities = self.provider.get_capabilities(self.model)
    
    if capabilities.supports_tool_use:
        # 正常走工具调用
        tools = self._get_tool_schemas()
    else:
        # 降级: 在 system prompt 中描述工具，让模型用文本输出工具调用
        tools = None
        system_prompt += self._build_tool_prompt_fallback()
    
    async for chunk in self.provider.stream_message(...):
        if not capabilities.supports_tool_use:
            # 从文本中解析工具调用 (XML 或 JSON 格式)
            yield self._parse_tool_calls_from_text(chunk)
        else:
            yield chunk
```

### 2. System Prompt 差异

有些模型不支持 system message：

```python
if not capabilities.supports_system_prompt:
    # 将 system prompt 合并到第一条 user message
    messages[0].content = f"[System Instructions]\n{system}\n\n{messages[0].content}"
```

### 3. 上下文窗口差异

不同模型窗口大小差异巨大，影响自动压缩阈值：

```python
def get_auto_compact_threshold(self) -> int:
    window = self.provider.get_capabilities(self.model).max_context_window
    return int(window * 0.8)  # 80% 触发压缩
```

### 4. Thinking/推理模型

DeepSeek-R1 和 Claude 的 extended thinking 需要特殊处理：

```python
if capabilities.supports_thinking:
    # 额外传入 thinking 配置
    kwargs["thinking"] = {"type": "enabled", "budget_tokens": 10000}
```

---

## 修改后的项目结构

在原有计划基础上，新增 `providers/` 目录：

```
src/pyclaude/
├── providers/              # ⭐ 新增：多 LLM 适配层
│   ├── __init__.py
│   ├── base.py             # 抽象基类 + 统一类型
│   ├── registry.py         # Provider 注册表 + 工厂
│   ├── anthropic_provider.py
│   ├── openai_compat.py    # 覆盖 OpenAI + 大量国产模型
│   ├── ollama_provider.py  # 本地模型
│   ├── baidu_provider.py   # 文心一言
│   ├── zhipu_provider.py   # 智谱 GLM (可选)
│   └── fallback.py         # 不支持 tool use 时的文本降级
│
├── query_engine.py          # 修改: 使用 LLMProvider 而非直接调 Anthropic SDK
├── query.py                 # 修改: 通过 Provider 发请求
└── ...
```

新增依赖：

```toml
dependencies = [
    "anthropic>=0.40.0",
    "openai>=1.30.0",       # ⭐ 新增: OpenAI 兼容层
    "httpx>=0.25.0",         # 用于 Ollama 和自定义 API
    "pyyaml>=6.0",           # 配置文件
    # ... 其他不变
]
```
