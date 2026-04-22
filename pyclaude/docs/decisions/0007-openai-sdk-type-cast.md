# 0007 — 绕过 OpenAI SDK 的严格类型 overload

**状态**: 已采纳
**日期**: 2026-04-22

## 上下文

官方 OpenAI Python SDK（`openai` ≥ 1.x）把 `chat.completions.create` 的
`model` 和 `messages` 都钉在了闭合的 `Literal` 联合类型上：

```python
model: str | Literal['gpt-5.4', 'gpt-5.4-mini', ..., 'gpt-4o', ...]
messages: Iterable[
    ChatCompletionDeveloperMessageParam
    | ChatCompletionUserMessageParam
    | ...
]
```

这对**只用 OpenAI** 的应用来说是合适的。但 pyclaude 刻意用同一个 SDK
连接**非 OpenAI 的 OpenAI 兼容端点**（DeepSeek、Qwen、Moonshot、GLM、
Yi、Ollama），这些模型名本来就不在那个 Literal 集合里。

在严格 `mypy` 下这次调用会报错：

```
error: No overload variant of "create" of "AsyncCompletions" matches
argument types "str", "list[dict[Any, Any]]", ...  [call-overload]
```

## 决策

在**唯一的 SDK 调用点**用 `cast(Any, ...)` 显式绕过严格类型，并配注释
说明意图：

```python
# The OpenAI SDK's typed overloads pin `model` to a closed Literal set of
# OpenAI model ids, which we deliberately bypass to support
# DeepSeek/Qwen/etc. Cast past the strict types.
stream = await self._client.chat.completions.create(
    model=cast(Any, model),
    messages=cast(Any, oai_messages),
    max_tokens=max_tokens,
    temperature=temperature,
    stream=True,
    stream_options={"include_usage": True},
)
```

## 后果

### 正面
- `mypy` 在其他地方仍保持严格——这是一个**局部外科手术**
- 意图在调用点可见，不是藏在配置里
- 运行时行为 100% 正确：OpenAI 兼容端点接受任意 model 字符串和普通 `dict` 消息

### 负面
- 失去这两个参数上的类型检查（可接受：它们来自我们自己的
  `_to_openai_messages()` helper，内部已经规范化过）

## 已拒绝的替代方案

### A. 全局在 mypy 配置里关掉 `call-overload`
会隐藏代码库**其他地方**真实的 overload 错误。太宽。

### B. 用 `# type: ignore[call-overload]` 注释
对 `model` 参数有用，但不解决 `messages` 参数的 TypedDict 不匹配问题。
一次调用要加好几个 `ignore` 注释。`cast(Any, ...)` 更干净。

### C. 构造真正的 `ChatCompletion*MessageParam` TypedDict
让调用点变得嘈杂，只是为了满足**类型层面**的关切。我们内部的 helper
已经保证字段名正确，而 TypedDict 在 runtime 也不做验证。

### D. 不用 OpenAI SDK，直接用 `httpx` 调 REST
失去 SDK 的重试、SSE 解析、错误分类、流式 helper——得不偿失。

## 重新评估的触发条件

- OpenAI SDK 发布 OpenAI 兼容用途的宽松 overload（例如 `create_compat()`
  变体）→ 改用那个
- 我们不再用 OpenAI SDK（例如切到自己的 `httpx` 包装）→ 移除 cast

## 相关

- [0005](0005-provider-abstraction.md) — 为什么我们对非 OpenAI 厂商也用 OpenAI SDK
- [`src/pyclaude/providers/openai_compat.py`](../../src/pyclaude/providers/openai_compat.py)
  （搜索 `cast(Any, model)`）
