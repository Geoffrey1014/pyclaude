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
pytest -m "not e2e"         # unit + integration
ruff check
mypy src/
```
