# Pyrefly integration reference

The typed configuration lives in `lsp_types/pyrefly/config_schema.py`.

## Configuration

Pyrefly reads `pyrefly.toml` or `[tool.pyrefly]` in `pyproject.toml`.
`PyreflyBackend` writes `pyrefly.toml`, converting top-level Python snake_case
keys to TOML kebab-case. Error-code keys inside `errors` should already use
their upstream spelling. For example:

```python
from lsp_types import Session
from lsp_types.pyrefly.backend import PyreflyBackend
from lsp_types.pyrefly.config_schema import Model

options: Model = {
    "preset": "strict",
    "python_version": "3.13",
    "search_path": ["src"],
    "check_unannotated_defs": True,
    "infer_return_types": "checked",
    "errors": {"regex": "error", "missing-attribute-patch-target": "warn"},
}
# In an async function:
# session = await Session.create(PyreflyBackend(), options=options)
```

Errors accept `error`, `warn`, `info`, `ignore` and legacy booleans. Pyrefly 1.5+
also accepts `hint`. Pyrefly has deprecated `untyped_def_behavior`. Use `check_unannotated_defs` and `infer_return_types` for new configurations.
Plain dictionaries passed to `Session.create(options=...)` can carry options
not yet represented in `Model`.

An unconfigured CLI project may use the minimal `basic` preset or migrate
nearby mypy/Pyright configuration in memory. Explicit configuration makes
comparisons reproducible. `Session.create()` writes a configuration file,
including an empty file when given no options, so its behavior need not match
an unconfigured CLI invocation. See the
[configuration reference](https://pyrefly.org/en/docs/configuration/) and
[configuration implementation](https://github.com/pyrefly-org/pyrefly/blob/1.5.3/crates/pyrefly_config/src/base.rs).

## LSP and CLI

The library starts `pyrefly lsp` and communicates over JSON-RPC stdio.
The backend passes `verbose`, `threads`, `color` and `indexing_mode` as launch flags.
Indexing modes are `none`, `lazy-non-blocking-background` (default), and
`lazy-blocking` (useful for deterministic testing). Disabling indexing limits
features such as references. Pyrefly supports virtual documents opened with
`textDocument/didOpen`; files need not already exist on disk.

The standalone CLI also offers configuration migration (`init`), annotation
inference (`infer`), type coverage (`coverage`), ignore management (`suppress`),
stub generation (`stubgen`), and an independent Type Server Protocol (`tsp`)
server. These are not wrapped by this library's `Session` API.

Use structured output for programmatic CLI diagnostics:

```bash
pyrefly check --output-format=json main.py
pyrefly dump-config main.py
pyrefly lsp --help
```

See [IDE features](https://pyrefly.org/en/docs/IDE-features/),
[integration limitations](../../lsp_types/pyrefly/KNOWN_LIMITATIONS.md), and
[Pyrefly releases](https://github.com/pyrefly-org/pyrefly/releases).
