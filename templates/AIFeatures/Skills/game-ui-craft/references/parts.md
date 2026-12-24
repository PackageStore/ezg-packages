# Checks per UI part

Review checks for common UI parts, beyond the lens rules in `SKILL.md`. Each line names the lens a finding goes under. Tags follow `game-profile` §Rule tags.

## States

- Lens 4. Locked shows the real content under a dark filter with one shared lock badge in a corner. An equipped or owned item gets a dark overlay over the whole cell, under its badge. A locked toggle is the Off toggle, faded, with a lock on the knob. A collectible adds a can-unlock state. [5 repos]
- Lens 4. A locked stage card: the subject as a dark silhouette over a lightly blurred, darkened backdrop, its glow following the silhouette, never the backdrop; the card keeps its brightness so it does not go dull beside the unlocked ones. [1 repo]
- Lens 4. A claimed or cleared marker is a plain thick tick on a disc. The active node glows tightly in the current stage's colour. A milestone count and its tick merge into one badge inside the frame's corner; a loose label hugging the popup's bottom edge reads as falling off. [2 repos]
- Lens 4. An overlay that marks a slot (claimed, a tutorial spotlight cut-out) follows that slot's own shape, rounded corners included; a generic rectangle or circle leaves corners poking out. [2 repos]
- Lens 4. A recharging skill slot shows only a cooldown ring, no percent text. [1 repo]
- Lens 4. A drop row that can yield several rarities shows a fanned stack of rarity cards with a neutral border, not one common card. An open chest is its own variant of the closed chest (lid back, light spilling out). [1 repo]

## Tabs and nav

- Lens 4. The selected tab keeps the idle tabs' shape and wins by scale and lift (a bigger raised icon plus its label, no plate behind it). Idle tabs use the same hue, darker but not muddy, and stay calm: no loud idle colour steals focus. A locked tab is visibly darker than an idle one. The bar docks full width into the safe area. [2 repos]
- Lens 8. The bottom nav stretches with screen width (its line and tab row fill it). Whether the selected tab keeps a fixed width or scales with the rest differed per game: read the brief or ask, then check a wide and a narrow frame. [2 repos]

## Progress bars

- Lens 4. Progress bars on one screen share one height, a centred number, and a fully rounded track the fill covers. A segmented bar has one divider per real step and turns continuous above about 10 steps. [1 repo]
- Lens 4. A reward milestone bar has exactly as many markers as reward slots, each under its slot, equal segments, a fill that shows the real value and a target badge large enough to read. Reward markers sit on the bar, never off its end. [2 repos]
- Lens 7. A resource that reaches thousands gets a counter, not a bar. [1 repo]

## Toasts

- Lens 4. A toast or error message is a real toast: centred, a dark translucent pill with white text and a thin light border so it reads on light popups and on the dark HUD, its shadow only at the bottom edge; never a pale strip of small text. [2 repos]
