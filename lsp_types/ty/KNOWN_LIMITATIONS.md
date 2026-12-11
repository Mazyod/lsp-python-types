# ⚡ ty: behavior & limitations

## Configuration applies at session creation

`TyBackend` writes `options` to `ty.toml`, converting snake_case keys to
kebab-case recursively. ty does not handle `workspace/didChangeConfiguration`,
so the backend skips that notification. Recreate the session to change settings.

Pass inline configuration through `Session.create(initialize_params=...)`,
using upstream kebab-case keys:

```python
initialize_params = {
    "initializationOptions": {
        "configuration": {"rules": {"import-not-found": "ignore"}}
    }
}
```

Before ty 0.0.97, use `unresolved-import` instead of `import-not-found`.

Misspelled nested settings, including `import_not_found` in this example, are
silently ignored. `ty server` accepts no configuration flags. Use `ty.toml` or
LSP initialization options, including `logLevel` and `configurationFile`.
See the [editor settings reference](https://docs.astral.sh/ty/reference/editor-settings/).

## Hover omits the variable name

Variable hover displays the type, such as `str` or `Literal["ok"]`, without the
variable name. Display the response directly rather than parsing it as
`name: type`.

## Workspace folders need explicit initialization

Without `workspaceFolders`, ty uses the server's working directory and logs a
warning. `Session` does not populate this field automatically. Supply it through
`initialize_params` when you need explicit workspace roots:

```python
initialize_params = {
    "workspaceFolders": [{"uri": root.as_uri(), "name": root.name}]
}
```

Here, `root` is an absolute `pathlib.Path` to an existing workspace directory.

## External files are not watched

Send edits to the open document through `update_code()`. The client does not
watch imported files for external changes. If another tool rewrites an
imported module, start a fresh server process to pick up the change. A new
session created with the same pool can reuse a process with stale results.

## Completion resolution is unsupported

`resolve_completion()` raises `Unknown request: completionItem/resolve (-32601)`.
Use the initial completion response.

## Virtual documents are supported

Supported ty versions analyze documents opened through LSP without a matching
Python file on disk. The backend requires ty 0.0.84 or newer, which includes the
[incremental type-checking security fix](https://github.com/astral-sh/ty/security/advisories/GHSA-vxvm-j4xq-q7m4).
