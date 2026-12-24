# Provenance

Ported from the user-level skill `figma-components` (Figma Plugin API) to
FigCraft 0.18.1 commands. `figma-components/PROVENANCE.md` holds the two
upstream pins (`natdexterra/work-with-design-systems` and the Figma plugin skill
`figma-generate-library` v2.2.95) and every upstream cut; those cuts stay cut.

| Local | Source | Change |
|---|---|---|
| `SKILL.md` | `figma-components/SKILL.md` | Rules and phases kept; FigCraft facts added to rules 3, 5, 6, 9, 16 (instance-child moves, per-layer property binding, silent variant holes, clip default, `Component 1` set name) |
| `reference/component-spec.md`, `reference/patterns-guide.md` | same | Skill and script names; variant-hole behaviour |
| `reference/component-creation.md` | same | Rewritten as FigCraft command recipes from tested runs |
| `reference/slots-guide.md` | same | Decision tree kept; FigCraft native slots added as step 5 (tested), with the Unity-import check |
| `reference/discovery-phase.md` | same | Coverage script; `library.list` replaces `get_libraries` / `search_design_system` |
| `reference/error-recovery.md` | same | FigCraft error table and per-phase recovery |
| `scripts/*.py` | `scripts/*.js` | Python over `figcraft-cli run`, sharing `figcraft-tokens/scripts/fc_read.py` |
