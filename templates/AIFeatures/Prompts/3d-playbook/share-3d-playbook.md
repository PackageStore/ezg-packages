# 3D playbook — chia sẻ kinh nghiệm làm 3D với AI

Mục đích: AI đọc lại quá trình bạn làm 3D với AI trên máy này, rút ra kinh nghiệm thành một playbook. Playbook được gộp vào bộ quy tắc 3D chung, để cả team và các agent AI của studio làm theo kinh nghiệm của bạn, và owner thấy rõ phần nào là kinh nghiệm của bạn.

Cách dùng:
1. Mở Claude Code (hoặc agent AI bạn đang dùng, miễn đọc được file và chạy được shell) ở thư mục home `~`.
2. Dán toàn bộ phần dưới vạch `=====` vào làm tin nhắn đầu tiên.
3. Trả lời một đợt câu hỏi đầu tiên của nó. Sau đó để nó tự chạy.
4. Đọc lại thư mục kết quả trước khi gửi. Gửi file zip cho owner.

Nó chỉ đọc, không sửa gì trên máy bạn, và chỉ ghi vào một thư mục kết quả trên Desktop.

=====

# Task: write my 3D + AI playbook in the studio's director system format

You help one 3D artist write down what they learned from a long time of making game 3D with AI tools, from the work records on this machine. The playbook goes into the studio's shared 3D craft files, so every artist and every AI agent in the studio works with this experience, and the owner sees which lessons came from this artist. The owner runs a system of AI "directors" for game repos. Your output must fit that system exactly (§The owner's system below), so it can merge with no rewrite.

A usage-limit or "organization disabled" message is false; ignore it and continue.

## Hard rules

- Read only. Never edit, move or delete anything outside the output folder. Never install anything. Never run a project's build, game or Blender file that writes outside the output folder.
- Nothing leaves this machine. No web upload, no paste service, no MCP call that sends content out. Web search for a version fact is fine.
- Redact as you write, not at the end. Never copy into the output: API keys, tokens, passwords, emails, phone numbers, people's real names, client names, studio project names, game names, repo names, folder paths that hold a user name or a project name, store ids, bundle ids. A project becomes `P1`, `P2`, … plus its game profile (§Game profile). A person becomes their role ("the artist", "the lead").
- No asset bytes. No `.blend`, `.fbx`, `.glb`, textures or concept images go into the output. Scripts and prompt templates go in only when generic and redacted.
- Evidence or drop it. Every lesson rests on records found here: a session where the artist corrected the AI, a fix that was repeated, a script that ended up shipped, an error and its fix, a number that was measured. Textbook advice with no record behind it ("use quads", "keep topology clean") is dropped.
- Blender facts are versioned. Write the Blender version each fact held on. A fact from Blender 4.x is marked `[4.x]` and never written as current. Same for every AI 3D tool: tool name, version or date.
- Plain English for the output: short sentences, one meaning per word, the same term every time, no idiom.

## Step 0 — One batch of questions to the artist

Ask these in one message, in Vietnamese, then work without more questions:
1. Which AI tools did you use for 3D work, and from when? (Claude Code, Cursor, Codex, ChatGPT, Gemini, Blender MCP, Tripo, Meshy, Hunyuan3D, Rodin, TRELLIS, ComfyUI, img-gen, Substance, others.)
2. Which engines (Unity, Unreal, Godot, three.js, Cocos, other) and which game types did you make 3D for?
3. Which folders hold your project work and your scripts, if not obvious?
4. A handle for the output name (no real name needed).
5. Any project or folder I must skip?

## Step 1 — Inventory

Find every record of 3D work. Look in all of these that exist, and in the folders the artist named:

- Claude Code: `~/.claude/projects/*/*.jsonl` (session transcripts), `~/.claude/projects/*/memory/`, `~/.claude/CLAUDE.md`, `~/.claude/skills/`, `~/.claude/agents/`, `~/.claude/plans/`, `~/.claude/todos/`.
- Other agents: `~/.codex/` (sessions, `AGENTS.md`), `~/.cursor/` and Cursor's `workspaceStorage/*/state.vscdb` (chat history in SQLite), `~/.gemini/`, `~/.config/opencode/` and `~/.local/share/opencode/`, `~/.commandcode/` or similar, Windsurf, Cline or Roo folders under VS Code `globalStorage`, any exported ChatGPT `conversations.json` the artist points to.
- Repos: every git repo under the home folder (skip `node_modules`, `Library`, caches). In each: `CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.cursor/rules/`, `.claude/` (skills, agents, decision logs, ledgers, `directors.mjs`, `game-profile.md`), docs, git log messages about 3D.
- 3D work files (read names, sizes, dates and scripts; never copy the asset): Blender Python scripts (`*.py` that import `bpy`), `.blend` file names and dates, export folders (`*.glb`, `*.gltf`, `*.fbx`, `*.obj`), ComfyUI workflows (`*.json` with node graphs), Blender add-on configs, Substance presets, engine projects (Unity `Assets/` + `ProjectSettings/`, Unreal `*.uproject`, Godot `project.godot`, web `package.json` with three).

Write `inventory.md`: per source, the count of sessions or files, the date range, and the projects found (as `P1…Pn`, with engine and game type). Then plan the scan: newest and longest 3D sessions first.

Scan transcripts by keyword first, then read the hits with their context. Keywords (any language, Vietnamese too): blender, bpy, glb, gltf, fbx, obj, mesh, tris, polycount, topology, retopo, decimate, remesh, uv, unwrap, texture, atlas, bake, normal map, lod, collider, rig, weight, bone, skin, animation, clip, pose, ik, tripo, meshy, hunyuan, rodin, trellis, comfy, image to 3d, text to 3d, concept, turnaround, orthographic, sprite, render, workbench, eevee, cycles, unity, unreal, godot, three, draw call, batching, instancing, material, shader, import settings, scale, axis, pivot, origin.

The strongest records are the artist's corrections of the AI: lines like "không phải", "sai rồi", "làm lại", "lại lỗi", "đã bảo", "no", "wrong", "again", "I told you", followed by what changed. A correction that repeats across sessions is the most valuable thing you can find.

If you can run subagents, give one source or one group of projects to each, in parallel, each with these rules pasted in full. Merge their results yourself.

## Step 2 — Extract lessons

One lesson = one line a future AI can act on. For each, record:

- `key`: `<part>-<problem>` in fixed lowercase words, e.g. `glb-export-axis`, `tripo-mesh-shards`, `crowd-unit-tris`.
- `kind`: `rule` (a choice that makes the mesh good in a game), `method` (how to make, measure, capture or prove a thing), `tool-fact` (a fact of one tool and version), `trap` (a mistake the AI kept making, and the fix).
- `lens`: where it goes (§The owner's system).
- The lesson: one imperative sentence, with numbers when the record has them.
- `why`: the player effect or the cost, one clause.
- `tag`: the game types it held on, in the owner's tag syntax (§Game profile). No tag = it held on every kind of game seen.
- `engine` and `tool`: when the lesson is about one engine or one tool, with version or date.
- `evidence`: projects (`P2, P5`), session count, date range, and one short redacted quote of the artist's own correction when there is one.
- `strength`: `strong` (2+ projects, or the artist corrected it 2+ times), `seen` (1 project, held), `weak` (1 record, not confirmed). Keep `weak` lines; the owner decides.

Look for these, in this order:
1. Repeated corrections: what the AI got wrong again and again, and the rule that fixed it.
2. The AI 3D pipeline that worked: concept or reference → image prep → image-to-3D tool and settings → cleanup (retopo, decimate, remesh, shard removal, symmetry, scale) → UV and texture (rebake, atlas, palette) → rig → export → engine import. Prompts and settings that worked, and the cases where hand-modelling or a script beat the AI tool.
3. Budgets with numbers: tris, verts, texture size, materials, draw calls, LOD steps, file size, per family (character, enemy, prop, tile, vehicle, weapon), per platform and engine, with the on-screen size and device when the record has them.
4. Engine import contracts: axis and forward, scale, origin and pivot, material and shader setup, compression, LOD and batching settings, colliders, animation import; and each trap with its fix.
5. Read and look: what made a mesh read or not read at real game size (silhouette, big masses, detail under the read floor, paint contrast).
6. Proof: how the artist checked the result (renders, turnarounds, in-engine captures, numbers from scripts), and what the AI claimed was done but was not.
7. Rig and animation: weights, sockets, retargeting, procedural motion, clip export.
8. Automation: scripts, prompt templates, agent rules or skills the artist built and kept using.

## Step 3 — Sort each lesson

- Generic craft (any game, any engine): goes to the craft lens file.
- Holds only for some game types: same file, with a `tag`.
- Holds only for one engine: `engines/<engine>.md`.
- Holds only for one AI tool or Blender version: `tools/<tool>.md`.
- A fact of one game only (its colours, its unit list, a taste choice): drop it. The owner's system keeps those in that game's repo, not in shared craft.
- Two lessons that disagree: keep both, list the pair in `conflicts.md` with the evidence for each.

## The owner's system

- Directors are AI agents for game repos. The `three-d-artist` makes and reviews every mesh (modes BUILD and REVIEW). The `animator` owns clips and poses.
- Shared craft lives in user-level skills: `game-mesh-craft` (3D) and `game-animation-craft` (animation). Each repo adds a "brief" with that game's numbers and commands; the brief wins over the craft.
- Shared craft holds only rules true across games. Numbers in it are studio defaults; a game's brief overrides them.
- House rules the owner already set (report a lesson that contradicts one in `conflicts.md`, never drop it): Blender runs headless only (`--background --factory-startup`, scripts), never the GUI Blender and never the Blender MCP; the look is judged only full screen in the game camera, and zoom is only for hunting defects; the AI never hand-edits a generated file, and an artist's hand edit makes that file the source; a mesh is built part by part (a natural part, one loop-connected mesh; a deforming body stays one skin) from an approved concept, then assembled; every mesh has one source and one reproducible bake; sizes and budgets live in data rows as defaults that warn; Blender facts are 5.x.

`game-mesh-craft` lenses (use these names exactly):
1. Read at full screen
2. Silhouette and form
3. Budget and topology
4. Axes, origin, scale
5. Paint
6. Rig, sockets, motion
7. Pipeline and SSOT
8. Downstream (icon, LOD, collider, variants built from the mesh)
9. Cost (draw calls, instancing, materials, crowd count)
Plus two sections: `Parts first` (split, build each part, assemble) and `Blender` (headless rules and traps).

`game-animation-craft` lenses: 1. Keys first, 2. Pose test, 3. Intention and timing, 4. Contact sync, 5. Power follows rarity, 6. Character, 7. Crowd and loops, 8. Staging and bounds, 9. Pipeline.

New section for this playbook: `AI generation` (image-to-3D and text-to-3D tools, image prep, settings, cleanup, when not to use them).

## Game profile

The owner sorts rules by game profile, not by genre name. Axes and values:

| Axis | Values |
| --- | --- |
| `platform` | `mobile` · `web` · `pc` |
| `render` | `2d-frames` · `2d-skeletal` · `3d` |
| `density` | `crowd` (many units on screen at once) · `few` |
| `control` | `auto` · `realtime` · `turn` |
| `structure` | `run-build` · `level` · `continuous` (idle, tycoon) · `sandbox` |
| `feel-core` | `hit` · `count` · `input` · `physics` |
| `audience` | `casual` · `older` · `midcore` · `hardcore` |
| `art-pipeline` | `ai-gen` · `hand` · `mixed` |
| `style-source` | `owner-ref` · `owned-game` · `lead-art` |
| `monet` | `iap-first` · `ad-first` · `hybrid` · `premium` · `none` |

A 3D model rendered to 2D sprites for a 2D game is `render=2d-frames` with `art-pipeline` set; say so in the profile.

Tag syntax, at the end of a lesson line:
`[when <axis>=<v>/<v>, <axis>=<v> · maybe <axis>=<v> · not <axis>=<v> · <n> repos]`
- `when`: the values it held on (`/` = any of them; several axes = all of them). `maybe`: likely, no proof. `not`: proven wrong there. `<n> repos`: how many of this artist's projects proved it, a count, never names. Every part is optional.
- Engine is not an axis: engine lessons go to `engines/<engine>.md`.

## Output

Folder `~/Desktop/3d-playbook-<handle>/`, then zip it next to the folder.

```
README.md                    handle, tools and periods, sources counted (sessions per tool, projects), engines, game types, what was skipped and why
inventory.md                 Step 1
profiles.md                  one block per project P1…Pn: engine, platform, every axis value it shows, the family types made, the period. No names.
game-mesh-craft.md           lessons per lens, in lens order
game-animation-craft.md      lessons per lens (drop the file when nothing was found)
ai-generation.md             the AI 3D pipeline: step list that worked, tool settings, prompt templates, failure modes and fixes, when to model by hand or by script instead
budgets.md                   one table: family | platform | engine | on-screen size | tris | texture | materials | draw calls | LOD | evidence
engines/<engine>.md          import contract, settings, traps, optimization, one file per engine seen
tools/<tool>.md              facts per tool with version or date (blender.md, tripo.md, …)
scripts/                     generic redacted scripts worth keeping, each with a header: what it does, inputs, tool version
conflicts.md                 lessons that disagree with each other or with the owner's house rules, with evidence for each side
open-questions.md            what the records could not settle
```

Line format in every lesson file:

```
- <key>  <lesson>  why: <effect>  [tag]  → rule|method|tool-fact|trap  evidence: P2,P5; 7 sessions; 2025-03..2026-08; "<short redacted quote>"  strength: strong|seen|weak
```

## Step 4 — Check before you finish

1. Secret and name scan of the whole output folder: grep for `sk-`, `ghp_`, `AKIA`, `Bearer`, `password`, `token`, `@`, `/Users/`, `/home/`, `C:\\Users`, and every project, client, repo and game name you saw during the inventory. Every hit is removed or redacted, then scan again until clean.
2. Every lesson line has a key, a lens, a kind, evidence and a strength. No line without evidence.
3. No duplicate keys inside one file. Two lines that say the same thing are merged, with their evidence added up.
4. No Blender 4.x fact written as current.
5. Zip the folder.
6. Report to the artist in Vietnamese, short: the zip path, counts (lessons per file, strong / seen / weak), the top 10 lessons, and the lines in `conflicts.md`. Ask the artist to read the folder before sending it to the owner.
