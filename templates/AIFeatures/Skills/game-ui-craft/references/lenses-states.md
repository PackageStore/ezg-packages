# Lens checks: states, input, flow, buttons, prices

Detail of `SKILL.md` §Lenses 4, 5, 6, 9, 10 and 11. Read the sections the scope touches. Tags follow `game-profile` §Rule tags; the brief wins on conflict.

## 4. Feedback and states

- The more frequent, the shorter: HUD counters stay quiet in fast play (no flash or punch per tick), idle loops (pulse, bob) default to off and the few kept share one clock, and a strong pop is kept for rare moments. A new interactive part ships with its enter, press and exit motion in its first build. [2 repos]
- Results and loot read in order, one beat at a time (enter, build-up, payoff, idle), skippable; a reward worth celebrating lands as several pieces, never one icon once. [2 repos]
- Nothing looks tappable that is not. A label or a name never wears button art (bevel, drop shadow, button colour). One action is one button. A display players learned as information (a currency or stat readout) never quietly becomes a button: a new feature gets its own marker beside it. [3 repos]
- The state list comes from the game code, never the capture: how many states, when each shows, which can coexist, which icons differ. A rebuild or restyle that shows only the happy path fails. A component carries a state axis for every state the game shows, and no unused ones. [5 repos]
- Disabled and not enough currency are two states. Not enough keeps the button's colour and still answers a press (a toast says what is missing); disabled greys the button and its text. Grey means disabled or locked everywhere: a pressable grey button, or grey on a ready or claimable state, is a defect. A button that cannot be used yet keeps its shape and shows what is missing as text. [6 repos]
- A locked part says why: its unlock condition as text naming a goal the player can see (a quest by its HUD name, never an index); it stays pressable and answers with a toast, and a locked nav tab hides its notice dot. Zero tickets, or a choice costing more than the balance, is not enough, never locked. A free action available now says free and hides its countdown; a countdown for an action the button already offers is a finding. A state rule on a shared part is checked on every frame and screen that uses it. [1 repo]
- Reward and card states follow one ladder: claimable = accent border or tint, the cell pressable; claimed = dimmer plus a tick; locked = the real content under a dark filter with one shared lock badge, never a grey placeholder; just-received rewards sit in bright slots. A cleared node keeps its rarity colour and only gains the tick. Details: `references/parts.md` §States. [7 repos]
- State variants keep every icon and text at one size, pose and place: a state change changes colour only, nothing jumps. An Off icon is its On icon greyed with one slash. Selected never reuses the CTA colour: it gets its own marker (outline, check). [4 repos]

## 5. Input and navigation

- Pad: focus order follows the layout; ring always visible; a dialog takes focus and keeps it; no dead ends, no focus traps; back always goes back one level and undoes the newest player state first (drops a held pick before it closes the screen); confirm and cancel the same everywhere; lists wrap, grids need not. After a press that hides, swaps or re-renders a control, and after closing a sub-screen, focus lands on a sane control (the opener on close). Pad-sized targets on map screens; no drag-only action. Re-walk focus after every UI scale change. Prompts match the device and brand and switch when the device switches. An item's actions sit in its own hover card, never a second float beside it.

## 6. Flow and workload

- Presses to the goal for the core tasks, as a testable count; audit the core flow (hub → select → play → results). Menu depth, choices per screen (fewer when time matters, a highlighted default: Hick), defaults that are right, no memory tests: prompts stay visible. Compare items side by side (stat deltas). Errors are prevented first, explained second, undoable third. A mode the player cannot see causes slips: show it with two cues (NN/g modes). World cues come before a radar layer; a cluttered layer gets cut.
- Say each thing once: no value twice (a cost on the button and in a step label, "x/150" beside a bar that shows it, a level label beside a level badge, a title repeating its section ribbon). No red dot on an item whose visible button says the same; dots stay on menu entries. Keep a label where dropping it leaves a bare number. [3 repos]
- A list keeps its sort order when an item's state changes; only the badge updates. A row whose value is zero is hidden, not shown as +0. A grid's last row is filled with blank cells of the same card shape. A long reward calendar splits into week tabs. [3 repos]
- A feature that unlocks during a session shows its unlock progress from the first moment; a signal that shows only when it is almost ready reads as a feature that does not exist. A one-time feature-intro popup shows its best rewards large and says on the CTA that it is free. [2 repos]
- A long explanatory line becomes a compact chip in the HUD's icon language (icon, short label, timer pill), so a popup is not all text; a label so terse it loses its meaning is spelled out. [1 repo]
- Parallel purchase paths merge into one button that switches its price currency (tickets while they last, then gems), not two rows of ×1 and ×10. [when acquire=gacha · 1 repo]
- A purchase popup opened from a shop card keeps that card's art and background tone, so the tap reads as one continuous step; its art extends around the main item instead of a new scene. [1 repo]
- Decoration earns its place: borders, volume and a layered background that make buttons read as buttons and the screen feel finished stay. A UI too flat to tell what is pressable is a finding. Decoration that hides information, competes with the CTA, or differs between like items with no meaning (a glow on some cards only, read as a state) goes. [owner rule]

## 9. Tool pages

- A chart or report image a tool draws (a timeline, a balance page) is a tool page too: judge readability only, never the game's look.

## 10. Buttons and colour

- One button colour table for the whole game, colour by meaning, never by taste: a screen uses 2–3 button colours, and two meanings never share a colour on one screen. The secondary colour is set after research in other games. Choices of equal weight (two "Choose" cards) share one colour. A toggle keeps one colour, On shown by glow or outline. An event theme keeps the kit colours. [3 repos]
- One colour is kept for actions paid with real money or an ad, on every screen; a soft-currency or free action in it is a defect, and two buy buttons that spend different currencies wear two colours. An ad action shows the ad icon before its label and no currency or cost. [3 repos]
- A free or timer action never wears the ad face. A pay button's label and cost line centre as one ink group in every state; a row's cost lines share one height; a hidden cost icon collapses its row. A per-row claim is a row-size button inset concentric in its row; the default size is the screen's one CTA. [1 repo]
- The primary button colour belongs to buttons: a frame, pill, rim or card in it reads as a second button and sinks the real one. [1 repo]
- Red means missing, not enough, or danger, and nothing else. A price the player cannot afford: red border, white number; never red text on the button face. [owner rule]
- No white buttons. Nav and rail icons carry colour, never flat white; packs for sale stand out. [2 repos]
- Button text is one size across a screen or screen family and scales with the button: a label that does not fit widens its button, never shrinks alone, and a big button with small text fails. A button in a row fills most of the row's height with equal margins to the holder's top, bottom and side. [2 repos]
- A popup's primary action sits at its bottom. Two actions sit side by side on one row at one height, each trimmed to its label, the secondary clearly shorter; never two long buttons stacked. Button aspect ratios stay compact and hug their label (~60–70 % of button width): single modal CTA `2.5:1–3.5:1` (ceiling `4:1`), two side-by-side modal buttons `2:1–2.8:1` each, row/card buttons `1.5:1–2.5:1`, square/icon buttons `1:1`, Home hero CTA `3:1–4:1`; any stretched strip button over `4:1` is a defect. The home screen's main PLAY is its own chunkier component, unlike any kit button. [owner rule]
- Each rarity or rank has one hue on every screen (deck, gacha, results), no two share one, and the hues are fixed: a contrast conflict is fixed by lightness, saturation, the rank's background or the icon, never by swapping the hue. A desaturated rarity colour reads as disabled. [3 repos]
- Every ink outline in the kit (buttons, cards, slots, holders, tabs, bars) has one weight, only fine decoration thinner. Corner radii stay concentric, so no second rim shows at a corner. A bevel or shadow takes its colour from its own fill (one shared blue shadow leaves a blue rim on an orange card). Slanted shapes share one angle across a screen. [5 repos]

## 11. Prices and values

- A price is rounded up to a whole number where it is computed, so the number on the button is the number that leaves the wallet. No decimals; from 1000 use K, M, B. [when structure=continuous · 2 repos]
- The upgrade strip always shows at the bottom: a large card, BUY, ×1 / ×10 / MAX, an arrow on what the player can afford. [when structure=continuous · 2 repos]
- An inventory or wallet screen answers the next question: value of each kind and the total, how full it is, how much selling frees, the name of each kind. [when structure=continuous · 2 repos]
- A pay button carries its verb: the action large, the cost small (a line under it, or a price tab on its top edge: Free, or the ad icon and a time); a bare "14/10" is not read as an action. [2 repos]
- Rewards that matter sit in their own item slots, never in a sentence: the strip's label says when the player gets them, the amounts sit in the slots, and the total-value highlight stands out. [1 repo]
- In a tiered pack set each higher tier looks clearly fuller than the one below; a progressive series reads as growing containers (pile, bag, box, crate) with the item drawn at one size. [2 repos]
- A multiplier or value badge makes the number the focus (a ticket or chip carrying ×2), one component with a value variant, reused as the corner tag; a chip pasted flat onto pack art reads as a sticker. [2 repos]
