# Pyrefly — the artificer 🔧

Install `lsp-types[pyrefly]` to run Pyrefly in the same environment as your
application. It can complete FastAPI endpoint paths in test clients, follow
Django reverse relations declared in the same file, and check SQLAlchemy
updates. [FastAPI completions](https://github.com/pyrefly-org/pyrefly/releases/tag/1.5.0),
[framework support](https://github.com/pyrefly-org/pyrefly/releases/tag/1.3.0).

## Enable specialized checks

Enable these diagnostics in `pyrefly.toml`:

```toml
[errors]
regex = "error"
missing-attribute-patch-target = "error"
```

Run `uv run pyrefly check probe.py` on this file to report an invalid regex
and a missing patch target:

```python
import re
from unittest.mock import patch

re.compile("[")
patch("math.nonexistent_symbol")
```

To apply the same settings in a session, pass
`options={"errors": {"regex": "error", "missing-attribute-patch-target": "error"}}`
to `Session.create()`. Pyrefly accepts `pyrefly.toml` and `[tool.pyrefly]` in
`pyproject.toml`; this backend writes `pyrefly.toml`.
[Configuration reference](https://pyrefly.org/en/docs/configuration/).

## Editor tools

Use `Session.get_completion()` to build a completion menu. Read type details
and docstrings directly from the returned items. For highlighting, call
`get_semantic_tokens(normalize=True)` to use the shared
[editor legend](../SEMANTIC_TOKENS.md).

With Pyrefly 1.5+, an editor can show unused imports, parameters and variables
as hints. Set an entry such as `"unused-import": "error"` in `options["errors"]`
to surface it as a type-checking error too.
[Diagnostic severities](https://github.com/pyrefly-org/pyrefly/releases/tag/1.5.0).

Use the [typed LSP API](../USAGE.md#low-level-stdio) for workspace symbol search,
call hierarchy and references. Pyrefly’s editor integration also provides
Change Signature.
[IDE features](https://pyrefly.org/en/docs/IDE-features/).

## Experimental tools 🧪

Tensor-shape analysis for JAX, NumPy and PyTorch, and DataFrame schema checking
are experimental. Their APIs can change. The former `@shaped_array` API has
been removed. [Release details](https://github.com/pyrefly-org/pyrefly/releases/tag/1.3.0).

This backend runs `pyrefly lsp`. Pyrefly's CLI commands (`infer`, `coverage`,
`suppress`, `stubgen`, `init`) and TSP server are separate tools.
See [backend details](../../lsp_types/pyrefly/KNOWN_LIMITATIONS.md) for configuration
and completion behavior, or [compare the party](landscape.md) to choose a backend.
