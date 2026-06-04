# 如何测试 pyclaude

> **TL;DR**：pyclaude 是 agent harness，不只是 CLI——所以测试**分两层**。
> Layer 1（代码层）已经就绪，每次 commit 都跑；Layer 2（harness 层）是
> Phase 2.5 才落地的 eval + 结构化日志。两层都绿才算改动完成。

完整动机见 [ADR 0001 — Harness 双层质量模型](decisions/0001-harness-two-layer-quality.md)。
本文档是**操作手册**：用什么命令、用什么技术、什么时候跑。

---

## Layer 1 — 代码质量（现在就跑）

目的：**代码不崩**、类型对、风格统一。**每次 commit 必跑**。

### 一键命令

```bash
# 在 pyclaude/ 目录下
PYTHONPATH=src python -m pytest -m "not e2e"   # 80 用例，约 1.5s
PYTHONPATH=src python -m mypy src/             # 无错
ruff check src/ tests/                         # 无错
```

> **沙盒/uv 环境注意**：如果 `pip install -e .` 装不上 `.pth` 文件，
> 编辑安装会"半成"——`pip show` 显示已安装，但 `import pyclaude` 失败。
> 用 `PYTHONPATH=src` 绕开；同样原因，pytest 必须用 `python -m pytest`
> 而不是直接 `pytest`，否则会被 uv 隔离的 pytest 截胡，导致 pydantic 等
> 包在它的 venv 里找不到。

### 三种测试技术，分工明确

每种技术解决一类问题，**别混用**：

| 层级 | 工具 | 解决什么 | 例子 |
|---|---|---|---|
| **单元** | `pytest` + `tmp_path` | 单个函数/类的行为 | [`tests/test_tools/test_read.py`](../tests/test_tools/test_read.py) — 给 ReadTool 喂临时文件，断言输出格式和每种 failure mode |
| **集成（无 LLM）** | `FakeProvider` | 引擎 ↔ 工具 ↔ 状态的协同 | [`tests/test_engine_with_tools.py`](../tests/test_engine_with_tools.py) — 预录 chunk 序列，验证工具循环、错误恢复、`max_turns` 截断 |
| **协议契合** | `respx` mock httpx | Provider 翻译层（SDK 事件 ↔ UnifiedMessage） | [`tests/test_providers/test_anthropic.py`](../tests/test_providers/test_anthropic.py) — mock SSE 字节流，验证 Anthropic 事件解码 |
| **端到端** | `@pytest.mark.e2e` | 真 SDK + 真模型的烟雾测试 | 默认 `-m "not e2e"` 跳过；手动用 DeepSeek 跑（最便宜） |

### 关键招数：FakeProvider

定义在 [`tests/conftest.py`](../tests/conftest.py)。它实现 `LLMProvider`，按
预设的 `[[chunk, chunk, ...], [chunk, chunk, ...]]` 列表逐 turn 回放——
**让你完全脱离真实 API 测整个引擎**。

```python
provider = FakeProvider(turns=[
    # 第 1 轮：assistant 请求 Read
    [
        StreamChunk(type="text", text="reading"),
        StreamChunk(type="tool_call", tool_call=ToolCall(
            id="c1", name="Read", arguments={"file_path": "/tmp/x"}
        )),
        StreamChunk(type="done"),
    ],
    # 第 2 轮：拿到工具结果后给出最终答复
    [StreamChunk(type="text", text="done"), StreamChunk(type="done")],
])
engine = QueryEngine(EngineConfig(provider=provider, model="m", tools=registry))
```

不花钱、不掉网、可复现——agent loop 的所有边界场景（未知工具、参数错误、
工具崩溃、max_turns 超限、provider 中途 error）都能用它测出来。

### 覆盖率目标

定义在 `pyproject.toml`。MVP 完成时：

- **整体 ≥ 70%**
- **核心模块 ≥ 85%**：`engine/` / `providers/` / `tools/`

当前状态（Phase 2.1 完成）：

| 模块 | 覆盖率 |
|---|---|
| `engine.py` | 98% |
| `tools/base.py` | 100% |
| `tools/registry.py` | 100% |
| `tools/read.py` | 94% |
| `providers/anthropic_provider.py` | 89% |
| `providers/openai_compat.py` | 97% |
| **总体** | 78% |

CLI / `main.py` / `config.py` 当前 0% 覆盖——这些是 IO 边界，留到 Phase 3
跟 REPL 一起补。

### 现在没在跑、但准备好的部分

- `e2e` mark：跑真 DeepSeek 烟雾测试。**默认跳过**，节省 CI 成本。
  本地手动 `python -m pytest -m e2e`。
- CI（未来）：见文末「CI（未来）」。

---

## Layer 2 — Harness 质量（Phase 2.5 才落地）

目的：**LLM 真的能用这套工具完成任务**。Layer 1 全绿 ≠ harness 好用——
完整论证见 [ADR 0001](decisions/0001-harness-two-layer-quality.md)。

完整设计见 [ADR 0003 — Eval 套件设计](decisions/0003-eval-suite-design.md)。
落地节奏见 `MVP_Plan.md` Phase 2.5。

这里只列**最小可行版本**会长成什么样：

### 三件套（计划中）

1. **结构化事件日志** `~/.pyclaude/sessions/<id>/events.jsonl`
   - 每次 tool_call / api_call / permission_prompt 写一行 JSON
   - 只存 metadata + hash，**不存参数明文**（可能含敏感数据）
   - 调试时用 `jq` 查询、回放
2. **Eval 套件** `evals/`
   ```
   evals/
   ├── tasks/002_fix_typo.yaml   # prompt + verify 规则 + 成本上限
   ├── fixtures/002_fix_typo/    # 任务的初始文件状态（git 快照）
   └── run_evals.py              # 复制 fixture → 跑 engine → 校验 → 出报告
   ```
   验收：Claude Sonnet 通过率 100%，DeepSeek-V3 ≥ 60%。
3. **工具设计规范** `docs/tool_design.md`
   - 每个工具列 failure modes
   - 错误信息按"说明失败 / 说明原因 / 建议下一步"三原则（[ADR 0002](decisions/0002-tool-errors-as-teaching.md)）

### 触发条件

Layer 2 烧真钱（即便只用 DeepSeek 也有成本，Claude Sonnet 跑全套 \$0.05+）。
**不是每次 commit 都跑**，而是：

- **动工具相关代码或工具描述时** — 必跑，跟基线对比
- **退化的任务** — 必须修，或显式接受退化（在 commit message 里写明原因）
- **每周一次全量** — release 前 / 重要重构后

---

## 决策表 — 现在该跑什么

| 我刚刚做了什么 | 至少要跑 | 工时预算 |
|---|---|---|
| 改了非工具代码（providers / engine / types） | Layer 1 全套 | 10 秒 |
| 改了工具代码（`tools/*.py`） | Layer 1 全套 + Layer 2 evals（Phase 2.5 后） | 10 秒 + 5–20 分钟 |
| **只改**了工具描述字符串或错误信息文案 | Layer 1（防 lint 红）+ Layer 2 evals | 10 秒 + 5–20 分钟 |
| 改了 README / ADR / docs | 零（文档不进 CI） | 0 |
| 加了新工具 | Layer 1 全套 + 给新工具加 fixture + 跑 evals | 见下方 checklist |

### 加新工具的 checklist

参考 [`tools/read.py`](../src/pyclaude/tools/read.py) + [`tests/test_tools/test_read.py`](../tests/test_tools/test_read.py)：

```
□ 1. 实现 Tool 子类（设 name / description / input_model / call）
□ 2. 按 ADR 0002 写每个 failure mode 的错误信息
     （说明失败 / 说明原因 / 建议下一步——三段必须齐）
□ 3. 工具描述里写明 CRITICAL 警告（如"file_path 必须是绝对路径"）
□ 4. 单元测试：happy path + 每个 failure mode 各一条
□ 5. 在 ToolRegistry 注册（之后 Phase 2.4 会有默认注册位）
□ 6. 在 `docs/tool_design.md` 写明 failure mode 清单（Phase 2.5 落地后）
□ 7. （Phase 2.5 后）给 evals 加 1–2 个用到这个工具的任务
□ 8. 跑 Layer 1 全套 → 跑 evals → 都绿
```

---

## CI（未来）

`pyproject.toml` 里已经声明了 `e2e` mark 和 coverage 配置，但目前**没有
配 GitHub Actions**。等 Phase 2 完成后，CI 工作流会长成：

```yaml
# .github/workflows/test.yml（计划）
- ruff check src/ tests/
- python -m mypy src/
- python -m pytest -m "not e2e" --cov=pyclaude --cov-fail-under=70
# Layer 2 evals 不进 CI（成本不可控），本地手动 + 每周一次定时任务
```

---

## 一句话总结

**Layer 1 答的是"代码能跑吗"，Layer 2 答的是"LLM 用起来好用吗"。
两层都过才算改动完成。**
