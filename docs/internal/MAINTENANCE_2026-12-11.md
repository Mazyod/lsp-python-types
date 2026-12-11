# Maintenance — December 11, 2026

## Release scope

The backend chooser now leads with two native installations. Pyrefly is the
starting point for a new editor integration. ty suits a long-lived session
that checks code as the user types. The other entries address existing
Pyright rules, basedpyright baselines and Mypy migrations. Protocol differences
are covered in the integration guide. The playground opens on Pyrefly.

| Distribution | November 17 | December 11 |
|---|---|---|
| [Pyrefly](https://github.com/pyrefly-org/pyrefly/releases/tag/1.5.3) | 1.4.1 | 1.5.3 |
| [ty](https://github.com/astral-sh/ty/releases/tag/1.4.0) | 0.0.104 | 1.4.0 |
| [Microsoft Pyright](https://github.com/microsoft/pyright/releases/tag/1.1.414) | 1.1.414 | 1.1.414 |
| [basedpyright](https://github.com/DetachHead/basedpyright/releases/tag/v1.40.2) | 1.40.2 | 1.40.2 |
| [Zuban](https://docs.zubanls.com/en/latest/changelog.html) | 0.10.2 | 0.11.2 |

Checked the stable releases against PyPI JSON, npm metadata and upstream tags.
Astral released ty 1.0 on December 1 and recommends it for production. The
1.0 series improves contextual inference and supports Django, Pydantic, attrs
and pytest. In a live `Session`, sorting a list of typed dictionaries alongside
a dictionary literal preserved the element type inside a lambda. ty flagged
the misspelled key, suggested the correct spelling, and returned no diagnostics
after the edit. [Astral announcement](https://astral.sh/blog/ty-1.0).

For users updating a project, ty 1.3 switched Django inference to
`django-stubs>=6.1.3`. ty 1.4 requires uv 0.13.2 or newer for projects
using its uv integration. Minor releases can change diagnostics.
[ty 1.3](https://github.com/astral-sh/ty/releases/tag/1.3.0),
[ty 1.4](https://github.com/astral-sh/ty/releases/tag/1.4.0),
[versioning policy](https://docs.astral.sh/ty/reference/versioning/).

## Python verification

The host used Python 3.13.15, uv 0.13.10 and Node 26.11.1 on Linux x86_64
(AMD Ryzen 5 5500U). Installed Microsoft Pyright and basedpyright in separate
npm prefixes. Refreshing all extras also updated tomlkit 0.15.2 → 0.15.3,
datamodel-code-generator 0.97.0 → 0.111.0 and httpx 0.28.1 → 0.29.0.
CI uses setup-uv 10.4.2 and setup-node 7.2.0.

```sh
uv sync --all-extras --upgrade
npm install --prefix /tmp/lsp-dec11/pyright pyright@1.1.414
npm install --prefix /tmp/lsp-dec11/basedpyright basedpyright@1.40.2
mise x make@4.4.1 -- make generate-latest-types
PATH=/tmp/lsp-dec11/basedpyright/node_modules/.bin:$PATH uv run pytest tests -q -ra
PYRIGHT_PACKAGE=pyright PATH=/tmp/lsp-dec11/pyright/node_modules/.bin:$PATH \
  uv run pytest tests -k Pyright -q -ra
uvx pyright --pythonpath .venv/bin/python .
uvx ruff check .
uvx ruff format --check --exclude '*.md' .
uv build
```

Downloaded the schemas and ran generation twice. Both runs produced the same
SHA-256 digests for all five generated files. The upstream schemas and generated
output match the preceding release. The generator still warns that Black/isort
will become optional despite the declared extras.

The previous recycle fixture skipped ty before running its first assertion.
The replacement checks process identity, the inferred class before and after
recycling, and the diagnostic for a reference to the removed class. All five
server distributions pass.

### Session lifecycle timings

The existing pool benchmarks recorded mean seconds for three session creation
samples, five warmed samples with hover versus three fresh samples, and total
time for a batch of three concurrent sessions. Measurements are from a shared
host. They cover session lifecycle costs and are unsuitable for comparing
whole-project typing performance.

| Server | Creation pooled / fresh | Warm hover pooled / fresh | Concurrent pooled / fresh |
|---|---|---|---|
| Pyrefly | 0.002 / 0.072 | 0.026 / 0.124 | 0.114 / 0.136 |
| ty | 0.003 / 0.017 | 0.003 / 0.017 | 0.016 / 0.019 |
| Microsoft Pyright | 0.068 / 0.551 | 0.259 / 0.634 | 1.021 / 0.865 |
| basedpyright | 0.062 / 0.442 | 0.421 / 0.894 | 0.790 / 0.800 |
| Zuban | 0.002 / 0.059 | 0.016 / 0.053 | 0.058 / 0.069 |

Pyrefly with 0 / 1 / 2 / 4 threads took 0.038 / 0.037 / 0.040 / 0.039 s
respectively. To capture the measurements, add `--log-file=benchmarks.log
--log-file-level=INFO` to the pytest commands above.

## Native integration boundaries

- Pyrefly 1.5.3 advertises 23 token types and 19 modifiers. Pyrefly 1.4.0
  omits the full-stream provider, and the built-in fallback matches its wire
  order. In both versions, requesting syntax augmentation drops strings and
  operators. A method completion included its docstring and signature in the
  initial result. Stripping those fields and sending a resolve request returned
  the stripped item. [Pyrefly source](https://github.com/pyrefly-org/pyrefly/blob/1.5.0/pyrefly/lib/lsp/non_wasm/server.rs).
- Validated all four Pyrefly CLI switches at the 1.4.0 floor and on 1.5.3.
  The adapter now passes the color option and keeps launch switches out of
  `pyrefly.toml`. All 19 Pyrefly session tests passed on each version.
  With Sphinx parameter inference enabled, a string passed to a documented int
  parameter produced an error. Turning it off preserved an independent
  assignment error. Regex and mock-target diagnostics also responded to
  `ignore`, `error` and `hint` as configured. CLI filters selected just the regex
  diagnostic. [Pyrefly 1.5](https://github.com/pyrefly-org/pyrefly/releases/tag/1.5.0).
- ty's 17-type, 5-modifier legend includes `escapeSequence` from ty 1.1.
  An escaped newline produced wire bit 4 and normalized to existing canonical
  bit 19. ty's optional preview `project-manager` table accepts `script`
  from 0.0.106 and `project` from 0.0.110. Both fields accept `uv` or `none`.
  [ty 1.1](https://github.com/astral-sh/ty/releases/tag/1.1.0),
  [configuration source](https://github.com/astral-sh/ruff/blob/9d55a798c9d4befec504ca24840ae571cca393d8/crates/ty_project/src/metadata/options.rs).
- Both ty import-rule aliases suppressed a missing import while preserving an
  assignment error. The underscore spelling left both diagnostics. The 0.0.84
  floor honored the older rule name. Return inference set to `always` also
  caught an invalid assignment from an unannotated function. After an imported
  file changed on disk, a pooled server kept the former type. A fresh process
  observed the new type. Explicit workspace folders alone do not install a watcher.
- Zuban still skips value-constrained TypeVar bodies and unused ignores.
  The same error in an upper-bounded function and at module scope was reported.
  Disabling language services and type checking removed advertised providers.
  Direct diagnostic, hover and completion requests continued to return results.
  Zuban's legend has 23 types / 8 modifiers. basedpyright's has 15 / 9.
  [Zuban release](https://github.com/zubanls/zuban/releases/tag/v0.11.2).

The full native suite passed **252 tests**, including the new version-dependent
diagnostic check for pooled sessions. All five distributions diagnosed an
assignment guarded by `sys.version_info >= (3, 13)` only in the session
configured for Python 3.13. The separate Microsoft run passed **35 tests**.
No skips or expected failures on Linux. Pyright, Ruff lint and format checks,
wheel/sdist builds, and an isolated wheel installation passed. Generated schemas,
canonical token indices and server compatibility floors are unchanged.

The nine README-linked public pages passed 24 local link/anchor checks and
27 external URL checks. Verified the Pyrefly and ty quickstarts, low-level
Pyrefly definition lookup, the ty normalized tokens example, and a Pyrefly
migration dry run with an existing Pyright config. basedpyright's npm package
provides the required `pyright-langserver` executable. Its PyPI wheel exposes
`basedpyright-langserver`. The fork's maintainer has switched to maintenance
mode. [Maintainer announcement](https://detachhead.codeberg.page/workproperly/blog/2026/11/24/the-state-of-python-type-checking-and-the-future-of-basedpyright/).

## Browser refresh

Updated Monaco 0.57.0 → 0.58.0, Vite 8.3.8 → 8.4.2, vscode-jsonrpc 10.0.0 →
10.0.2 and vscode-languageserver-protocol 3.18.5 → 3.18.7. The npm override
now requires DOMPurify 3.5.0 or newer and the lock resolves 3.5.1. Browser
basedpyright remains at 1.40.2. Both npm audit and npm outdated returned clean
after a fresh npm ci. [DOMPurify advisory](https://github.com/advisories/GHSA-hrxw-jjj6-2g2j).

Pinned the Pyrefly 1.5.3 WASM archive and ty 1.4.0 source archive to upstream
release digests. The Node smoke test now passes bytes directly to Pyrefly’s
WASI initializer. The playground loads the WASM next to the JavaScript glue.
It starts on Pyrefly and presents ty next.

| Archive | SHA-256 |
|---|---|
| Pyrefly 1.5.3 `pyrefly-wasm.tar.gz` | `7c39a3343c6923f5b478dabc61e6ff64d5c4aed95a9e490eed291dd40b7193f7` |
| ty 1.4.0 `source.tar.gz` | `ec6072d6676c45b2d7fec36f029702cc55528756598bf01435a1feb14db47654` |

Node 24, wasm-pack 0.15.1 and Rust 1.100.0 built ty. Both real WASM smoke
tests passed, and the production build contained both engines at the configured
Pages base path. With Playwright 1.66.0 and Chromium 160.0.8195.19, diagnostics,
hover and error clearing passed through six selections across all three
engines. Rapid switching preserved the last choice. Vite's existing Monaco
bundle-size warning remains.

A hover immediately after replacing the example used to describe the deleted
`def` keyword. The editor now submits pending text before the hover request.
A browser test holds diagnostics open and verifies the returned hover describes
the latest edit. Removing the fix reproduces the stale read in that test.
A separate ty baseline fixture displayed the matched diagnostic as a Monaco
hint and retained an error for the independent failing assignment.

## Publication

[PR #72](https://github.com/Mazyod/lsp-python-types/pull/72) merged as
`83224b0` after the six Python 3.12–3.14 × Microsoft Pyright/basedpyright
jobs and lint/type checking passed. The same checks passed on the merge.
[PR tests](https://github.com/Mazyod/lsp-python-types/actions/runs/48825668487),
[PR lint](https://github.com/Mazyod/lsp-python-types/actions/runs/48825668574),
[main tests](https://github.com/Mazyod/lsp-python-types/actions/runs/48825943546),
[main lint](https://github.com/Mazyod/lsp-python-types/actions/runs/48825943435).

The new typed backend options warranted a minor version bump. The existing
[publication workflow](https://github.com/Mazyod/lsp-python-types/actions/runs/48826175365)
tagged `c70e199` as v0.27.0. The release notes cover the ty 1.0 milestone,
Pyrefly setup and backend selection. The published README matches the
repository copy. [PyPI](https://pypi.org/project/lsp-types/0.27.0/),
[GitHub release](https://github.com/Mazyod/lsp-python-types/releases/tag/v0.27.0).

Downloaded the PyPI wheel and source distribution and compared their SHA-256
values to both registries. The GitHub release includes both attestations.

| File | SHA-256 |
|---|---|
| Wheel | `81ff372dc79410ea8b7d4934df7b47f8e90c1c704bf50b3571964ebfac825774` |
| Source | `71a658b6bf2f027d016bab4f250cce28ef616d96af54b98cd31d2da3bffd4f14` |

Installed `lsp-types[pyrefly,ty,zuban]==0.27.0` from PyPI in a fresh
environment. All five distributions reported the assignment error, supplied
hover, and cleared diagnostics after an edit. Every distribution that supplies
a token legend returned normalized tokens. GitHub marked Dependabot alert #39
fixed after merge and reported zero open alerts.

## Deployment

The [Pages workflow](https://github.com/Mazyod/lsp-python-types/actions/runs/48825943613)
deployed the merge commit. Downloaded its artifact (ID 16545855630, ZIP SHA-256
`c0885c1a67076cc92a25563ae2a7a9d9838ea40473fe8f237db492d9ac8219c6`).
All 101 regular files matched the deployed bytes over HTTPS, including Monaco’s
workers and language bundles. The entry bundle uses the configured base path
and basedpyright 1.40.2 worker.

| Engine | Deployed WASM bytes | SHA-256 |
|---|---:|---|
| Pyrefly 1.5.3 | 15,649,475 | `860d4d77830a06b72bb165ec114575c2f3f4674581d6f429628e89308ddab038` |
| ty 1.4.0 | 22,756,381 | `6e6b131f96d44ae6733a28140408e0737ddf3569819660fd131c5d2afc0ab9c5` |

Ran `browser.test.mjs` against [live HTTPS](https://mazyod.com/lsp-python-types/).
Pyrefly was selected on load. Diagnostics, immediate hover, edit clearing and
rapid switches passed across Pyrefly, ty and basedpyright with no page or console
errors. The release tag also passed all 252 native tests, type checking and
Ruff lint/formatting before this close-out.
