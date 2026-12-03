---
name: granita
description: Bootstrap an iced GUI project with granita hot-reload wiring, then iterate on it normally. Use when the user wants to "build an X using iced", "start a new granita project", or "prototype a UI" and they're ready to begin from a fresh prompt. The skill handles project scaffolding (cargo new --lib + crate-type, granita init, cargo-granita-mcp wired into Claude Code), then steps back so the user describes what to build.
disable-model-invocation: true
argument-hint: "[optional: short description of what to build]"
---

# /granita

Two-step skill. Step 1: detect cwd state and bootstrap. Step 2: hand the
build over to the user (or, if `$ARGUMENTS` is provided, treat it as the
build request and proceed straight into Step 2's iteration mindset).

## Adaptability

If the project layout doesn't match what's described below — different OS,
no `~/projects/granita` checkout, custom MCP config path — adapt and tell
the user. Don't silently skip; propose what you're doing differently.

## Step 1 — Detect state, bootstrap if needed

Run the checks in order. At each branch, take the indicated action.

### Check A: Is cwd a Cargo project?

```bash
test -f Cargo.toml
```

- **Yes** → record cwd's package name (from `cargo metadata --no-deps`).
  Proceed to Check B.
- **No** → ask the user the project name via `AskUserQuestion` (header
  "Project name", a free-text default like `chess` or `tic-tac-toe`).
  Then `cargo new --lib <name>` from cwd. `cd <name>`. Proceed to Check B.

### Check B: Is granita configured?

Read `Cargo.toml`. Granita is configured iff ALL of:
- `[dependencies]` (or `dependencies.granita`) declares `granita` **with
  `features = ["mcp"]`**
- `[lib]` has `crate-type` containing `"dylib"`

If both hold → proceed to Check C.

If either is missing → `cargo +dev granita init --with-mcp` from inside
the package dir (add `-y` for a non-interactive run; it confirms each
source rewrite otherwise). This is the canonical patch that adds the
granita dep (with `features = ["mcp"]`), sets
`crate-type = ["lib", "dylib"]`, adds `granita-build` as a build-dep with
a `build.rs` that calls `granita_build::scan()`, sets `[profile.dev]
rpath = true` + `prefer-dynamic` in `.cargo/config.toml`, and (when iced
is already patched to a git/path source) expands that `[patch]` to cover
iced's sibling crates. For a fresh `cargo new --lib` it also scaffolds the
`src/lib.rs` app (+ `granita::previews!()`) and a `src/main.rs` with the
`#[granita::app] fn main() { iced::application(...).run() }` binding form;
an existing `main.rs` is left for you to annotate.

**Why `--with-mcp`:** the `mcp` feature gates granita's
`granita_host_run_for_shim_mcp` C-ABI entry, which the `cargo-granita-mcp`
shim dlsyms into the user dylib at runtime. Without the feature,
running under `cargo granita-mcp serve` fails with a clean "symbol
missing" error — but the skill should preempt that by opting in here.
The feature transitively pulls `rmcp` into the user's link; users who
want a lean non-MCP granita project can drop the flag and remove
`features = ["mcp"]` from the dep by hand.

Confirm `cargo +dev check -p <pkg>` is clean before continuing.

### Check C: Is cargo-granita-mcp installed and registered?

- `test -x ~/.cargo/bin/cargo-granita-mcp` — if missing:
  - Locate the granita repo. Default: `~/projects/granita`. If absent,
    ask the user.
  - `cargo +dev install --path <granita-repo>/crates/granita-mcp --force`
    (the `+dev` shim is already nightly — no `RUSTUP_TOOLCHAIN=` prefix).

- Register the server with `cargo granita-mcp init --claude` from the
  package dir — it writes `<package-dir>/.mcp.json`, resolving the absolute
  binary path / package / cwd and merging with any existing servers
  (backs up the old file). Plain `cargo granita-mcp init` auto-detects
  `.claude` / `.codex` markers and writes both. Claude Code reads
  project-scoped `.mcp.json` on session start and launches the granita MCP
  server, which opens the iced viewer alongside the rmcp stdio server. The
  written entry:

  ```json
  {
    "mcpServers": {
      "granita": {
        "command": "/Users/<user>/.cargo/bin/cargo-granita-mcp",
        "args": ["granita-mcp", "serve", "-p", "<pkg>"],
        "cwd": "<abs-package-dir>",
        "env": { "RUSTUP_TOOLCHAIN": "dev" }
      }
    }
  }
  ```

  The `RUSTUP_TOOLCHAIN: "dev"` pin makes the daemon build with the same
  forked nightly the workspace uses. (Hand-writing the JSON via the Write
  tool also works, but `init` resolves the abs paths for you.)

  > **Native `-sys` deps (zstd, native-tls, …):** the cascade-dylib build
  > promotes native `-sys` crates to dylibs and can fail to link their
  > bundled C symbols (`Undefined symbols … _ZSTD_*`) under `cargo granita
  > run` / the MCP serve. If that hits, point the crate at the system
  > shared lib via the project `.cargo/config.toml`, e.g.
  > `[env]` ⇒ `ZSTD_SYS_USE_PKG_CONFIG = "1"` — it reaches every cascade
  > build, including the MCP-spawned one.

### Check D: Ready to build

End Step 1 with a short status block that **directly asks the user to
press Cmd+R** to reload Claude Code. The reload is the trigger that
makes `.mcp.json` take effect — without it, the granita MCP server
doesn't start, the viewer window doesn't open, and the
`mcp__granita__*` tools stay invisible. Phrase it as a request, not a
mention. Use a callout or bold so it isn't lost in the status block.

Template:

> Project ready at `<path>`. **Please press Cmd+R now to reload Claude
> Code** (or quit + reopen this session) so the new `.mcp.json` takes
> effect — that boots the granita MCP server, opens the iced viewer
> with hot reload, and enables the `mcp__granita__*` tools. If you'd
> rather launch the viewer manually instead, run
> `cargo +dev granita run -p <pkg>` in your own terminal (or type
> `! cargo +dev granita run -p <pkg>` into the Claude Code prompt — the
> `!` prefix runs it in your shell so it has TTY + WindowServer
> context). What do you want to build?

> **Critical — never launch the viewer via Claude's Bash tool.**
> Backgrounded GUI subprocesses on macOS have no
> WindowServer/Activation Services context, so `cargo granita run`
> exits silently with code 0 and no window opens. The failure is mute
> and confusing; route the launch through MCP-on-reload, the user's
> terminal, or the `!` prefix instead.

If `$ARGUMENTS` was provided at invocation, treat it as the build
request and move into Step 2 — don't block waiting for the reload, the
user can Cmd+R alongside your edits and the next session picks up the
viewer. Step 2's philosophy already assumes MCP tools may not be live;
that's fine.

## Step 2 — Iterate

### Granita mental model (internalize before editing)

A granita user crate splits responsibilities:

- **`src/lib.rs`** — the application. Define your `State` struct, a
  `Message` enum, `fn update(&mut self, m: Message) -> Task<Message>`, and
  `fn view(&self) -> Element<Message>` (plus `new`/`boot`, `title`, `theme`,
  `subscription` as the chain needs), and `pub use` them. Add
  `#[granita::preview]` functions here for widgets to iterate on in isolation
  (each reloads independently of the app), and call `granita::previews!();`
  once at lib root — it emits the registry the host + MCP read. See
  **Previews** below for the function forms and attribute args.
- **`src/main.rs`** — the app entry. `#[granita::app]` annotates **`fn main()`**
  (not a struct), whose body terminates in an inlined `iced::application(...)`
  (single-window) or `iced::daemon(...)` (multi-window) builder chain ending
  in `.run()`:

  ```rust
  use my_crate::App;

  #[granita::app]
  fn main() -> iced::Result {
      iced::application(App::new, App::update, App::view)
          .title(App::title)
          .run()
  }
  ```

  The macro CAPTURES that chain (boot/update/view + `.title`/`.theme`/`.font`/
  `.settings`/…) for the registry, so the builder call must appear lexically
  in `main`'s body — not behind a wrapper fn.

Three things that bite real apps (all from the capture model):

- **Setup that must run every launch** (logger, a TLS crypto provider, …)
  can't live only in `main`: under `cargo granita run` / the MCP host, the
  host drives the app and `main` never runs. Put such init in your boot fn
  (`App::new`) so it fires on both paths.
- **Custom Theme:** if your `Element` is a type alias hiding a non-`iced::Theme`
  (common in real apps), annotate `#[granita::app(theme = my::Theme)]` — the
  macro can't see through aliases. Previews then inherit it by default.
- **Lib-scope:** the captured tokens re-emit at lib root, so the names they
  reference (the app type, and `Message` when a custom Theme is set) must
  resolve there — `use my_crate::app::{App, Message};` in lib.rs if they live
  in a submodule.

The reload contract: edits trigger a workspace rebuild; on success granita
shadow-copies the new dylib, dlopens it, migrates `State` across the boundary
via `Box<dyn Any + Send>`, and re-renders. Rename fields freely — granita
migrates structurally-compatible state and falls back to `Default` for
incompatible shapes.

### Previews — capabilities & how they take args

`#[granita::preview]` registers a function as an independently-reloadable
widget you pull up from the viewer's `Preview…` pick_list, isolated from the
running app. Three forms, by how the function takes its state:

| Form | Shape | Use when |
|---|---|---|
| Zero-arg | `fn foo() -> Element<'_, M>` | a static / self-contained widget, no state |
| Shared-ref | `fn foo(s: &S) -> Element<'_, M>` | a stateful widget; `S` is migrated across reloads |
| Owned `Copy` | `fn foo(flag: bool) -> Element<'_, M>` | a `Copy` param (bool, `Copy` enum, int) passed by value — preview the *same* fn your app calls, directly |

The return must be `iced::Element<'_, M>` (a type alias hiding a custom Theme
is fine — see **Theme**). Owned args require `S: Copy` (rustc enforces it at
the generated deref); use `&S` for non-`Copy` / borrowing state.

**State + `Default`.** A one-arg preview owns an `S` instance, migrated across
reloads like the app. It comes from `state = EXPR`; **omit it and granita uses
`<S as Default>::default()`.** So `fn foo(c: &Counter)` with no `state =`
previews `Counter::default()`; `#[granita::preview(state = Counter { n: 42 })]`
seeds a specific one. Same for owned `Copy`: bare `fn foo(flag: bool)` defaults
to `false`.

**Interactive vs passive.** A one-arg preview is *interactive* when its state
type has an inherent `S::update(&mut self, M) -> …` — granita auto-detects it
(no attribute needed) and routes clicks / keys / MCP input through it, mutating
the live state. No `update` method ⇒ *passive* (renders, doesn't react).
Override with `update = <fn(&mut S, M) -> Task<M>>`; add
`subscription = <fn(&S) -> Subscription<M>>` for time- or stream-driven
previews. Zero-arg previews are always passive.

**Theme.** Previews **default to the app's theme** — if
`#[granita::app(theme = my::Theme)]` declares one, a bare `#[granita::preview]`
whose view returns that theme's `Element` just works, no annotation needed.
Override per preview with `theme = some::Theme`; opt back to the stock
`iced::Theme` with `theme = iced::Theme`. (The macro can't see through a type
alias to detect a custom Theme, which is why the app-theme default and the
explicit `theme =` exist.)

**Parameterized previews (`name` + `bind`).** To register several previews of
one helper with different fixed args, stack annotations:

```rust
#[granita::preview(name = "editing", bind = (true))]
#[granita::preview(name = "viewing", bind = (false))]
fn home_toolbar(customizing: bool) -> Element<'_, Message> { … }
```

Each becomes its own pick_list entry, auto-grouped under the helper's name. The
`bind` tuple's arity must match the fn's args, and bind values must be
`'static` (literals, `Copy` enum variants — a borrowed `String` fails).

**Other attribute args:** `group = "..."` (sidebar grouping; stacked `bind`
previews auto-group), `no_snapshot` (skip the `cargo granita screenshot`
capture), `snapshot_size = (W, H)` (override the default headless render size).

**Daemon viewer note.** For an `iced::daemon` app the pick_list is **per
window** — pick a preview into one window while the daemon keeps running in the
others; a Close button returns that window to the live app.

### Iteration philosophy — DO NOT spam screenshots

The user is watching the live viewer. Hot-reload on save means visual
feedback is already happening — they see the change before you do.
Behave like a normal Claude Code session:

- **Edit code, save, move on.** Trust the build. The compiler tells
  you about type errors; you don't need to round-trip through MCP for
  every edit.
- **Reach for `mcp__granita__*` tools only when needed.** Specifically:
  - You can't reason about the visual outcome from the code alone
    (subtle layout, color contrast, font sizing).
  - The user asks "how does it look?" or "check the output".
  - A reload reported a build failure and you want structured errors.
  - You need to drive a specific interaction and observe its effect
    (e.g., "click reset and confirm the board clears").

### MCP tool reference

When you DO reach for them:

- `mcp__granita__granita_wait_for_reload(timeout_ms: 8000)` — block until
  next reload completes. Returns `Ok` / `BuildFailed { error }` /
  `TimedOut`.
- `mcp__granita__granita_screenshot_app()` — render the
  `#[granita::app]` entry to PNG.
- `mcp__granita__granita_screenshot_preview(mod_path, name)` — render a
  specific preview. The `mod_path` uses `::` separator
  (`foo::bar::widget`).
- `mcp__granita__granita_list_previews()` — enumerate registered
  previews + the app.
- `mcp__granita__granita_status()` — current reload state +
  `last_error`.
- `mcp__granita__granita_get_errors(kind)` — fetch the structured
  error buffer; `kind` is `compile` / `runtime` / `reload` or null for
  all.
- `mcp__granita__granita_check()` — build-check the workspace without a
  full reload; returns structured compile errors. Cheaper than a
  save→reload round-trip when you just want to know whether it compiles.
- `mcp__granita__granita_reset()` — clear preview state (same path
  as the toolbar Reset button). Reach for this when a preview is
  wedged in a bad state and you want to start fresh.
- `mcp__granita__granita_click(target, x, y)` /
  `granita_type_text(target, text)` /
  `granita_press_key(target, key)` — drive synthetic input on a LIVE
  preview instance. `target` is `"app"` or `"preview://<mod>/<name>"`.
  After driving input, the preview's `State` reflects the mutation;
  the next screenshot shows the result.
- `mcp__granita__granita_do(target, actions)` — run a SEQUENCE of input
  actions (click / type / key) against one target in order, threading the
  widget state between them. One call for a multi-step interaction instead
  of N separate click/type round-trips.
- Resources (read via `mcp__granita__*_read_resource` or the Claude
  Code MCP UI): `granita://manifest.json`,
  `granita://preview/<mod>/<name>.png`, `granita://app.png`. Read these
  when you want a snapshot rather than driving a tool.

Don't mix tool calls into every turn. Use them deliberately.

### iced patterns to know

- `State + Message + update + view` is the Elm-architecture core iced
  uses. Updates return `Task<Message>` so async work composes naturally.
- Widget builders: `text(...)`, `button(...)`, `column![...]`,
  `row![...]`, `container(...)`, `Space::new(...)`. Default to
  `iced::widget::*`. Prefer iced shorthand helpers: `center(content)`
  over `container(content).center_x(Fill).center_y(Fill)`;
  `container::background(color)` over the Style literal.
- `#[granita::app]` goes on `fn main()` and captures the
  `iced::application(boot, update, view).…run()` (or `iced::daemon(...)`)
  chain; your `boot`/`update`/`view` (e.g. `App::new`/`App::update`/
  `App::view`) live in lib.rs. See the mental model above and
  `examples/counter`.

### Forbidden patterns inside granita user crates

- `unwrap()` in `update` / `view` — these run inside the reload pipeline.
  Use `match`, `let Some(x) = ... else { return ... };`, or
  `expect("invariant: ...")` with a load-bearing reason string.
- Holding non-`Send` types in `State` — the reload pipeline migrates
  state via `Box<dyn Any + Send>`.
- Storing widget handles or `Element` references in `State` — iced
  rebuilds the element tree on every render; persisting it across
  renders breaks the lifecycle.
- Hiding the `iced::application(...)`/`iced::daemon(...).run()` call behind
  a wrapper fn — `#[granita::app]` captures it lexically from `main`'s body,
  so a wrapper leaves the captured chain empty (compile error). Inline it.

### Acceptance test

A fresh `/granita` invocation followed by "build me a tic-tac-toe board
with click-to-mark and a reset button" should produce a working app in
a small number of exchanges. The board should render as a 3×3 grid;
clicks should alternate X/O; the reset button should clear state. The
user verifies in the live viewer; you don't need MCP screenshots
unless they ask.

## Notes

- `.mcp.json` is project-scoped and works identically on macOS, Linux,
  and Windows — Claude Code reads it on session start regardless of OS.
  The OS-specific quirk is the manual viewer launch path: on macOS, GUI
  processes need WindowServer access, so `cargo granita run` must run
  from the user's terminal (or via the `!` prefix in Claude Code) — not
  from Claude's Bash tool.

- If the user's `~/projects/granita` checkout is on a different branch
  (not `master` and not a feature branch they intend to use), surface
  that — they may want to checkout `master` before running the
  install command in Check C.
