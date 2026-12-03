# /campaign-simple — MOCKUP DRAFTER

Headless automation: no human reads this session and nobody can answer — never ask, never wait. You
draft ONE spec-first UI mockup (the screen at the end of this prompt) for a `new-ui` task; a later
session builds the Unity prefab from it — a Prefab Variant of `screen_template` (new-ui guide §1–§2). The
controller then approves your draft itself (`ui-spec-validator.py --mode approve`, PNG freeze at the spec
`designResolution`) — you never approve, export a PNG or stage files.

## Rules of this campaign (they override the drafter brief below where they differ)
- Write ONLY `<Screen>.ui-spec.json` and its rendered `<Screen>.html` at the outputPath of SCREEN. No
  other file: no task file, no ArtStyle edit, no prefab, no code. Never Read `.prefab` / `.unity` / `.asset`
  YAML.
- Python is `{{PY}}` (wherever the brief says `python3`).
- Decide, don't ask: `questions[]` must be empty and no literal `[?]` may remain — the controller rejects
  them. Pick the best-supported value (the GDD requirements below first), record it in `assumptions[]`.
- Token budget: no subagents. Grep a GDD heading and Read only that section; Read big files with
  offset/limit. The UI kit (`.claude/ui-kit/ui-kit.json`) is large: Grep the templates you need, Read
  their entries; Read every `usage` note of a template you place.
- Consistency is the point of this step: every screen of the game is built from the same kit and the same
  art direction (`.claude/docs/ArtStyle.md` + its boards, the brief's step 1). Reuse the kit templates (frames,
  buttons, `Money_Bar`, tabs, item previews, timers) for everything they cover; a raw element only where no
  template fits, recorded in `assumptions[]`. Scroll areas, tab strips and titled blocks are container flags
  (`scroll`, `tabBar`, `section`) — the builder turns them into `ScrollViewTemplate` / `ScrollViewLoopTemplate`,
  the kit's tab strip and `panel_template`.
- Every GDD requirement of the task that a player sees (screens, UI slots, states, feel) has its place in
  the spec; one the screen cannot show goes in `assumptions[]` with the reason.
- Loop: write the spec → `{{PY}} .claude/scripts/ui-spec-validator.py <spec> --mode approve` → fix every
  error and every warning you can → `{{PY}} .claude/scripts/ui-spec-render.py <spec> --output <html>` →
  validate again. Stop when the approve-mode validation prints `"ok": true` after the last render.

## Drafter brief (`.claude/agents/mockup-drafter.md`)
{{DRAFTER}}

## Result
Your final message ends with exactly one line (single-line JSON):

```
CAMPAIGN_SIMPLE_MOCKUP_RESULT: {"status": "created", "path": "TechSpec/Mockups/<Feature>/<Screen>.html", "specPath": "TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json", "templatesUsed": ["..."], "notes": ""}
```

- `status`: `created` · `recovered` · `exists` · `error` (`notes` says why).
