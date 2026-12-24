# Sources

Sources of the outside facts this craft's `SKILL.md` states. Research done in a repo session stays in that repo, in the brief's `references/sources.md`. This file takes nothing from a repo session (the `craft-lesson-gate` hook blocks the write; Blender tool facts go to the `blender-5.2*.md` files) and changes only in a session opened in `~/.claude`. Rule: `director-review` §Lessons.

Blender facts are 5.x only. Format: `- <topic>  <fact>  <url or file>  verified Y/N`.

## Blender 5.2 LTS

- Release notes, manual, API, LTS page, glTF-Blender-IO: 58 verified URLs listed in `blender-5.2.md` §Sources (researched 2026-10-18).
- Build dump (Blender 5.2.3 LTS, hash e13b728c6880, glTF add-on 5.2.41, run 2026-11-10): `blender-5.2-api.md`, re-run command inside it.
- Probes run headless on 5.2.2 for facts no doc states: marked [P] in `blender-5.2.md`.
- 5.3 release  splat import from USD and glTF, glTF exporter fixes (custom props, vertex color, loose edges), `PropertyGroup` default `name` read-only  https://developer.blender.org/docs/release_notes/5.3/ and 5.3/pipeline_io/  verified Y (2026-11-19)
- extensions  manifest `blender_version_max` = the first version not supported  https://docs.blender.org/manual/en/5.2/advanced/extensions/getting_started.html  verified Y (2026-11-19)
- probes 5.3  headless runs on Blender 5.3.0 (hash 02f0899d78e3) for facts no doc states, marked [P53] in `blender-5.2.md`  local run 2026-11-19  verified Y

## AI tools and agent hosts

- AI tool facts  settings, prices, limits and browser-driving facts in `tools.md` come from artists' dated working records, not from vendor pages; each line carries its date  `tools.md`  verified N (re-check on the live tool)
- PowerShell 5.1  `>` and `Out-File` write UTF-16LE with a BOM; `Set-Content` writes the ANSI code page  https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1  verified Y (2026-11-19)
