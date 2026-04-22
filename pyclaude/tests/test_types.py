from pyclaude.types import (
    StreamChunk,
    TokenUsage,
    ToolCall,
    ToolSchema,
    UnifiedMessage,
)


def test_unified_message_defaults():
    m = UnifiedMessage(role="user", content="hi")
    assert m.role == "user"
    assert m.content == "hi"
    assert m.tool_calls == []
    assert m.tool_call_id is None


def test_unified_message_with_tool_calls():
    call = ToolCall(id="t1", name="Bash", arguments={"command": "ls"})
    m = UnifiedMessage(role="assistant", content=None, tool_calls=[call])
    assert m.tool_calls[0].name == "Bash"
    assert m.tool_calls[0].arguments == {"command": "ls"}


def test_tool_schema_carries_json_schema():
    s = ToolSchema(
        name="Read",
        description="read a file",
        json_schema={"type": "object", "properties": {"path": {"type": "string"}}},
    )
    assert s.json_schema["properties"]["path"]["type"] == "string"


def test_token_usage_addition():
    a = TokenUsage(input_tokens=10, output_tokens=5)
    b = TokenUsage(input_tokens=2, output_tokens=3, cache_read_tokens=1)
    c = a + b
    assert c.input_tokens == 12
    assert c.output_tokens == 8
    assert c.cache_read_tokens == 1
    assert c.cache_creation_tokens == 0
    # Original unchanged
    assert a.input_tokens == 10


def test_token_usage_iadd():
    u = TokenUsage()
    u += TokenUsage(input_tokens=7)
    u += TokenUsage(output_tokens=3, cache_creation_tokens=4)
    assert u.input_tokens == 7
    assert u.output_tokens == 3
    assert u.cache_creation_tokens == 4


def test_stream_chunk_types():
    t = StreamChunk(type="text", text="hello")
    assert t.text == "hello"
    e = StreamChunk(type="error", error="boom")
    assert e.error == "boom"
    d = StreamChunk(type="done", usage=TokenUsage(input_tokens=1))
    assert d.usage is not None
    assert d.usage.input_tokens == 1
