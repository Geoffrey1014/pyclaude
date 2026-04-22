# pyclaude

A Python rewrite of Claude Code with multi-LLM support.

## Status: Phase 1 (MVP, no tools yet)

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
