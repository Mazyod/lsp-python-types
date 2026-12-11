# 🔌 Low-level API & lifecycle

`Session` handles initialization and document management. Use `LSPProcess` for
direct access to typed LSP requests and notifications.

## Low-level stdio

Jump from a use of `answer` to its definition in an unsaved buffer. Install
`lsp-types[pyrefly]` and run this in the same Python environment.

```python
import asyncio
from pathlib import Path

from lsp_types.process import LSPProcess, ProcessLaunchInfo


async def main():
    root = Path.cwd()
    uri = (root / "example.py").as_uri()
    process_info = ProcessLaunchInfo(cmd=["pyrefly", "lsp"])

    async with LSPProcess(process_info) as process:
        await process.send.initialize({
            "processId": None,
            "rootUri": root.as_uri(),
            "capabilities": {},
        })
        await process.notify.initialized({})

        await process.notify.did_open_text_document({
            "textDocument": {
                "uri": uri,
                "languageId": "python",
                "version": 1,
                "text": "answer = 42\nprint(answer)\n",
            }
        })
        location = await process.send.definition({
            "textDocument": {"uri": uri},
            "position": {"line": 1, "character": 6},
        })
        print(location)  # Points to `answer` on line 0.


asyncio.run(main())
```

Requests require `await`. Notifications queue immediately; awaiting one also
waits for its bytes to drain to the server.

## Process lifecycle

`LSPProcess.stop()` permanently closes the process. Exiting its `async with`
block calls `stop()` automatically. Starting a stopped process, or sending
requests or notifications through it, raises `RuntimeError`. Create a new
`LSPProcess` to restart a server.

## Session lifecycle

Always call `await session.shutdown()` in a `finally` block. Shutdown rejects
new operations immediately and gives active operations up to five seconds to
finish. If any remain, it stops the server process. Otherwise, it releases the
process to the pool, or stops it when no reusable pool was supplied.

After shutdown, operational methods raise `RuntimeError`. Captured server
information and semantic-token legends remain readable.

Await document updates before shutting down. Cancelling an operation can leave
an already-queued notification flushing after the operation ends.

Generated types whose names start with `__` are internal and outside the public API.
