# Lessons Learned

> 开发过程中踩到的坑、悟到的点。时间倒序（新的在上）。
>
> **使用方法**：写代码时随手记，不用纠结格式。Phase 结束时挑出"跨项目可迁移"的
> 经验沉淀到 KB（`/Users/heweigang/Downloads/AI每日速递/knowledge-base/`），
> 然后从这里清理掉。

---

## Phase 1（2026-04-22）

### 教训 1: OpenAI SDK 的类型 overload 对多厂商不友好

**现象**：`openai.AsyncOpenAI().chat.completions.create()` 把 `model` 钉成
Literal 集合，非 OpenAI 模型名通不过 mypy。

**根因**：SDK 的类型系统是给"只用 OpenAI 的人"设计的，没考虑 OpenAI 兼容层场景。

**解法**：见 [ADR 0007](decisions/0007-openai-sdk-type-cast.md)，`cast(Any, ...)` 绕过。

**沉淀到 KB？**：部分——"使用 OpenAI 兼容层接非 OpenAI 厂商"本身是个可迁移的
模式，属于 multi-LLM provider abstraction 的一部分，已记在 KB 的
`agent-harness-coding.md` 中。

---

### 教训 2: `input()` 和 asyncio 流式输出天生打架

**现象**：初版打算用 `input()` 做 REPL，写到流式输出时发现两边会互相卡。

**根因**：`input()` 是阻塞同步，它和 async 流式共享 stdin/stdout 会出现
"输出到一半被 input 的 readline 吃掉"的现象。

**解法**：见 [ADR 0006](decisions/0006-prompt-toolkit-over-input.md)，改用
`prompt_toolkit` + `patch_stdout()`。

**副作用**：以后 Phase 2 做权限询问（"Allow Bash? [y/n]"）完全免费，因为
`prompt_toolkit` 的 PromptSession 就是为这种场景设计的。

---

### 教训 3: 错误处理用 chunk 而非异常

**现象**：第一版 `AnthropicProvider.stream()` 里 SDK 抛异常直接 propagate，
结果 REPL 吃到 `anthropic.APIError` 就崩了，用户看到 Python traceback。

**根因**：流式 API 的设计哲学应该是"所有信号都通过 chunk 流出来"，异常
只应该用于**真正意外**的情况（比如编程错误）。网络错误、API 错误应当是
预期的 chunk。

**解法**：provider 内部捕获所有 SDK 异常，转成 `StreamChunk(type="error")`
yield 出去。上层 REPL 看到 error chunk 就显示红字，不崩。

**沉淀到 KB？**：是——"流式 API 的错误表达应该用 chunk 而非异常"是
**harness design 的一般原则**，已记入 KB `agent-harness-coding.md`
"错误信号设计"小节。

---

### 教训 4: FakeProvider 比 respx 好写

**现象**：最初想用 `respx` mock httpx 层来测 Anthropic/OpenAI provider，
但 SDK 内部的 SSE 解析很复杂，mock 原始字节流容易出错。

**解法**：两个层次分开测——
- **Provider SDK 层**：用 `MagicMock` + `SimpleNamespace` 直接 fake SDK 对象的
  事件序列（不碰 HTTP）。这层测"事件→StreamChunk 的翻译对不对"。
- **Engine 层**：`FakeProvider` 实现 `LLMProvider` 接口，script 好 chunk 序列。
  这层测"engine 的对话循环逻辑对不对"。

两层加起来 45 个测试，0.5 秒跑完。

**沉淀到 KB？**：是——"测试 LLM pipeline 的 fake 分层"是可迁移模式。

---

### 教训 5: Ollama 要特殊处理 "不需要 API key"

**现象**：`OpenAICompatProvider` 初版对所有 vendor 都强制要求 API key，
连 Ollama 都报 `ProviderError: API key not set`。

**解法**：在 `__init__` 里加 `if not key and vendor != "ollama":` 分支。
给 Ollama 用一个 placeholder key (`"sk-placeholder"`) 让 SDK 别报错。

**沉淀到 KB？**：否——具体实现细节，不可迁移。

---

### 教训 6: `vendor:model` 语法比前缀推断更可靠

**现象**：前缀推断（`deepseek-chat` → DeepSeek）对主流厂商够用，但遇到
`llama3.1` 这种通用名就没法判断是走 Ollama 还是其他。

**解法**：支持 `vendor:model` 显式语法，如 `ollama:llama3.1`。Registry
优先尝试 split `:`，找到合法 vendor 就路由过去，不匹配再走前缀推断。

**沉淀到 KB？**：是——"模型路由要同时支持推断和显式声明"是可迁移
设计模式。

---

## Phase 0（2026-04-22）

### 教训 7: `TYPE_CHECKING` import 对 SDK 模块没收益

**现象**：`AnthropicProvider` 内用 `if TYPE_CHECKING: import anthropic`
想做惰性导入，但 `__init__` 里就要 `import anthropic` 来构造 client，
`TYPE_CHECKING` 块实际上没起作用（只是给 type hint 用）。

**收获**：`TYPE_CHECKING` 仅对"只在类型注解里出现，运行时不需要"的 import
有意义。真正用到的 SDK 还是得在运行时 import。

**沉淀到 KB？**：否——Python 基础知识。

---

### 教训 8: dataclass 的 `__add__` 返回新实例，`__iadd__` 修改自身

**现象**：给 `TokenUsage` 加 `__add__` 后，engine 里写 `self.total_usage += chunk.usage`
本质上是 `self.total_usage = self.total_usage + chunk.usage`——产生新对象，
旧对象被丢弃。

**后果**：如果其他地方持有 `total_usage` 引用，会看不到更新。

**解法**：同时实现 `__iadd__` 显式修改自身，`+=` 就不会重新赋值。

**沉淀到 KB？**：否——Python 基础。

---

## 模板（新 Phase 开始时复制）

### 教训 N: 标题

**现象**：发生了什么

**根因**：为什么会这样

**解法**：怎么修的（链接到 ADR 或代码）

**沉淀到 KB？**：是/否/部分 — 说明理由
