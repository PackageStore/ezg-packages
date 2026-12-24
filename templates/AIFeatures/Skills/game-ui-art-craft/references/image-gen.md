# Image generation for UI art

Read from `game-ui-art-craft` §Lenses 5 before a generator run for icons, badges, banners, backgrounds or character art the UI shows. The repo brief names the generator, its settings and where files go, and wins on conflict. Jobs finish in about 10 s: poll about every 10 s and never wait longer than 60 s in total.

## What the generator does

- It makes the art pieces the repo's list gives it; flat UI parts it cannot hold go to vectors or code: two objects at a chosen angle (generate one, rotate and duplicate), speed lines, and any sub-part the model keeps bevelling or glowing, drawn flat over the generated base. [1 repo]
- A prompt starts from the owner's own brief plus a reference image. Hard colour laws written into a style doc made the art worse. [1 repo]
- A composite that must animate is generated twice: a clean plate without the moving part, and the part alone on transparent at the same framing. [1 repo]
- Art cut to a shape is generated as a full square image, so any mask works. A part baked into a bitmap cannot be rotated or recoloured alone: generate the asset again with that part in its new pose. [2 repos]

## Rounds and picks

- Generate 2–4 candidates per asset and lay them on one labelled contact sheet over the real card colour and on a dark ground, beside the siblings they join. The person picks by number in words; say which was picked and why. Nothing goes into the design file before the pick; then the cleaned, edge-checked cutout goes into its master variant and the screen is exported to verify. [5 repos]
- Keep the originals and every candidate on disk under numbered names next to the chosen file (older rounds in a subfolder), so a revert or a switch needs no new generation. Generated art lives in the project's folders by stage (raw sheet, split, upright, final), named in the report; a file the person hand-edits there and saves under the same name is re-imported. Previews go to the session folder, never into the person's own folders. [5 repos]

## Families and sets

- Generate one piece of a set first and get it approved; it is then the style reference for the rest. A family goes in one batch with the approved siblings and the game's in-game icons as references, all in one pose; single generations drift out of the family. [4 repos]
- For a matched family, generate the set in one image (a grid sheet per call, with the style reference), then slice it by script. Use a fixed canvas and baseline, a flat key-colour ground, and crop by an alpha threshold so faint pixels do not skew the box. The model may draw its own grid lines or labels: keep the clean cells only. [5 repos]
- A family redraw asks for the same set with one named change. Stragglers take an already-done sheet as a second reference. [4 repos]

## Prompts

- Every prompt carries its negatives, because the model adds them unasked: no gloss, glitter, bokeh, bevel, soft glow, sparkles or stars around the object, no text, labels, tiles or frames; a transparent background for icons. Glow comes from the UI layer. [4 repos]
- Flat, sticker-style UI art asks for flat fills with no gradient, glow or grain; a glow in the result is a defect. [when art-pipeline=ai-gen/mixed · 1 repo]
- Describe the shape language and the material in words and point at the game's own siblings, never at another game's asset. To drop thick black outlines, ask for edges defined by colour only. [4 repos]
- A tilted object is generated upright and symmetric and rotated afterwards; generated tilts came out warped. [1 repo]
- Asked to match a colour direction, the model pushes neutral chrome toward the reference's dominant warm tone: describe neutral surfaces as cool. [1 repo]
- A view described loosely drifts: spell out the camera (a top-down board: high angle, orthographic, no side walls, vertical edges vertical). [1 repo]
- UI strips (a plank, a bar): game UI asset, front view, edge to edge, plain solid key-colour background, no text, no shadows, then key the colour out. Backgrounds: crisp, not blurred, with theme detail at the edges. [1 repo]

## References

- Always attach the person's style reference (for icons, exports of the file's approved icon set) and spell the style out in words. Old placeholder art and smooth-gradient icons are never references for a new style. Without a style reference the output drifted or looked machine-made. [2 repos]
- A new icon in a set takes a sheet of its siblings as the reference: the straight front-view ones, not the soft or tilted ones; front view, symmetric, outer outline only, inner detail by shading. Show it beside its siblings before offering it. [1 repo]
- In a style transfer, a content reference can overpower the style reference (glossy plastic icons came back): drop the content reference and keep the style one. [1 repo]
- Upscale a small icon smoothly before using it as a reference; a nearest-neighbour upscale makes the model copy stair-stepped pixels. [1 repo]
- A mock gives the art: crop the art area just inside its border, upscale it 2×, and use it as the reference with an edit prompt (output this exact illustration; the only change: erase the listed UI overlays; do not add, move, restyle or brighten). A "recreate and extend" prompt shifts layout and brightness. [1 repo]
- A mock crop sets layout and colour only; the style is locked to the game: send the game's own UI material references and the UI around the spot with it, and name the game's line, fill and highlight style in the prompt. [1 repo]

## Edits and fixes

- Edit from the current image, never cut, paste or erase pieces: a changed detail, a removed part or a new symbol goes back through the generator with that image as the only reference and "keep everything, only change X"; mark the region when the change is local. A result off the mock is generated again, never patched with an overlay. [7 repos]
- An edit pass does not change an object's aspect ratio; fix proportions by hand. An upscale re-render may redraw details: forbid colour and detail changes and tell the person the result is no longer pixel-identical. [1 repo]
- Lock what the person did not ask to change: composite their original pixels back over a regenerated part. To move a subject, generate a clean plate without it and composite the original pixels at the new place; to widen an image, outpaint and paste the original centre back on top. [2 repos]
- Right expression, wrong layout: do not generate the whole scene again (faces drift); split the layers and composite them by script. A part hidden by a hand is generated whole on its own. [1 repo]
- Colour, brightness and tilt fixes go by script on the chosen image (hue-rotate one material, a colour variant by HSV recolour within a hue band keeping the dark outline pixels, brighten one band, straighten by the rotation with the smallest opaque box, clean the alpha edge), not by a new generation; removing only a background is a paint or code pass. A changed mood is generated in that tone; a darkening overlay was rejected. [4 repos]
- Grade a generated set once before placing it, never lift or desaturate the whole set afterwards (a post pass made icons silvery and was reverted). A grading pass that flattens light is offered as an option with a before and after image. [3 repos]
- A restyle of an existing art set recolours and retextures the shapes it has; a fresh generation from a generic prompt left the established style. Recolour only the part asked for: separate the region by its colour channel with soft coverage; an outline change touches only outline pixels; zoom-check the edges. [4 repos]

## Cleanup

- Clean every cutout before it enters the file: hard-edge the alpha (near-zero to 0, near-opaque to full), drop low-alpha dust, remap the 1–3 px fringe to the outline colour, kill speckle, upscale premultiplied. Check at 2× on a mid-dark ground; whole-image previews hide halos, seams and specks. [5 repos]
- Trim by an alpha box (not by corner pixels, which eats dark outlines), pad to a square, and resize in a separate step. [2 repos]
- Generated outlines often come out thinner than the family's: measure at render size and thicken with a dilation (blur plus threshold), trying a middle value first; recolour near-black pixels to the kit outline colour, keeping alpha. [2 repos]

## Tool habits

- The highest quality setting can be locked on an account: plan an upscale after the pick. When a model's quota runs out, switch model class and tell the person, and switch to a studio or creative mode when the owner sees grain, glitter or bokeh. [7 repos]
- A transparent result can preview as black: check the alpha channel before calling a generation failed. [2 repos]
- Content filters refuse ordinary game words (a weapon, a predator, sharp teeth): rephrase as a cartoon prop or a neutral description and carry on. [2 repos]
- Jobs can stay pending or fail on download, and whole batches fail at once: wait or resubmit before calling it a failure. A batch prompt with its materials left unfilled returns a single image. [2 repos]
- An upload of the person's own export can be refused as invalid: fall back to a text prompt and say so. [1 repo]
