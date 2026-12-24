---
name: ezg-figcraft-bridge
description: Base skill for live work in FigCraft (the FigCraft desktop design app and its .figcraft files) over the FigCraft MCP server (figcraft-app / figcraft) and figcraft-cli. Covers installing FigCraft and figcraft-cli, connecting, files and tabs, inspecting, building with batch, archive hygiene, Live Collab, undo and versions, export and screenshots to verify, and moving existing Figma work into FigCraft. Use when the user says "FigCraft", "figcraft", "figcraft-cli", names a .figcraft file, or another figcraft-* skill sends you here. Not for Figma files: those use figma-bridge.
---

# ezg-figcraft-bridge

FigCraft is a native desktop design app (frames, auto layout, components and variants, styles, variables, prototypes) with its own `.figcraft` file format. Every menu item, panel action and shortcut is a **command** with an id and JSON params. The MCP server and `figcraft-cli` run those commands. This skill is the base for every `figcraft-*` skill; load `figcraft-use` next for the command rules and reference.

Facts (checked on `0.20.0`):

- App: `/Applications/FigCraft.app` (macOS) / `figcraft.exe` (Windows). CLI: `figcraft-cli` (716 CLI commands, 25 MCP tools).
- Key `0.20.0` additions: `icons.{libraries,download,search,insert}`, `design.{audit,fix,assert,rules}`, `component.createSet`, `library.relink`, `inspect.{designContext,compare,contrast}`, `file.exportAssets`, `text.{usedFonts,calculate}`, `image.vectorize`, `motion.*`, `responsive.*`, nested `node.create {children}`, and 6 new MCP tools (`design_context`, `export_assets`, `compare_design`, `component_mappings`, `sync_mappings`, `agent_folders`).
- FigCraft is alpha. `.fig` opens best effort; Figma REST file JSON opens well (see [references/from-figma.md](references/from-figma.md)).
- There is no JavaScript eval and no Plugin API. Plugins are sandboxed WebAssembly built from a Rust SDK (`plugin.*` commands). Agents work with commands.
- Download & install (free, open-source MIT/Apache-2.0): `https://github.com/storytold/figcraft/releases/latest` (website: `https://getartcraft.com/apps/figcraft`). Full macOS/Windows/Linux + MCP setup: [references/install.md](references/install.md).
- Upgrading FigCraft (stable releases, SHA256, smoke test): see [references/upgrading.md](references/upgrading.md).

## Install FigCraft & `figcraft-cli` (when missing)

**NEVER ask the user "tải FigCraft ở đâu?" or ask for a download link.** FigCraft and `figcraft-cli` are public GitHub releases at **`https://github.com/storytold/figcraft/releases/latest`** (website: `https://getartcraft.com/apps/figcraft`).

If `figcraft-cli` or the FigCraft app is missing on this machine:
1. **Install it directly** following [references/install.md](references/install.md):
   - **macOS:** download `figcraft-<v>-macos-universal.dmg` (→ `/Applications/FigCraft.app`) + `figcraft-cli-<v>-macos-universal.zip` (→ `~/.local/share/figcraft-cli/`, symlink `~/.local/bin/figcraft-cli`), verify `SHA256SUMS.txt`. (CLI-only option: `brew install figcraft-cli`.)
   - **Windows:** download `figcraft-<v>-windows-x64-portable.zip` (or `.msi` — both bundle `figcraft.exe` + `figcraft-cli.exe`), extract to `%LOCALAPPDATA%\FigCraft` and add to user `PATH`.
   - **Linux:** download `figcraft-<v>-linux-<arch>.{AppImage,deb,rpm,tar.gz,flatpak}` (`figcraft-cli` is bundled; AppImage runs `FigCraft.AppImage cli <args>`).
2. **Verify:** `figcraft-cli --version`.
3. **Register MCP:**
   - Attached (live app on port `7980`): `claude mcp add figcraft-app -s user -- figcraft-cli mcp --attach 7980` and launch the app with `--control 7980 [file.figcraft]`.
   - Headless (or Live Collab worker): add `figcraft` to project `.mcp.json` (`figcraft-cli mcp --headless --automation-read-root . --automation-write-root .`).
4. Only ask the user if OS permissions, admin rights, or a CLI session restart for `/mcp` genuinely require human action — and even then give the exact ready-to-run command + URL, never ask where to download.

## Rules

1. Agents reach live FigCraft only through its MCP tools (`figcraft-app` in Claude Code: `mcp__figcraft-app__*`; in `agy`: `call_mcp_tool` on `claude-ssot_figcraft-app`).
2. When `FigCraft` app or `figcraft-cli` is not installed yet, **install it from `https://github.com/storytold/figcraft/releases/latest`** (§ Install above) and register MCP instead of asking where to download. When binaries are installed and MCP tools are still missing or fail to connect after starting `--control 7980`, report which MCP server is missing/disconnected and wait for `/mcp` reconnect.
3. Never drive the FigCraft app, its control server (`--control <port>`), the screen, the mouse or the keyboard in place of the MCP tools. No AppleScript, System Events, or raw socket calls to the control port. Starting the app process is not driving it: when a task needs the app, start it yourself (`/Applications/FigCraft.app/Contents/MacOS/FigCraft --control 7980 [file]`).

Owner, verbatim: "thiếu mcp thì ping tao, đừng điều khiển chiếm quyền máy". / "ezg-figcraft-bridge "Do not start the app yourself" ở đoạn nào thế? vì sao lại có nó? tao thực sự tạo ra rule vô lý vậy á?"

The MCP tools `pointer`, `key` and `type_text` are canvas gestures inside FigCraft, not the OS mouse or keyboard. They are allowed, but use a command whenever one exists: commands are exact and one undo step each.

`figcraft-cli` file commands (`run`, `export`, `render`, `info`, `convert`, `commands`) read and write files on disk in their own process and touch no app. Skills use them for offline jobs on saved files (see CLI).

## Which server and CLI modes (0.20.0)

| Entry | Backend | Use for |
| --- | --- | --- |
| `figcraft-app` (registered at user level) | `figcraft-cli mcp --attach 7980` (`mcp__figcraft-app__*` in Claude Code; `claude-ssot_figcraft-app` via `call_mcp_tool` in `agy`) | Live work in the running FigCraft window on port `7980` |
| Plain `figcraft-cli mcp` (`0.20.0`+) | Auto-finds the open window while ArtCraft Launcher's AI agents switch is on; otherwise falls back to headless (confined by automation roots or `agent_folders`) | Preferred replacement as `--attach` is deprecated in `0.20.0` |
| Headless MCP (`figcraft-cli mcp --headless --automation-read-root <dir> --automation-write-root <dir>`) | In-process engine, no window; requires `--headless` and automation roots in `0.20.0` (not registered at user level by default) | Isolated multi-session MCP builds if a repo registers one |
| `figcraft-cli run` / `info` / `export` / `render` / `convert` | One-shot offline engine on a saved `.figcraft` file (`--in-place` required when `--out == --in`) | Batch scripts, audits, exports, CI checks |

- Standard control port is **`7980`** (matching `~/.claude.json` `figcraft-app`). If the app is not listening on `7980`, `figcraft-app` fails at start (`can't reach the FigCraft app at 127.0.0.1:7980`): start `/Applications/FigCraft.app/Contents/MacOS/FigCraft --control 7980 [file]`, then reconnect `/mcp` (`figcraft-app`). An app started with `--automation-*-root` cannot host a live session.
- Use one server per task. A headless process and the attached app do not share documents in memory.
- Deferred tools: in Claude Code load with `ToolSearch query="+figcraft"`; in `agy` call `call_mcp_tool` on `claude-ssot_figcraft-app` directly.

## Connect

1. `run_command {command: "doc.list"}` lists the open documents: `{index, id, name, path?, dirty, active}`.
2. Open a file with `open_file {path}` (absolute path). It returns the document summary and `opened.warnings`. A file already open returns its tab; `stale: true` means it changed on disk, then `open_file {path, reload: true}` (refused while the tab has unsaved changes).
3. New file: `run_command {command: "file.new", params: {name}}`; see `figcraft-create-new-file`.
4. Pass `document: <id>` on any tool to act on a file that is not in front. `id` comes from `doc.list`; it is **not** the tab `index` (they drift apart as soon as a template or board opens).

Headless documents live in memory until `save_file`. A restarted server starts empty: reopen the file from disk.

## Fast path

1. **Read first.** `inspect_document {depth: 1, fields: ["name","type"]}` for pages and top frames; `run_command` `page.list`, `component.list`, `style.list`, `variable.list` for the file's inventory.
2. **Build** a new tree with one `batch`: `node.create` steps (with optional nested `children`) linked by `as` and `{"$ref": name}`. Atomic by default.
3. **Edit** with `set_properties {ids, props}` or `run_command` / `batch` with the matching command (`list_commands {filter}` finds it).
4. **Verify** with `get_node {id, depth, fields}` for structure and `screenshot {ids}` for the look.
5. **Save** with `save_file {path}` (first time) or `save_file {}`.

Details, gotchas and tested examples: skill `figcraft-use`.

## Archive hygiene (prune & < 100 MB cap)

- Never call `file.saveVersion` inside a git-tracked `.figcraft` file (git holds history; embedded versions pin replaced images and bloat the archive — blocked by `.claude/hooks/block-figcraft-version.py`).
- After `save_file`, prune dead/unreferenced images and embedded versions and enforce the `< 100 MB` ceiling:
  ```bash
  python3 .claude/scripts/figcraft-prune.py --max-mb 100 "<path-to-file.figcraft>"
  ```
- Recommended repo `.git/hooks/pre-commit` guard: run `python3 .claude/scripts/figcraft-prune.py --max-mb 100 "$f"` on every staged `.figcraft` file and re-stage it so bloated archives never enter git. Reload live `:7980` from disk (`open_file {path, reload: true}`) after large image replacements.

## batch

`batch {commands: [{command, params, as?}], label?, onError?, document?}` runs the steps in order as **one undo step**.

- `as` names a step. In a later step, `{"$ref": "name"}` stands for that step's `id`; `{"$ref": "name", "field": "ids/0"}` reads another part of its result (a key or a slash path). `{"$step": n}` refers by zero-based position.
- `onError: "abort"` (default): the first failure rolls everything back and the error names the step. `"continue"`: only the failed step rolls back; the result holds `{step, command, ok, result | error}` per step.
- The result is the array of step results in order. Creation commands return `{id}`; commands that return nothing return `{ok: true}`.
- Warnings (for example a missing font style) are not shown in a batch result. Read them from `set_properties`, or check the font first (`text.fonts {family}`).

## Inspect

- `inspect_document {depth?, fields?, allPages?, document?}`: active page's tree plus name, path, dirty flag, pages, selection, styles, variable count and undo history. A big tree returns shallower with `truncated`.
- `get_node {id, depth?, fields?}`: one subtree. A big one returns a window of children and `offset`.
- `fields` takes exact keys. Sizing is `sizing` (`{horizontal, vertical}`), not `sizingH`; an unknown key is an error listing valid keys.
- `run_command node.find {root?, name?, type?, text?, component?, limit?}` returns `{ids, total}`; name, text and component match case-insensitive substrings.
- `node.get` on an id that does not exist returns `null`, not an error.
- Ids are integers per document (the first page is `1`, layers start at `2`). Style ids look like `S:1`, variables `VariableID:1`, collections `VariableCollectionId:1`.
- Names and ids drift between turns: keep an id map in the hand-over note, re-resolve each node by id and name before an edit, and never carry an id across turns as a fact.
- An image pasted into chat sometimes never reaches disk. Say so and ask for it again, or for it to be placed on the file's reference page with a name; never guess the style from words.

## Undo, versions, branches

- `undo` / `redo` step one command, one batch or one gesture. Attached, history holds the owner's own edits too: undo only right after your own change.
- Never call `file.saveVersion` or `version.autosave`: git tracks `.figcraft` history; embedded versions pin replaced images and bloat the archive. Owner, verbatim (2026-12-14): "Tìm cách kill version của figcraft đi. Đã có git versioning rồi, bloat quá mức" / "Có sửa đi. Tao luôn luôn git. Đéo cần figcraft file version bao giờ".
- Hide source layers before a destructive bake instead of deleting them, and ask before you delete the owner's components.
- Risky restructure: `branch.create {name}` opens a branch tab; `branch.review`, then `branch.merge` or `branch.archive`.
- A master edit, or a file taking a library update (`library.acceptUpdates`), drops the plugin data of every instance child (skin tags such as `unity`, `bind`, `component`) and their own text runs. Copy the file before a master edit; take library updates and put the data back with the FigCraft bridge's `figcraft_kitlib.py` (`update`, `restore`; run it through `.claude/skills/figcraft-to-unity/scripts/bridge_tool.py`).

## Verify

- `screenshot {ids?, maxSize?, scale?}` renders layers (or the whole page with its background) and returns the PNG inline. `window: true` captures the app window (attached only).
- `export {ids, format, scale, path}` writes the file and returns `{bytes, format, path}`. Formats: png, jpg, svg, webp, pdf, xml (Android vector), fig. Several `ids` are composited into one image; export one node per call, or use `run_command file.exportLayers {ids, dir}` / `export_assets`.
- Proof images for the owner: export `format: "webp"` directly.
- Look at the screenshot after composition and after a visual fix. Check text that is cut, overlaps and spacing. Look at small details (badges, rims, curves) in a 3–4x export: wobbly vector curves do not show at 1x.
- Screen art without its text: duplicate the screen into a temporary frame far off-canvas, hide the text, export with the transparent padding its shadows need, then delete the frame.
- Before you replace an image, record the old image (its file, or the `images/<sha256>` hash) so it can be put back.

## Many sessions — Live Collab (default for parallel workers)

**Prioritize FigCraft Live Collab** whenever multiple workers or teammates edit the same `.figcraft` file in parallel (`.claude/rules/figcraft-live-collab.md`). Do NOT let parallel workers edit separate worktree copies of a binary `.figcraft` file and try to merge them in git.

### Port allocation & host setup (coordinator)

- **One port pair per active repo:** no single global port across all repos (example default: `7980` control / `47910` collab WS; assign a distinct unused pair per concurrent repo in `.claude/coordinator.md`, `.claude/workers.md`, and `.mcp.json`). Check both ports before launch: `lsof -iTCP:<port> -sTCP:LISTEN`.
- **Start dedicated GUI host** (NEVER pass `--automation-read-root` or `--automation-write-root` to the host app — an app started with `--automation-*-root` **cannot host a live session**):
  ```bash
  /Applications/FigCraft.app/Contents/MacOS/FigCraft --control <ctrl-port> "<abs-path-to-.figcraft>"
  ```
- **Attach coordinator MCP:** use `figcraft-cli mcp --attach <ctrl-port>` when multiple host windows run concurrently on different control ports (plain `figcraft-cli mcp` only auto-attaches a single window).
- **Host live session:**
  - `run_command {command: "collab.host", params: {bind: "local", port: <collab-port>}}` → `{session, link, url, address, ...}` (`url`: `ws://127.0.0.1:<collab-port>/?file=<fileId>&token=<secret>`, `link`: `figcraft://join?host=...&file=...&token=...`). Sessions are per file.
  - Optional join-code mode (`local` or `lan`): `collab.share {via: "local", bind: "local"|"lan", port: <collab-port>, access: "edit"}` → `{code, link, url, share: {editCode, viewCode, editLink, viewLink}}`.
- Pass the invite `url` / `link` (or `code`) and each worker's disjoint page/frame assignment in the worker brief, and store the active invite URL in the coordinator's hot state (`active.md`).

### Worker `.mcp.json` & join flow

- **Worker MCP config:** isolated headless process confined to the worktree with the collab server allowlisted (`--automation-allow-server` is repeatable):
  ```json
  "figcraft": {
    "command": "figcraft-cli",
    "args": ["mcp", "--headless", "--automation-read-root", ".", "--automation-write-root", ".", "--automation-allow-server", "ws://127.0.0.1:<collab-port>/"]
  }
  ```
- **Join (async):** `run_command {command: "collab.join", params: {link: "<url-or-link>"}}` (or `{code: "<join-code>"}`; either key accepts either). Returns `{session, status: "connecting", ...}` and opens the synced file in its own tab.
- **Wait for live + resolve `document` id:** poll `collab.peers {}` until `status === "live"` (`off|connecting|live|reconnecting|failed`; also returns `document`, `readOnly`, `peers`, `sessions`). Resolve the synced file's `document` id via `doc.list` and pass `document` explicitly — never assume tab index `0` or active tab.
- **Lifecycle commands:** `collab.reconnect {}` (`{status}`), `collab.leave {session?}` (`{ended}`, keeps local copy), `collab.stop {}` (`{ended}`, ends session for everyone when run on host).

### Live Collab rules & gotchas

1. **Coordinator-only disk write:** workers edit ONLY inside the live session and NEVER call `save_file` onto their worktree's `.figcraft` file (prevents unmergeable binary git conflicts). The coordinator alone runs `save_file`, prunes (`python3 .claude/scripts/figcraft-prune.py --max-mb 100 "<file.figcraft>"`), commits `.figcraft` on base, and syncs workers.
2. **Reload-after-prune invalidates the live session:** after large image replacements + prune, `open_file {path, reload: true}` on the host frees RAM but ends the live session and invalidates the old token. Coordinator MUST re-run `collab.host {bind: "local", port: <collab-port>}`, update `active.md`, and send the new invite URL so active UI workers re-join.
3. **Disjoint ownership, no cross-peer `undo`, no `file.saveVersion`:** each worker edits only its assigned pages/top-level frames; never call `undo` on a shared live doc unless strictly your own immediate last op; never call `file.saveVersion` / `version.autosave`.
4. **Serialize master-component & library edits:** only one session edits a shared master component at a time (`library.acceptUpdates` / master edits can strip instance-child plugin data — restore via `figcraft_kitlib.py` when used).
5. **Re-read before edit & export proofs to disk:** always call `get_node` right before editing (IDs/bounds shift under concurrent edits). Export `.webp` proofs directly to disk in the worktree (`export {format: "webp"}`); never put captures/proofs inside `.figcraft`.
6. **Fallback when live collab is not used:** offline headless copies cannot be merged in git (`file.save` refuses stale overwrites without `overwrite: true`); split by separate files and merge via `file.import` / `edit.copy` + `edit.paste`. `wait_for_changes {after, timeoutMs}` reports comment events only.

## CLI

`figcraft-cli` runs the same engine on files, with no MCP and no app:

- `figcraft-cli run script.json [--in in.figcraft] --out out.figcraft [--in-place]`: pass `--in-place` whenever `--out` equals `--in` (required on `0.19+`). One JSON result line per step.
- `figcraft-cli info file.figcraft`, `render file -o page.png --scale 2 --page <name>`, `export file -o out/ --format webp [--node <id|name>]`, `convert in out` (by extension), `commands --filter <text>`.
- Wrap runs so they cannot hang: `perl -e 'alarm 60; exec @ARGV' figcraft-cli ...`.
- `convert file.figcraft out.json` writes the whole tree in ~0.2 s: fast offline read for measuring (`nodes[*].type`, `width`, `height`, `visible`, fills, `style.font_size`) and diffing.
- `export --node <name>` matches short names loosely: export by id, or by a full unique name.
- `inspect_document` / `get_node` omit text `features` (kerning) and vertical alignment; read them from `document.json` inside the `.figcraft` zip.
- Older git LFS version: `git show <sha>:<file> | git lfs smudge > old.figcraft`. In a worktree, "before" is the branch's base commit, not `HEAD`.
- `--automation-read-root` / `--automation-write-root` confine file access for a run.

## Errors & Safety

- Bad params: `invalid parameters for <command>: ...` lists known keys or types (`component must be a node id`: pass the id, not a name). A failed `run_command` or aborted `batch` leaves the document unchanged; fix and retry.
- Never put a screen capture into a design file: no screenshot, game or engine capture, flattened frame, backdrop or proof image, on any page. Proof stays on disk; frames are real layers and instances. Images go in only as art the UI itself uses (icons, sprites, illustrations). Owner: "có, chụp màn hình proof là cho proof hoặc ref thôi, đừng spam file figcraft, bloat git của tao". Figma rule: `.claude/rules/figma-no-captures.md`.
- Never call `file.saveVersion` or `version.autosave`; `save_file` before the session ends.
- In the attached app, act only on the frames you were given.

## References

Refreshed from FigCraft `0.20.0` in `references/`:

| File | Holds |
| --- | --- |
| [references/install.md](references/install.md) | First-time install of FigCraft app & `figcraft-cli` (macOS, Windows, Linux) + MCP registration |
| [references/upgrading.md](references/upgrading.md) | Upgrade SOP (stable releases, SHA256, smoke test) |
| [references/from-figma.md](references/from-figma.md) | Moving Figma work into FigCraft + `figma-bridge` to FigCraft map (`0.20.0`) |
| `references/server-instructions.md` | The MCP server's own instructions |
| `references/mcp-tools.json` | The 25 MCP tools with full input schemas |
| `references/commands.txt` | **Search-only** dump of all 716 commands (never read whole; prefer `list_commands {filter}` or `figcraft-cli commands --filter`) |
| `references/cli-help.txt` | `figcraft-cli --help` and subcommand help (`0.20.0`) |
