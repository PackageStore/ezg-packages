# Icons and UI art

Read from `game-ui-art-craft` §Lenses 5, 6 and 7 when a task makes or places an icon, a glyph, a background or a piece of UI art. Generator method: `image-gen.md`.

## Icons and glyphs

- Icon meaning follows the item: read its name, description and effect in the data before drawing or redrawing it. Related stats (crit chance and crit damage) get clearly different symbols; figures appear only where the effect targets them; an action icon keeps its motion cue. [3 repos]
- A skill icon is the object on transparent plus a small flat effect moving in the object's direction: no plate, no big glow, no curved swoosh. [1 repo]
- One icon per concept across the file (one padlock, one clock, one heart). A generic icon never becomes one item's picture because it sits nearby; sibling tabs at one level each get their own icon in one style. A duplicate found → swap every use to the chosen one and delete the other. A vague note about an icon is asked back (which one) before any change. [2 repos]
- A new icon matches its set before it is placed: the same opaque-art box and margins (measured on the alpha of the exports, not the frame), the same outline convention and stroke weight relative to the icon size, bottoms lined up. A thin-stroked, glossy or edge-to-edge newcomer stands out. [3 repos]
- A new currency gets a silhouette distinct from its siblings: one big simple shape with a complete outline, previewed at real size beside them. Paired currency icons match in visual height and share a centre, not width, and one gem style serves the whole game (HUD, shop, banners). [2 repos]
- A ladder of ranks or tiers differs at a glance: each step adds one clear marker; a step that reads like its neighbour moves down the ladder instead of being restyled. Badge tiers keep the same core body size; higher tiers grow only by wings or a crown, so the slot layout holds. [2 repos]
- An icon or portrait in a card shows its whole art: no mask or rim crops an edge, the icon's own background fills the frame window, and same-type slots hold their icons at the same fill share, measured on visible pixels. [2 repos]
- A portrait in a cropped frame shows no hard cut edge: the cut hides behind the name plate, and an outline added after the crop matches the art's own line weight. A portrait icon reads best as a close crop (head and chest filling the frame), proved by a silhouette test at true size. [2 repos]
- An icon of an effect that lands on the other side shows the affected character in that side's colour, never the player's. [1 repo]
- An equipment icon's silhouette comes from the game's own prop, rendered flat and cut to 2–3 shapes, and keeps a visible grip or handle. [1 repo]
- Glyphs and HUD icons on changing backgrounds get an outer outline in the game's convention so they read on light rows and busy art. Every glyph of a family (arrows, plus, coins) takes the same stroke, with no drop shadow nobody asked for. [2 repos]
- Illustrations and icons keep the dark outline on the outer silhouette only; inside, masses are separated by darker tones of the same hue, never black lines. [owner rule]
- A small glyph scaled up turns blurry: redraw close buttons and lock glyphs as vectors at the size they are shown. [1 repo]
- A text contrast fail on a coloured button is fixed in the text's own stroke or value, never by darkening the kit sprite. A maxed or tier variant of a status icon is a hue shift of the existing sprite, not a new generation. [1 repo]
- Text over art reads through a dark soft pill behind each line plus the text outline; never darken the art or lay a gradient over it. [1 repo]

## Art placed on art

- Art added onto other art shares its view: a mark on a block's face follows that face's perspective and material (a flat sticker was rejected), a prop on a board matches the board's perspective, parts shown with a host object take its view and palette. Corner decorations hang from something visible and are re-checked when the frame changes. [4 repos]
- A flat cap on a diagonal object reads as wrong perspective: a trim is an elliptical band that follows the shaft. An object a body part goes into reads as that (a glove shows the fist and wrist). An emblem on a small object is a smooth, low-relief, high-contrast stamp; pitted detail turns to mush at icon size. [2 repos]
- A currency, gem or item drawn into art is the game's exact sprite: hand the real sprite over as the content reference or composite it in. A generic stand-in came back four times before that. [1 repo]
- Two pieces that share a prop reuse one generated prop image with the differing part composited on, and that part is a flat glyph in the game's outline, never a photoreal object. [1 repo]
- No decoration nobody asked for: no glow, rays, sparkles, stars, droplets, rivets, extra coins or scrolls around icons or cards. A glow that is asked for is one reused ray component sized to the item, not the card. A detail the owner names for removal is removed by a new generation, not by hiding a layer. [4 repos]
- A second variant of a set reuses the first one's props and material, rearranged or with another emblem and layout, so it reads as different without new objects nobody asked for. [2 repos]
- Art that floats on a card (packs, props) sits on a soft ellipse ground shadow in neutral black, never tinted by the themed background. [2 repos]
- Before replacing an image fill, read the layer's opacity and blend mode and keep them; content that needs another blend mode goes on its own layer. [1 repo]
- A splash or loading screen shows a scene of the game's premise with its signature motif and room for the logo. [2 repos]

## Backgrounds, patterns and layers

- A background or decor pattern is a token-bound fill plus a separate transparent pattern layer, never one opaque image, so colour and pattern change or hide on their own. Corner patterns go one layer per corner, rendered to the card size and rendered again when the card is resized. [3 repos]
- A seamless pattern is its own component with a tile fill: a square tile that wraps on both axes (a motif crossing an edge is repeated on the opposite edge and masked), each motif rotated about its own centre. Prove the join on a 2×2 render. Few motif types, low density, an even stagger; random scatter and crowded clip art were rejected. [4 repos]
- A texture over busy art is a near-solid tinted panel with light dots gathered along the bevel and fading out, delivered as separate layers (fill, dots in a mask group, emblem, edge line) so the owner can tune it; copy the tuned option back into the master. [1 repo]
- Keep art in editable layers, never flattened: character, confetti, sparkles and background parts stay apart. A ground, rays or glow, and the cut-out subject are separate layers; a glow painted into the image was called fake. A prop with changing contents is a back, a contents component and a front rim, so states switch by variant. [4 repos]
- Variable-length parts (chains, ropes) are tileable sprites. Overlays the engine already draws are not baked into the art. [2 repos]
- A generated background is made at the full frame size and the screen's aspect, with the UI zone left open, the subject's place set, and the same camera angle across sibling screens. A source of another aspect is fitted by width and extended, never cropped at the sides. [2 repos]
- Never stretch detailed or tilted raster art non-uniformly: widen a scene by extending it with its surface detail undistorted. [1 repo]
- Scene art behind a screen comes from the game's own frame with the HUD painted out and every character's feet on one line. [1 repo]

## Character art

- Polish an owner's rough sketch, never redesign it: keep the composition, the sizes and the roughness of its effects; fix only geometry that cannot be. [1 repo]
- A character shown through a mask is generated large, exported transparent at the sizes the UI uses, and masked inside the component, so a variant swap masks again by itself. The mask follows the drawn shape of its holder, measured, not a perfect circle. [1 repo]
- Swapping the subject of a banner keeps its painting style, setting and light by using the current banner as the reference. [1 repo]
- A defeat or greyed variant of an illustration is a filter on the original (saturation out, slightly darker), so the colour version comes back by turning it off; baked into its own image for the engine (§Lenses 8). [1 repo]
