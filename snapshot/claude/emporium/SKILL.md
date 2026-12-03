---
name: emporium
description: Build, package, and publish flow for inboard-ai extensions (.empkg) using cargo component, cargo emporium, and cargo shopkeep. Use when building, packaging, or publishing an extension under ~/projects/inboard-ai/extensions, editing a manifest.toml, or debugging the registry/publish pipeline.
---

# inboard extension build → package → publish flow

Extensions live in `~/projects/inboard-ai/extensions/<name>` (note: `~/inboard-ai` is a
symlink to `~/projects/inboard-ai`). Each extension is a **separate local-only git repo
with no remote — commit, never push**. Each is a WASM component implementing the
`data-extension` world from `crates/emporium/wit/extension.wit`, with a vendored copy at
`<ext>/wit/extension.wit`.

## Tooling

| Tool | Role | Install |
|---|---|---|
| `cargo component` | builds the wasm32-wasip1 component | `cargo install cargo-component` |
| `cargo emporium` | packages `.empkg` archives (CLI at `crates/emporium/cli`) | `cargo install --path crates/emporium/cli` |
| `cargo shopkeep` | registry client: publish/yank/list/info | `cargo install --path shopkeep/cli` |

Registry: `https://extensions.inboard.ai`. Auth: `cargo shopkeep login --registry <url> --token <token>`,
done ONCE per machine; after that, `publish` needs no flags (it reads the stored default
registry + token). Credentials live in the platform config dir — macOS:
`~/Library/Application Support/shopkeep/` (`default_registry` + `tokens`, keyed by domain);
Linux: `~/.config/shopkeep/`. (NOT `~/.inboard/publish_tokens` — that path never existed.)

**If publish fails with "pass --registry or run `cargo shopkeep login` first"**, the CLI
could not read a stored token. On a machine that has published before, the usual culprit is
a sandboxed Bash blocking reads of the config dir (it's outside the project) — rerun with
permissions rather than re-authenticating. If genuinely not logged in, have the user run
`! cargo shopkeep login --registry https://extensions.inboard.ai --token <token>` themselves
so the token stays out of the transcript.

## The pipeline (run in the extension directory)

```bash
rm -f src/bindings.rs                            # generated noise, never committed
cargo component build --release                  # or: cargo emporium build
cargo emporium package                           # -> <id>-<version>.empkg
cargo shopkeep publish --package <id>-<ver>.empkg
```

### Publishing a new version — bump checklist

The version lives in THREE places; sync all of them or the registry and the component
will disagree:

1. `manifest.toml` → `[extension] version` (names the `.empkg`; registry-immutable)
2. `src/lib.rs` → `get_metadata()`'s `version` string (what the loaded component reports)
3. `examples/sample/build.rs` → the hardcoded `<id>-<version>.empkg` path (or the sample
   loads a stale package)

Then build → package → publish as above. Registry never overwrites: same-version publish
is a 409, so every content change needs a bump.

Batch helper for build/package across extensions (never publishes):
`~/projects/inboard-ai/extensions/xt.sh` — `./xt.sh build|package|both|clean|list [ext ...]`.

Quality gates before committing: `cargo +nightly fmt --check` and
`cargo component clippy --release -p <crate>`.

## Key facts

- **`cargo emporium package` never builds.** It reads `manifest.toml`, validates the wasm
  at `[component] entry`, and archives. Safe to call from build scripts (no cargo lock).
  Sharp edge: after a FAILED build it silently packages the stale wasm from the previous
  successful build — check the build's exit status before trusting the `.empkg`.
- **`.empkg` name comes from `[extension] id`, not the folder/crate name**
  (folder `xt-alphav`, crate `xt-alphav` → `alphavantage-0.4.0.empkg`).
- **Versions are immutable.** A 409 on publish means bump `version` in `manifest.toml`
  and rebuild. Pre-check with `cargo emporium check --registry <url>` (exit 0 = available).
- `cargo emporium validate` checks manifest + wasm without packaging.
- `cargo shopkeep yank --id <id> --version <x.y.z>` removes a version; if it was the only
  one, the whole extension disappears from the registry.
- Local install dir for testing in the app:
  `~/Library/Application Support/ai.inboard.inboard/extensions/`.

## manifest.toml essentials

```toml
[extension]
id = "sql"            # kebab-case, 2-64 chars; becomes the package name
version = "0.4.0"     # semver, immutable once published
name = "SQL"
description = "..."
author = "inboard"
features = ["..."]    # bullet list shown in the store

[component]
entry = "target/wasm32-wasip1/release/xt_sql.wasm"
world = "data-extension"
emporium = "0.4.0"    # protocol version (0.4.0 since the node-tag WIT change, 2026-07)

[config]
schema = '<JSON Schema string for extension config>'

[capabilities]
network = true
```

- **Static catalog**: declare `[[data_sources]]` + `[[data_sources.columns]]`
  (`name`, `alias`, `dtype` ∈ `string|number|integer|boolean|date`); `alias` is the Arrow
  field name the host aligns by.
- **Dynamic catalog** (e.g. sql): no `[[data_sources]]`, no `[[tools]]` — the host
  enumerates at runtime via `is_catalog_dynamic` / `list_sources` / `browse` /
  `output_schema`.
- `[package]` (checksum, size, created_at) is auto-written by `package` — never hand-edit.

## Guardrails

- **Publishing is a live-marketplace mutation — confirm with the user before every
  `cargo shopkeep publish`.** No exceptions.
- Extension repos: conventional commits, no `Co-Authored-By`/Claude trailers, no push.
- `.empkg` and `.env` (credentials) must be gitignored; commit `.env.example` instead.
- Wasm builds of shared core crates: use `--no-default-features` to keep hyper/native
  deps out of the graph.
- Sample harnesses (`examples/sample`, `cargo run -p sample`) build the guest into an
  isolated `target/guest` target-dir to avoid the nested-cargo workspace lock deadlock,
  then package and drive `list_sources → browse → output_schema → fetch` against creds
  from a gitignored `.env`.

## Deeper reference

- `~/inboard-ai/docs/PACKAGE.md` — full `.empkg` + manifest.toml reference
- `~/inboard-ai/docs/PUBLISH.md` — auth, publish, yank, token troubleshooting
- `~/inboard-ai/extensions/DATA_PROVIDER_MIGRATION.md` — migration playbook for the
  remaining stub extensions
- `crates/emporium/docs/ui-data-capability-protocol.md` — dynamic catalog / browse protocol
