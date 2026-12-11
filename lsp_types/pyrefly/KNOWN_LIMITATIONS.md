# 🪽 Pyrefly: behavior & limitations

## Completion resolution adds no details

`resolve_completion()` returns the submitted item unchanged. Use the type
details and documentation included in the initial completion response.

## Semantic highlighting

Pyrefly 1.5+ advertises its legend for the full token stream. With Pyrefly
1.4.x, `Session` supplies the matching fallback. Leave
`augmentsSyntaxTokens` unset to include syntax tokens such as strings.

Normalization preserves Pyrefly's string modifiers: `byteString`,
`formatString`, `rawString`, `stringPrefix`, `templateString`, `escapeSequence`,
`formatPlaceholder`, and `formatSpecifier`. See the
[semantic-token guide](../../docs/SEMANTIC_TOKENS.md).

## Configuration keys

Pass `verbose`, `threads`, `color` and `indexing_mode` in `options` to
configure the server command. Other top-level snake_case keys become kebab-case
in `pyrefly.toml`. Nested keys keep their spelling, including error codes such
as `bad-assignment`. A plain dictionary can carry additional upstream settings.

## API scope

Virtual documents and rename work without on-disk mirroring. The high-level
`Session` API exposes the methods documented by this library; upstream CLI,
TSP, and editor-only features do not automatically become session methods.
