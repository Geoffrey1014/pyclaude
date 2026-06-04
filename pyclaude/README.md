# pyclaude

A Python rewrite of Claude Code with multi-LLM support.

## Status: Phase 2.1 — tool framework + ReadTool

Engine now runs an agent loop when tools are registered. Currently the only
concrete tool is `Read`; `Bash`/`Edit`/`Write`/`Glob`/`Grep` and the
permission layer land in 2.2–2.4. Providers still raise on `tools=` until 2.2
wires up the per-provider tool-call protocol.

## Install (dev)

```bash
cd pyclaude
pip install -e ".[dev]"
```

## Run

```bash
# Claude
export ANTHROPIC_API_KEY=sk-ant-...
pyclaude --model claude-sonnet-4-6

# DeepSeek (OpenAI-compatible)
export DEEPSEEK_API_KEY=sk-...
pyclaude --model deepseek-chat

# Qwen
export DASHSCOPE_API_KEY=sk-...
pyclaude --model qwen-plus

# Local Ollama (no API key needed)
pyclaude --model ollama:llama3.1
```

## Test

```bash
PYTHONPATH=src python -m pytest -m "not e2e"   # unit + integration, ~1.5s
PYTHONPATH=src python -m mypy src/
ruff check src/ tests/
```

pyclaude is an agent harness, so testing is split into **two layers**:
Layer 1 (the commands above — code-level) runs every commit; Layer 2
(eval suite + structured logs — harness-level) lands in Phase 2.5 and runs
on tool changes. Full strategy, technique guide (FakeProvider / respx /
tmp_path), and the "add a new tool" checklist live in
[`docs/testing.md`](docs/testing.md).
