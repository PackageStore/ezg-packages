---
name: ui-surface-contrast-audit
description: Quantitative UI value and button-vs-surface contrast audit using ICC Gray Dot Gain 20% sheets (100% + 25% phone size) and CIEDE2000 ΔE00 + |ΔL*| checks between each button face and its surrounding frame/surface. Use during UI reviews or builds to catch buttons that match their parent frame colour or lose value separation in grayscale.
---

# UI Surface Contrast Audit (Gray Dot Gain 20% + Button vs Surface)

Measures what the eye misses at full-screen colour:
1. **Value hierarchy (`gray_dotgain20.py`)** — converts a capture through an ICC v2 Dot Gain 20% grayscale profile (matching Photoshop `Convert to Profile → Dot Gain 20%`, not naive desaturate) and outputs a labelled `.webp` sheet (`Colour | Gray Dot Gain 20%`, optionally with a 25% phone-size row).
2. **Button-vs-surface separation (`button_surface_audit.py`)** — measures each button's dominant face colour (inset 22% per edge) against its surrounding 6..20 px surface ring (excluding sibling buttons and full-screen dim catchers). Fails when `ΔE00 < 10`, colour `|ΔL*| < 10`, or Gray Dot Gain 20% `|ΔL*| < 10`.

## Scope rule (critical)

- **Only real buttons with a button face** must separate from their parent frame (including disabled buttons, which use a distinct grey rather than matching the frame colour).
- **Never recolour non-button containers or faceless controls:** rows/frames holding toggles (Sound/Music/Vibration), plain text links (e.g. Privacy Policy), or bare icon buttons with no button plate are **not** button-face defects — do not turn them into filled buttons or repaint their container row.
- Capture **every state** (paged tabs, toggled Off/On, expanded rows, disabled/unaffordable) — an audit only sees the state captured.

## Usage

```bash
# 1. Side-by-side Colour + Gray Dot Gain 20% value sheet (100% + 25% phone size)
python3 .claude/skills/ui-surface-contrast-audit/scripts/gray_dotgain20.py \
  <capture.png> <out_value.webp> --label "Game <sha> <screen>" --quarter

# 2. Batch button-vs-surface audit over <frame>.(png|webp) + <frame>.(png|webp).json pairs
python3 .claude/skills/ui-surface-contrast-audit/scripts/button_surface_audit.py \
  <captures_dir> --out <report.md> --sheet <flagged.webp>
```

## Input JSON schema (`<frame>.png.json`)

```json
{
  "screen": "ScreenName",
  "w": 1080,
  "h": 2400,
  "buttons": [
    { "path": "Root/Panel/Btn_Upgrade", "text": "Upgrade", "interactable": true, "x": 120, "y": 1800, "rw": 360, "rh": 120 }
  ]
}
```
