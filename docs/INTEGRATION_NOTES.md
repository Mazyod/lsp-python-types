# 🔧 Backend integration

`Session` provides one API for Pyright, basedpyright, Pyrefly, ty, and Zuban.
Each backend supplies its launch command, configuration, and capabilities.
All supported backends analyze virtual documents without writing Python files
to disk.

## Configuration

`Session.create(options=...)` writes configuration in `base_path` before
launching the server. The default `base_path` is the current directory.

| Backend | Configuration file | Python option keys |
| --- | --- | --- |
| Pyright / basedpyright | `pyrightconfig.json` | Upstream camelCase |
| Pyrefly | `pyrefly.toml` | Top-level snake_case becomes kebab-case; nested keys keep their spelling |
| ty | `ty.toml` | Snake_case becomes kebab-case recursively |
| Zuban | `[tool.zuban]` in `pyproject.toml` | Snake_case, unchanged |

Pyright, Pyrefly, and ty replace their configuration files. Zuban replaces only
`[tool.zuban]`, preserving other sections and their formatting. Use a dedicated
`base_path` to keep session configuration separate from an existing project.

Pass server-specific LSP initialization settings through
`Session.create(initialize_params=...)`. These values override the corresponding
top-level initialization fields. ty and Zuban receive configuration at session
creation; recreate their sessions to apply changes.

## Capabilities and results

| Editor task | How to handle the result |
|---|---|
| Show completion documentation | Read `documentation` on the initial item when present. Pyrefly supplies it there. For Pyright, basedpyright and Zuban, `resolve_completion(item)` can add a docstring after the user selects an item. ty rejects the resolve request. |
| Display a hover | Render the returned content directly. ty can show the type of a variable without its name. |
| Highlight symbols | Request `get_semantic_tokens(normalize=True)` for a common legend across Pyrefly, ty, basedpyright and Zuban. Use syntax highlighting with Microsoft Pyright. |
| Pick up file changes | Send buffer edits with `update_code()`. If external edits are missing, start a session with a fresh server process (omit `pool`). |

For setup and server-specific limits, see the [semantic-token guide](SEMANTIC_TOKENS.md)
and the notes for [Pyrefly](../lsp_types/pyrefly/KNOWN_LIMITATIONS.md),
[ty](../lsp_types/ty/KNOWN_LIMITATIONS.md), and
[Zuban](../lsp_types/zuban/KNOWN_LIMITATIONS.md).

## Adding a backend

Implement `LSPBackend` with the server's configuration writer, launch command,
client capabilities, workspace settings, and semantic-token legend fallback.
Use `None` for the fallback when the server advertises its legend.

Set `requires_file_on_disk()` to match the server's document requirements.
Set `consumes_did_change_configuration()` to `False` when the server does not
handle that notification. `Session` handles initialization, document updates,
requests, and shutdown.
