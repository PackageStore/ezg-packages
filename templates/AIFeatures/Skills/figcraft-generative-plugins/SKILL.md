---
name: figcraft-generative-plugins
description: "Create or change a FigCraft plugin or widget: a sandboxed WebAssembly module (Rust, `figcraft-plugin-sdk`) with a `figcraft-plugin.json` manifest, commands with parameter forms, panels, settings and canvas widgets, imported and run with the `plugin.*` and `widget.*` commands. Use when the user asks to create, author, fix or extend a plugin, a generator, a tool or a widget for FigCraft or `.figcraft` files: 'make a FigCraft plugin', 'FigCraft widget', 'a FigCraft tool that generates...'. FigCraft counterpart of figma-generative-plugins; for Figma `create_generative_plugin` use figma-generative-plugins."
disable-model-invocation: false
---

# figcraft-generative-plugins

FigCraft has **no hosted generative-plugin service**: no `create_generative_plugin`, no account plugin library, no plan keys, no versions kept by a server, no "try it" link, and no JavaScript plugins (`code.ts` / `ui.html` / the Figma Plugin API do not run). Its plugins are **WebAssembly modules** that act on the document only through FigCraft's own commands, with a JSON manifest, built locally (Rust and the FigCraft plugin SDK) and imported into FigCraft. They run in the desktop app and in the headless MCP engine alike. A plugin can show a **panel** of fields and buttons (FigCraft draws it), keep **settings**, and draw a **widget** (a layer on the canvas with clickable parts, editable fields and a property menu).

Load `ezg-figcraft-bridge` and `figcraft-use` first. The full plugin guide (manifest fields, permissions, ABI, panel spec, widget description, limits, the Rust SDK): [references/figcraft-plugins.md](references/figcraft-plugins.md). Read it before writing a plugin.

Tested on FigCraft 0.18.1 headless: `plugin.import` with an inline manifest and module, `plugin.list`, `plugin.run` (returns `{output, logs, calls, fuel, panel}`); a manifest without `name` and a module without an exported `memory` are refused with a clear error.

## Preflight

- **Toolchain (required).** Every plugin task needs Rust (`cargo`, in `~/.cargo/bin`, on the zsh PATH through `~/.cargo/env`) with the `wasm32-unknown-unknown` target, and the FigCraft source at the app's version in `~/.local/share/figcraft-src` (`git clone --depth 1 --branch v<app version> https://github.com/storytold/figcraft ~/.local/share/figcraft-src`; the SDK is `plugins/sdk`, the examples `plugins/examples`). Before the first step check all three: `cargo --version`, `rustup target list --installed | grep wasm32-unknown-unknown`, `ls ~/.local/share/figcraft-src/plugins/sdk`. A missing piece is installed with those same commands (`rustup target add wasm32-unknown-unknown`; the clone); the owner approved this toolchain as required.
- **Fit.** A plugin can only call FigCraft commands, within its manifest permissions. It has no network, no file system, no clock and no randomness (seed your own generator from a parameter). It cannot run other plugins, touch other documents, undo, or open dialogs. It can offer one file to save (`permissions.saveFile`, API 4). A request that needs a web API or local files is not a plugin: offer a script that drives the MCP tools or `figcraft-cli run` instead.
- **Secrets:** never in plugin source or settings; there is no network anyway.
- **UI:** every plugin needs a clear primary action. A command with `params` gets a form for free; richer UI is a panel (API 2); a persistent on-canvas tool is a widget (API 3+).

## Create workflow

1. **Product contract.** What it does, its inputs (parameters or panel fields with bounds and defaults), what it creates or changes, what it says when the selection is wrong. Ask one short question only if the core behaviour is ambiguous.
2. **Pick the API level:** 1 (commands and forms), 2 (panels, settings), 3 (widgets), 4 (widget fields and menus, saving a file), 5 (panels from widgets), 6 (lines and SVG in widgets). Ask for the lowest that does the job.
3. **Scaffold** a crate next to the SDK's examples or anywhere (`Cargo.toml` with `crate-type = ["cdylib"]`, `figcraft-plugin-sdk = { path = "<clone>/plugins/sdk" }`, the release profile from the guide), `src/lib.rs` with `entry!(run)`, and `figcraft-plugin.json` (`id` reverse domain, `name`, `version`, `main`, `api`, `permissions.access` read or write, `permissions.commands` allowlist, `commands` with `params`). Start from the closest example: `tidy-names` (commands, forms), `swatch-grid` (panel, settings, creation), `counter` (widget), `export-names` (save a file).
4. **Write the logic** with `call("<command>", &json!({...}))` for every document action. Find commands and their params with `list_commands {filter}` or `.claude/skills/ezg-figcraft-bridge/references/commands.txt`. Keep pure logic in plain functions and unit-test it with `cargo test` (host calls fail outside WebAssembly, by design).
5. **Build:** `cargo build --release --target wasm32-unknown-unknown`, then put the `.wasm` beside the manifest under the name `main` gives.
6. **Import and run:**
   - MCP: `run_command plugin.import {path: "<abs>/figcraft-plugin.json"}` (or `{manifest, wasm: <base64>}`), then `plugin.run {id, command?, params?}`. Read `output`, `logs` and errors. A panel: `plugin.ui {id}` reads it, `plugin.event {id, control, value?}` presses a button or sets a field, `plugin.close {id}`. A widget: `widget.insert {plugin, x, y}`, `widget.click {id, target}`, `widget.setText {id, field, value}`, `widget.menu {id, item, value?}`, `widget.list`.
   - Each run is one undo step; a failing run rolls the document back. Test on a scratch document or a saved copy.
   - In the app the plugin then sits in the **Plugins** menu; a development plugin is re-read on every run, so a rebuild needs no re-import.
7. **Verify** the result like any change: `get_node` and `screenshot` / `export` the layers it made.

## Update workflow

1. Find it: `plugin.list` (id, version, commands, permissions, path). Read its source and manifest before editing: they are the source of truth.
2. Keep existing commands, parameters, panel controls, settings keys and widget state keys unless the user asks to change them (widgets in saved files carry their state; renaming a key breaks them).
3. Rebuild; bump `version` when it will be published to a directory.

## Authoring rules

- **Bounded work.** Clamp counts and sizes from parameters. A run has 1,000,000,000 fuel, 64 MB, 100,000 host calls, 1,000 log lines: avoid quadratic work over the document; batch layer creation sensibly.
- **Selection and validation.** Check `input.selection` and return a clear `Err("Select ...")`; an `Err` rolls back and shows the message.
- **Placement.** Read `view.get` for the visible area when creating content; place it there or next to the selection, not at (0, 0) of a busy page.
- **Fonts and paints.** Set text and paints through commands (`text.create`, `node.set`); no font loading step exists.
- **Persistence.** Settings (API 2) for small preferences only; layer data with `node.set {props: {pluginData: {key: value}}}` (strings); a widget's state is its memory (at most 16 KB).
- **No destructive surprises.** Deleting or overwriting layers must be the plugin's stated purpose and visible in its UI.
- **Permissions.** Ask for `read` when the plugin only reads; list the commands it calls in `permissions.commands`.
- On a build error, fix the smallest thing and rebuild once; if it still fails, show the compiler output instead of rewriting the plugin again and again.

## Distribution

No public catalogue. A team shares plugins through its own `figcraft-server` plugin directory: `plugin.directory.publish {path, server: "ws://host:port/?key=..."}`, then others browse (`plugin.directory.list {server}`) and install (`plugin.directory.install {id, confirm: true, server}`) in Plugins > Manage plugins. Without a server, share the manifest folder (manifest + `.wasm`) and import it.

## Completion

Report the plugin `id`, `name`, `version`, API level, its commands and panel or widget, the folder that holds the manifest and module, the test run's output, and how to run it (Plugins menu in the app; `plugin.run {id}` over MCP). There is no try link.
