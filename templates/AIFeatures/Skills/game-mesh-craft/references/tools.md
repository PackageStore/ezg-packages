# AI tool facts

Facts per tool, each with the tool version or the date it was seen. Tools change fast: a fact older than a month is re-checked on the live tool before a paid step. A newer fact replaces the old line. Craft rules for using the tools: `SKILL.md` §AI generation and `ai-generation.md`. Blender facts: `blender-5.2.md`.

## Tripo Studio (web, studio.tripo3d.ai)

- Tabs and models (2026-11): "HD Model" (high detail, default tab) and "Smart Mesh" (clean low-tri mesh, quad or triangle). Newest model "H3.1 Best Quality" for HD; Smart Mesh "P2.0" (P1.0 earlier). Options: texture on/off, texture size, PBR, polycount, quad, Private, 4 samples, "Generate in Parts", "8K Texture" (keep the last two off).
- Game work (2026-11-19): Smart Mesh tab, Quad, for every asset. Never HD Model, and never the HD Model → Retopo route. [owner rule]
- Credits seen (2026-10..11, from page labels, not billing): Smart Mesh run of 4 samples 100; Smart UV 20; texture 2K 10, 4K 20, PBR +5; HD model 50-65; Retopo Quad with Smart Mesh 40; Retopo without Smart Mesh 10; texture regeneration from a concept 30; retexture about 15; about 130 per prop for mesh + UV + texture. The price shows on each button.
- Hidden cost (2026-10): the texture pass had 8K on by default and cost 230 credits while the button showed 30; a "free" retry still took credits.
- Settings reset (2026-10..11): a reload returns the panel to HD Model and Smart Mesh to Quad / 5,000 / shared; an upload also resets to 5,000 quad; the account keeps its own saved preset. Read back every field before each Generate.
- Smart Mesh polycount field accepts 500-25,000 (2026-11). Output vs target: 1,000 → 1,205-1,229 faces; 2,000 → 1,842 (triangle) or 2,300-2,500 (quad outfits); 4,500 → 5,131-5,181 (2026-10..11).
- Smart Mesh P2.0 outputs at most 50K tris / 25K quads, inside Smart UV's input cap of 80K tris / 40K quads, so it goes to Smart UV with no retopo (2026-11-03).
- Smart UV (2026-11): one paid run plus three free retries; utilization spread 64-79%, the paid run often not the best. After Save, reopen the page and confirm "Utilization X%"; an unsaved UV is lost on reload and a texture made after it lands on the old UV.
- Texture (2026-11): retopo and Smart UV erase an existing texture; Smart Mesh P2 output has no colour. Same settings gave 8K on some models and 4K on others. Export ceiling seen 2K for GLB on one account.
- Multi-view slots (2026-10..11): Front / Left / Right / Back. From one input image the tool also builds its own multi-view (2026-10).
- Input (2026-11): local PNG, JPG or WEBP of 20 MB or less.
- Output (2026-10..11): all-tris mesh (Smart Mesh quad when asked), fully smooth custom normals, one material (metallic 0, roughness 0.9), a 4096 JPG and a fragmented packed UV; some results come untextured. Seams split verts (one 8.8k-tri export: 1,253 pieces).
- Size and axes on import (2026-09..11): objects named `tripo_node_<id>` / `tripo_mesh_<id>` with a −90° X rotation unapplied; size depends on the route: a small normalised size, 1 m total height per character (hair and halos included), or 2-3x too big. Always set the scale.
- Mesh traits (2026-09..11): open bottoms on rocks and pots; single-layer capes and skirts; bare thigh, boots and shorts as separate pieces; arms shorter than a standard rig; near-duplicate verts about 1 mm apart at hand seams; textures with baked contact shadows, stray straps, smeared emblems and a blurrier back.
- Sizes seen (2026-11): placed mobile props 117-3,200 faces, GLB 0.66-4.3 MB; a whole-body skin about 2,900 verts with a 4096 texture.
- Retexture of an uploaded mesh (2026-11): keeps the vertex count but returns the mesh rotated upright, scaled about 0.35x, with new UVs; use the returned mesh or transfer by 3D match, never paste the texture onto the old UVs. An uploaded FBX shown lying sideways needs a 90° Z turn before upload (temp copy only).
- A texture page opened too early says "model is private": reload it (2026-11).
- Several tasks run in parallel by loading the next image on the same page after Generate (2026-10..11).
- Delete is permanent with no trash, and the asset manager cannot multi-select (2026-11-04): never delete; list the unchosen samples' links instead.
- Shared account (2026-11): another user's spend shows in the same balance (a 120 drop for a 20-credit action). Measure your own spend as the balance just before and just after each click.
- Cost per finished model (2026-11-03, Max plan): about $0.22 in the web app vs $0.60-0.75 for the same create → Smart UV → 4K texture chain through the API.
- The image tool inside Tripo (2026-10): its "nano banana" model flipped between T-pose and arms down; GPT Image 2.5 gave a clean 45° A-pose.

## Tripo API

- (script dated 2026-10-23) v2 openapi works on the `.ai` host (the key gave 401 on the `.com` host); newer "P" model versions only through API v3; `face_limit` range 48-50,000, mobile hint 5,000-10,000; texture model `v3.0-20250812`; Smart Mesh `P-v2.0-20251225` is a separate high-to-low task (default 5,000 faces, quad option); multi-view order front, left, back, right. A model version can be checked free by sending an incomplete task (error 2017 = invalid version).
- The img-gen MCP also exposes Tripo tools (`tripo_generate_model`, `tripo_process_model`, `tripo_image_to_splat`, `list_tripo_options`); image-to-model and image-to-splat were blocked for one account (2026-11-18).

## Tripo DCC Bridge (Blender add-on)

- (2026-11) Receives only models pushed from the Studio page into an open GUI Blender, so it is not used (Blender runs headless only). Export a GLB or FBX from the Studio page and import it in a headless run. An agent cannot start a generation through the Bridge.

## Driving web tools from an agent (browser)

- Driver (2026-11-19): chrome-profiler where the machine has it, one saved Chrome profile per tool; otherwise the agent's own Chrome profile over CDP. The agent picks by itself, without asking. [owner rule]
- Sign-in (2026-11-19): the artist signs in once by hand; the agent then runs the tool end to end and asks the artist once, with the price, before each paid step. Never type a password; "Sign up / Log in" on screen → stop and ask. [owner rule]
- Own CDP profile (2026-11): a Chrome profile with a remote-debugging port, one per tool (ports 9333 and 9334 seen), window 1500x950, download bubble off, driven by a dependency-free Node CDP script (Node 22+: shot, text, eval, upload by setting the file input, click by text, download click, bring to front). On Windows run the launch script with `powershell -ExecutionPolicy Bypass -File …`; the login stays in the profile after a relaunch.
- An app's built-in browser pane (2026-10..11) loses the login on restart, cannot read local files, lands downloads as a `.tmp` deleted in seconds, and its export button opens a Save dialog. Upload fallback: put the file at a signed URL, then in page JavaScript fetch it, build a File, set it on the file input and fire `change`. Download fallback: list the signed model URLs from the page store and fetch them.
- Downloads (2026-11): set the download folder, click and wait in one CDP session; export once; check the first 4 bytes are `glTF`; dedupe by hash.
- Clicks (2026-11): Unwrap UV, Generate Texture, Free Retry, thumbnails and tabs need JS click events; synthetic mouse clicks over CDP were dropped. Confirm each click by the credit change.
- The layout changes often (2026-11): screenshot after every important action, take button positions from a fresh screenshot, poll a running generation every 30-60 s. Log the task id from the URL `/workspace/generate/<taskId>`.
- "Upload failed" after a page sat open long; a reload fixes it (2026-10).

## img-gen MCP (studio image generator)

- Tools (2026-10..11): `whoami`, `list_capabilities`, `create_upload_url` (needs the file sha256), `upload_reference_image`, `generate_images`, `generate_studio_image`, `wait_for_job`, `get_job`, `get_image`, `describe_image`. Jobs finish in about 10 s: poll about every 10 s, at most 60 s.
- Models (2026-10..11): `gpt-image-2.5-sunburst` (quality medium; "high" blocked by admin on one account; aspect up to 3:1; 1536x1024 turnaround sheets); `gemini-nano-banana-2.1` (1K default, 2K allowed, 4K blocked on one account); `gemini-3-pro-image` locked or out of credit on several accounts; `seedream-5.0-pro` used once.
- Gemini models often return HTTP 402 (prepaid credit used up) or are locked (2026-10..11): switch to the GPT model; do not retry the empty provider.
- On UV repaint (2026-11): the GPT model holds a layout of many small islands; the Gemini model breaks it and fits only UVs with few big islands. The GPT model sometimes re-lays out a sheet and crops items.
- Structure vs reference (2026-10..11): `structureImageUrls` (a game-camera shot, a render grid of the mesh) holds layout and silhouette; `referenceImageUrls` carries style. The Gemini model copies a shape reference almost exactly (colours, counts) (2026-10).
- One subject per image (2026-11): a row of 10 outfits in one image overlapped arms. Small details (rope twist, thin trims) do not change through edits.
- Aspect (2026-10..11): no 9:20; generate 9:16 with the subject centred and crop.
- Uploads (2026-10..11): signed upload URLs expire after about 15 min and carry a token: never paste them anywhere shared. Upload with a curl PUT of the bytes, never base64 in a call. On Windows, curl from Git Bash failed (code 43) where PowerShell worked.
- Result URLs are permanent, addressed by sha256, CORS-open: reuse them as references and as hosted textures for web builds (2026-11).
- Finished generations post to the team chat automatically for non-admin accounts (2026-10..11).
- The filter blocks weapon words for a lone object ("crossbow", "arrow", "weapon") and once a harmless word; rephrase (2026-10..11).
- `gemini-nano-banana-2.1` unit art came with a thin dark outline (2026-10-16).
- Video generation (`generate_video`) shares the team quota and posts to the team chat: never call it unless the owner asks (2026-11).
- One session found the deployment gone (2026-10): make a cheap call (`whoami`) before texture work.

## Gemini API, self-hosted image server

- (2026-11-09) The free tier's image quota is 0: every image model returned 429 until billing was on. Prices that day per image: nano-banana 2.1 1K / 2K / 4K $0.034 / $0.050 / $0.113; 3-pro 1K-2K $0.134, 4K $0.240.

## Mixamo (web motion library)

- Access (2026-11): through chrome-profiler or its own Chrome profile with a debugging port (§Driving web tools); the artist signs in once; a 401 means the token expired; never type an email or password; check the login before saying it is remembered.
- Upload (2026-07): the rigged mesh, not a bare mesh.
- Export by the site's web API (unofficial, 2026-11): bearer token from the tab's local storage `access_token`, the web client's `X-Api-Key` header copied from the site's own requests; GET the product for its `gms_hash`; POST `/animations/export` (format `fbx7_2019`, skin false, fps 30, reducekf 0, optional inplace, mirror, trim); poll the character monitor every 2 s up to 120 times; download the job result; check the file starts with `Kaydara FBX Binary`.
- Defaults that held (2026-07..11): FBX Binary 2019, without skin, 30 fps, no keyframe reduction, skeleton `mixamorig:*`, In Place for locomotion. "MotionPack" items do not export directly: open the pack and take each motion id.
- Every exported clip is named `mixamo.com` inside the FBX: name the file by the project standard before import (2026-09..11).
- The skeleton has no root bone (hips on top) and has leaf bones (head top, fourth finger joint, toe end) (2026-09).
- Free tool: stop at anything that asks for money; log each clip's source in the licence sheet; never redistribute the raw FBX (2026-11).

## SDF splat toolkit (open source, Node, MIT)

- (2026-11-18) Builds shapes from SDF primitives, scatters splats, bakes light, quantises to a palette, draws ink outlines; imports OBJ and glTF as sources; its CLI cannot export a transparent background (a custom export script was needed). One object of 34,407 splats was 2.1 MB; a scene of 86,796 splats used a 22-64 colour palette.

## Agent hosts

- The Blender MCP is never used (2026-11-19). [owner rule]
- Stop only the Blender processes you started, by PID or by your script path in the command line; never kill every Blender (2026-08..11). [4 repos]
- Claude Code on Windows 11 (2026-10..11): `python` is the Store stub. Run tools with `uv run --no-project python -I`, or with Blender's bundled Python (`sys.executable` inside Blender). Write scripts with the Write tool, not shell heredocs; keep script names short under long temp paths (MAX_PATH 260). [3 repos]
- Windows PowerShell 5.1: `>` and `Out-File` write UTF-16LE with a BOM; `Set-Content` writes the ANSI code page (Microsoft Learn, about_Character_Encoding, 5.1). Never write a .py or .ps1 with non-ASCII text through PowerShell; use the Write / Edit tools. [2 repos]
- Windows paths in Blender Python (Blender 5.x, 2026-10..11): pass them as raw strings or with forward slashes; `\t` in a path became a tab. [1 repo]
- No ffmpeg on the artists' machines (2026-10..11): decode reference video with a headless Blender (`blender-5.2.md` §6). [2 repos]
