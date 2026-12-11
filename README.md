# LSP Types

[![PyPI version](https://img.shields.io/pypi/v/lsp-types.svg?logo=pypi&logoColor=white)](https://pypi.org/project/lsp-types/)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Tests](https://github.com/Mazyod/lsp-python-types/actions/workflows/python-tests.yml/badge.svg)](https://github.com/Mazyod/lsp-python-types/actions/workflows/python-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Typed Python interfaces for the Language Server Protocol, with async sessions
and process pooling for Python language servers. Built on
[Sublime LSP’s generated types](https://github.com/sublimelsp/lsp-python-types).
Requires Python 3.12+ and `tomlkit`. For protocol types alone, install `lsp-types`.

## 🧙 Meet your party

<img src="https://raw.githubusercontent.com/Mazyod/lsp-python-types/main/assets/images/lsp-party.png" width="800" alt="Pixel-art party: Pyright the blue sentinel, Pyrefly the coral artificer, ty the green scout, and Zuban the purple diplomat." />

**Start with Pyrefly for a new editor integration.** Its Python extra installs
the native server, and completion items can carry type details and docstrings.
**ty 1.0 is stable** and a strong choice for interactive checking. It reuses
analysis between edits and understands framework code such as Pydantic field
aliases.
[Astral’s ty 1.0 announcement](https://astral.sh/blog/ty-1.0).

| What you need | Backend | Setup |
|---|---|---|
| Offer completions for framework code and highlight symbols as users type | 🔧 [Pyrefly — the artificer](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/pyrefly.md) | `pip install "lsp-types[pyrefly]"` |
| Refresh diagnostics as you type and show why a value has the wrong type | 🏹 [ty — the scout](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/landscape.md#ty--the-scout) | `pip install "lsp-types[ty]"` |
| Match Pyright rules or target different Python versions across directories | 🛡️ [Pyright — the sentinel](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/landscape.md#pyright--the-sentinel) | `pip install lsp-types` and `npm install -g pyright` (Node.js) |
| Keep an existing basedpyright baseline and its stricter rules | ⚔️ [basedpyright — the guardian](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/landscape.md#basedpyright--the-guardian) | `pip install lsp-types` and `npm install -g basedpyright` (Node.js) |
| Try Mypy settings in an editor. Test code that relies on plugins or constrained generics before switching. | 🤝 [Zuban — the diplomat](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/landscape.md#zuban--the-diplomat) | `pip install "lsp-types[zuban]"` |

Every backend handles diagnostics, hover, completion, signature help and rename
through the same `Session` methods.

## 🚀 Start a session

```sh
pip install "lsp-types[pyrefly]"
```

```python
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from lsp_types import Session
from lsp_types.pyrefly.backend import PyreflyBackend

async def main():
    with TemporaryDirectory() as workspace:
        session = await Session.create(
            PyreflyBackend(),
            base_path=Path(workspace),
            initial_code='answer: int = "oops"',
        )
        try:
            for diagnostic in await session.get_diagnostics():
                print(diagnostic["message"])
            await session.update_code("answer: int = 42")
            print(await session.get_diagnostics())  # []
        finally:
            await session.shutdown()

asyncio.run(main())
```

To try ty, install `lsp-types[ty]`, import `TyBackend` from `lsp_types.ty` and
pass `TyBackend()` to `Session.create()`. Use a dedicated workspace for either
server because sessions write configuration into `base_path`.

📖 [API & lifecycle](https://github.com/Mazyod/lsp-python-types/blob/main/docs/USAGE.md) ·
🎨 [Semantic tokens](https://github.com/Mazyod/lsp-python-types/blob/main/docs/SEMANTIC_TOKENS.md) ·
🧭 [Backend guide](https://github.com/Mazyod/lsp-python-types/blob/main/docs/research/landscape.md) ·
🎮 [Browser playground](https://mazyod.com/lsp-python-types/)

## 🛠️ Development

```sh
uv sync --all-extras --locked
npm install -g basedpyright
uv run pytest tests
uvx pyright --pythonpath .venv/bin/python
uvx ruff check .
make generate-latest-types
```
