# Discover and verify the product font

Two ends of getting the font right: **find** which font the product uses before you build, and **verify** the built view uses it.

## Find the product font

Identify the product's typeface from the source before any text command. Do **not** default to Inter: FigCraft creates text in Inter when no family is given.

Search the source in this order. CSS and component files are the strongest signals:

1. **CSS and styling**: `font-family` declarations and custom properties (`--font-*`) in CSS or SCSS, the Tailwind config (`theme.fontFamily`), styled-components or Emotion themes, global stylesheets.
2. **Component files**: `fontFamily` on text components, token modules, theme objects (`theme.typography.fontFamily`), platform defaults (iOS uses SF Pro, Android uses Roboto). Game engines: the font asset the UI text components use.
3. **Token JSON**: a `fontFamily` entry. It is often absent; that does not mean "no font".

Use Inter only when the source names no font.

Set the family per text layer with `node.set {fontFamily, fontStyle}`, or through a text style. When the family has no face of that exact name, FigCraft draws the nearest face and says so in `warnings` (other weight or slant). Read those warnings.

Check availability with `file.fontReport` once a text layer uses the family: each family reports `available` and the layers using it. A family that is not installed renders in a fallback face. Stop and tell the user. `font.download {family}` installs Google Fonts and Noto families only, and only after the user has turned downloading on in Text ▸ Missing fonts; never turn it on for them. Do not swap in another family to make the warning go away.

## Verify the font after building

The build runs without error when the font is wrong, so assert it:

1. `run_command {command: "file.fontReport"}` → `{fonts: [{family, available, layers}], missing}`. Every family must be in the expected set (the product's families, plus any the product really uses, such as a mono), and `missing` must be 0.
2. For each family outside the set, find its layers: `node.find {root: wrapper, type: "TEXT"}`, then `get_node {id, fields: ["name","fontFamily","fontStyle","styles","textStyleRanges"]}`.
3. Sort them:
   - **Free text you built** (not inside an instance, no text style): fix it with `node.set {fontFamily, fontStyle}`.
   - **Design-system text** (inside an instance, or with a text style in `styles.text` or `textStyleRanges`): governed by the library; it may use another family on purpose. Report it as a design-system gap; do not override it.

With a source reference (the running app, a mock, a reference image on disk), also compare renders:

1. `screenshot {ids: [wrapper]}` (or `export {ids, format: "webp", path}`) and compare type side by side: letterforms, weight, metrics (owner proofs must be `.webp`).
2. Fix what differs. A visual diff catches a near style ("Compressed Medium" instead of the intended weight) that a family check passes.
