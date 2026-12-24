# Provenance

Ported from the user-level skill `figma-tokens` (Figma Plugin API) to FigCraft
0.18.1 commands. `figma-tokens` is itself forked from
[`natdexterra/work-with-design-systems`](https://github.com/natdexterra/work-with-design-systems);
its `PROVENANCE.md` and its "What was dropped from upstream" table hold the
upstream pin and every cut. Those cuts stay cut here.

| Local | Source | Change |
|---|---|---|
| `SKILL.md` | `figma-tokens/SKILL.md` | Rules and phases kept; Plugin API calls replaced with FigCraft commands; rule 10 (rate-limited screenshots) kept as a context rule; rule 12 keeps its reason after checking FigCraft keeps bound paint opacity |
| `reference/token-taxonomy.md` | same | Settings source made project-neutral; `scale_mode` names; Traps rewritten from FigCraft runs (instance bindings, paint opacity, gradient stops, radius key, bound-variable keys, scopes read-back, instance-child moves) |
| `reference/naming-conventions.md` | same | Panel wording and script names |
| `reference/component-description-template.md` | same | MCP read path and instance-child behaviour |
| `scripts/audit.py`, `scripts/fix_hardcoded.py`, `scripts/fc_read.py` | `scripts/*.js` | Python over `figcraft-cli run`; same checks, thresholds and archetype map |

Not ported: `audit-detached.js` (FigCraft leaves no marker on a detached instance).
