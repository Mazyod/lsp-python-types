# Choose your language server

All four backends analyze unsaved Python code and expose diagnostics, hover,
completion, signature help and rename through the same [`Session` API](../USAGE.md).
Choose an engine for the code you edit and the checker you run in CI.

## Pyrefly — the artificer

🔧 Start with Pyrefly when you are building an editor or embedding Python in
an application. The Python extra installs the native server. You can show
documentation from the initial completion list and use normalized semantic
tokens to color the buffer. Pyrefly understands patterns such as Django model
relations and FastAPI endpoints called through a test client.
[Pyrefly guide](pyrefly.md), [FastAPI editor support](https://github.com/pyrefly-org/pyrefly/releases/tag/1.5.0).

If you are moving an existing project off Pyright, `pyrefly init` can translate
settings such as include paths and the target Python version. Use
`pyrefly init --dry-run --print-config` to preview the result. Compare
diagnostics on the same files you check in CI. [Pyright migration guide](https://pyrefly.org/en/docs/migrating-from-pyright/).

## ty — the scout

🏹 Choose ty for an editor that keeps a server running while a user types.
ty 1.0 is Astral’s first stable release. Its incremental checker follows types
through expressions. For example, when sorting a list of `Ticket` typed
dictionaries, it can flag `key=lambda ticket: ticket["priorty"]` and suggest
the declared key `priority`. Fix the spelling and the diagnostic clears on
the next edit. ty also understands Pydantic field aliases and strict fields.
For Django model field inference with ty 1.3+, install `django-stubs>=6.1.3`
in the Python environment ty uses for the project. [ty 1.0 announcement](https://astral.sh/blog/ty-1.0),
[Django setup](https://docs.astral.sh/ty/features/third-party/django/#setup).

For an existing codebase, ty’s preview baseline lets CI catch new violations
while developers fix older ones. Run
`ty check --update-baseline --baseline ty-baseline.json`, then commit the
baseline and set `baseline = "ty-baseline.json"` in your ty configuration. [Baselines](https://docs.astral.sh/ty/suppression/#baselines),
[ty integration details](../../lsp_types/ty/KNOWN_LIMITATIONS.md).

## Pyright — the sentinel

🛡️ Use Microsoft Pyright when you want editor diagnostics to follow an existing
Pyright CI configuration. Its execution environments let individual directories
target different Python versions, platforms and import paths. Install Node.js
and run `npm install -g pyright` to put `pyright-langserver` on your `PATH`.
[Pyright configuration](https://github.com/microsoft/pyright/blob/main/docs/configuration.md#execution-environment-options).

## basedpyright — the guardian

⚔️ Use basedpyright if your team relies on its diagnostic rules, baseline or
semantic highlighting. The fork is in maintenance mode. Its maintainer plans
to merge upstream Pyright releases and accept fixes. Install Node.js and run
`npm install -g basedpyright`. Its npm package provides the `pyright-langserver`
executable that `PyrightBackend` launches. Put the desired distribution first
on your `PATH` when both are installed.
[Maintainer’s announcement](https://detachhead.codeberg.page/workproperly/blog/2026/11/24/the-state-of-python-type-checking-and-the-future-of-basedpyright/),
[basedpyright editor features](https://docs.basedpyright.com/latest/benefits-over-pyright/pylance-features/).

## Zuban — the diplomat

🤝 Evaluate Zuban when you want to carry Mypy settings into an editor.
Pass `options={"mode": "mypy"}` to `Session.create()` for Mypy-compatible
defaults. In its native mode Zuban also infers return types for unannotated
functions. [Modes and configuration](https://docs.zubanls.com/en/latest/usage.html#modes).

Before switching CI, compare diagnostics on code that uses Mypy plugins or
value-constrained type variables. Zuban lacks general Mypy plugin support and
skips function bodies parameterized by types such as `TypeVar("T", str, bytes)`.
[Zuban integration details](../../lsp_types/zuban/KNOWN_LIMITATIONS.md),
[upstream limitations](https://docs.zubanls.com/en/latest/features.html#missing-features).

## Using the session API

For differences in hover, completion resolution and highlighting, see
[backend integration](../INTEGRATION_NOTES.md). For additional protocol requests,
including navigation, see the [typed stdio API](../USAGE.md#low-level-stdio).
