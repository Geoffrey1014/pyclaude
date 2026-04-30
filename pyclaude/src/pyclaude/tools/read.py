"""ReadTool — read a text file from the local filesystem.

Output is line-numbered (`<lineno>\\t<text>`) like `cat -n`. Default reads up
to 2000 lines from the start; offset+limit cover larger files.

Reading a file marks it in `ctx.read_files`, which Edit/Write check before
allowing a mutation. This is the "you must Read before Write" guardrail
familiar from Claude Code.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from pyclaude.tools.base import Tool, ToolContext, ToolError, ToolOutcome, ToolResult

DEFAULT_LIMIT = 2000


class ReadInput(BaseModel):
    file_path: str = Field(
        description="Absolute path to the file to read. Relative paths are rejected.",
    )
    offset: int | None = Field(
        default=None,
        ge=0,
        description="0-based line number to start reading from. Omit to start at line 1.",
    )
    limit: int | None = Field(
        default=None,
        gt=0,
        description=f"Maximum number of lines to read. Defaults to {DEFAULT_LIMIT}.",
    )


class ReadTool(Tool):
    name = "Read"
    description = (
        "Read a text file from the local filesystem and return its contents with "
        "line numbers (format: `<lineno>\\t<text>`, starting at 1).\n\n"
        f"By default reads up to {DEFAULT_LIMIT} lines from the top of the file. "
        "For larger files, use `offset` and `limit` to page through.\n\n"
        "CRITICAL: file_path MUST be absolute. Use Glob or Bash `pwd`/`ls` to "
        "discover paths first if you only have a relative one.\n"
        "CRITICAL: Reading a file marks it as 'seen' for this session. Edit and "
        "Write will refuse to mutate a file you have not Read first."
    )
    input_model = ReadInput

    @property
    def is_read_only(self) -> bool:
        return True

    async def call(self, args: BaseModel, ctx: ToolContext) -> ToolOutcome:
        assert isinstance(args, ReadInput)

        path = Path(args.file_path)
        if not path.is_absolute():
            return ToolError(
                f"Read failed: file_path '{args.file_path}' is not absolute.\n"
                f"Likely cause: a relative path was passed.\n"
                f"Suggested next step: prepend the absolute cwd ({ctx.cwd}) "
                f"or use Bash `pwd` to find the absolute path, then retry."
            )

        if not path.exists():
            return ToolError(
                f"Read failed: no file at {path}.\n"
                f"Likely causes:\n"
                f"1. Path typo or wrong directory\n"
                f"2. File was moved or deleted since you last saw it\n"
                f"Suggested next step: use Glob to find files matching the "
                f"expected name, or Bash `ls` on the parent directory to "
                f"verify what's there."
            )

        if path.is_dir():
            return ToolError(
                f"Read failed: {path} is a directory, not a file.\n"
                f"Suggested next step: use Glob with pattern '{path}/**/*' to "
                f"list files inside, or Bash `ls {path}` to inspect it."
            )

        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return ToolError(
                f"Read failed: {path} is not valid UTF-8.\n"
                f"Likely causes:\n"
                f"1. The file is binary (image, archive, compiled artifact)\n"
                f"2. The file uses a non-UTF-8 encoding\n"
                f"Suggested next step: use Bash `file {path}` to identify the "
                f"file type. If it's binary, skip it — pyclaude does not yet "
                f"support binary or image reads."
            )
        except OSError as e:
            return ToolError(
                f"Read failed: could not open {path} ({type(e).__name__}: {e}).\n"
                f"Likely causes:\n"
                f"1. Permission denied\n"
                f"2. The path is a special file (socket, device)\n"
                f"Suggested next step: check file permissions with Bash "
                f"`ls -l {path}`, or skip the file if access is restricted."
            )

        if not text:
            ctx.read_files.add(path.resolve())
            return ToolResult(output=f"(File {path} is empty.)")

        lines = text.split("\n")
        # A trailing newline produces an extra empty element — drop it so the
        # line count matches what users expect from `wc -l`-style intuition.
        if lines[-1] == "" and text.endswith("\n"):
            lines.pop()

        offset = args.offset or 0
        limit = args.limit or DEFAULT_LIMIT

        if offset > 0 and offset >= len(lines):
            return ToolError(
                f"Read failed: offset {offset} is past end of file "
                f"({path} has {len(lines)} lines).\n"
                f"Suggested next step: omit `offset` to read from the top, "
                f"or pass an offset less than {len(lines)}."
            )

        chunk = lines[offset : offset + limit]

        # Mark file as read using the canonical path. Edit/Write will resolve
        # the path the same way before checking membership.
        ctx.read_files.add(path.resolve())

        if not chunk:
            return ToolResult(output=f"(File {path} is empty.)")

        formatted = "\n".join(
            f"{i + offset + 1}\t{line}" for i, line in enumerate(chunk)
        )

        truncated_note = ""
        total_lines = len(lines)
        end = offset + len(chunk)
        if end < total_lines:
            truncated_note = (
                f"\n\n(Showing lines {offset + 1}-{end} of {total_lines}. "
                f"Use offset={end} to continue.)"
            )

        return ToolResult(output=formatted + truncated_note)
