# SwiftUI → FigCraft (code → design)

> **Safe-area rule (`.claude/rules/ui-safe-area.md`):** In production screen frames, `y 0` is the top edge of the safe area — never reserve status-bar, notch, or punch-hole padding at the top of the frame. Full-device preset/status-bar chrome below applies ONLY when the user explicitly requests a marketing/device-bezel showcase mock.

Translate SwiftUI source into a FigCraft design with FigCraft commands. This doc is the SwiftUI interpretation. The command rules are in `figcraft-use`, screen assembly in `figcraft-generate-design`, components, variants and variables in `figcraft-generate-library`. Load the ones the scope needs.

Assumes the shared context in [SKILL.md](../SKILL.md).

## 1. Decide the scope first

| SwiftUI source | FigCraft scope | Companion skill |
|---|---|---|
| One view or component (a `Button` style, a row, a card) | A component or component set | `figcraft-generate-library` |
| A screen (`NavigationStack { … }`, a `TabView` body, a route's `View`) | A frame built from components | `figcraft-generate-design` |
| A multi-screen flow plus shared tokens | Design system + screen frames | `figcraft-generate-library`, then `figcraft-generate-design` |
| Tokens only (colors, type, spacing) | Variable collections and styles | `figcraft-generate-library` |
| No target file yet | Make one first | `figcraft-create-new-file` |

If the scope is unclear, ask: a component set where the user wanted a screen (or the reverse) is costly to undo.

## 2. Discover before creating

- **Variables.** `variable.list`, and library variables in `library.list {assets: true}`. A semantic collection with iOS-style names (`label/primary`, `background/secondary`, `separator/non-opaque`)? Use it. If not, the HIG names in §4 are good defaults.
- **Components.** `component.list` and `library.list {assets: true}`: look for the controls you are about to translate (Button, Toggle, Slider, Segmented control, Navigation bar, Tab bar). Rebuilding makes duplicates.
- **Apple's iOS kit: FigCraft has none** (no community libraries). If the team keeps an iOS kit as a `.figcraft` library, enable it with `library.add {path}` and search it first. Otherwise build the system controls once as local components (`figcraft-generate-library`) and reuse them.
- **Code Connect links.** If `figcraft.connect.json` links components to SwiftUI source, follow it; do not make parallel components (`figcraft-code-connect`).
- **Device frames.** `frame.create {preset: "iPhone 16"}` makes a device-sized frame (the preset names are the app's frame tool list; an unknown name fails with `unknown preset`, so fall back to `width`/`height`). Common sizes: iPhone 16 393 × 852, iPhone 16 Pro 402 × 874. Chrome components (nav bar, tab bar, status bar) must have the same width as the screen frame. **This fixed width is only for the screen frame and the chrome.** Inside, use auto layout (`sizingH: "fill"` / `"hug"`), not absolute x / y.

## 3. Map SwiftUI structure to FigCraft structure

Translate the system meaning, not the pixels.

| SwiftUI | FigCraft |
|---|---|
| `NavigationStack { … }.navigationTitle(_)` | Nav bar at the top of the frame with the large title, optional back chevron and trailing action. A linked "Navigation Bar" component if one exists, else an auto layout frame (`layout: "vertical"`). |
| `.navigationSubtitle(_)` (iOS 26+) | Second line under the title. |
| `.toolbar { ToolbarItem(placement:) { … } }` | Icon or text buttons in the nav bar (top) or bottom toolbar, by placement. |
| `TabView { Tab("…", systemImage: "…") { … } }` | Bottom tab bar (a "Tab Bar" component if present). Each tab's content is its own screen frame. |
| `.sheet(isPresented:)` / `.fullScreenCover` | A separate frame, annotated as a modal, usually over a dim scrim frame. Link it with a prototype interaction if the file uses prototypes. |
| `List { Section { row } }` | Grouped table: section headers, rows as instances of one row component. The separator is part of the row and is **hidden on the last row of each section** (a boolean property). |
| `Form { … }` | Same as grouped `List`. |
| `ScrollView { LazyVStack { … } }` | Vertical auto layout frame (`clip: true` for the viewport). |
| `ScrollView(.horizontal) { LazyHStack { … } }` | Horizontal auto layout frame; cards as instances. |
| `VStack`, `HStack` | `layout: "vertical"` / `"horizontal"` with `gap`, `padding`, `mainAlign`, `crossAlign`; never absolute x / y for arranging contents. |
| `ZStack` | A frame without auto layout, or an auto layout child with absolute position; keep absolute placement for real overlap. |
| `Spacer()` | `mainAlign: "spaceBetween"` on the parent, or an empty child with `sizingH: "fill"`. No literal "Spacer" layer. |
| `Divider()` | `node.create {type: "line"}` with its stroke bound to a `separator/*` variable. Not a 1 px filled frame. |
| `LazyVGrid` / `LazyHGrid` | `layout: "grid"`, or horizontal auto layout with `wrap: true`; match what the file uses. |
| `GroupBox` | A rounded card with a header label; usually the file's "Card" component. |
| `Label("Text", systemImage: "x")` | Auto layout row `[icon, text]`; the icon from the file's Icon component or an imported SF Symbol SVG (§5). |

Use design-system components first. Custom shapes only where the design departs from a system control.

## 4. System colors → variables

Bind to (or create) variables with matching meaning. Never paste a hex.

| SwiftUI | Variable (suggested name) |
|---|---|
| `Color(.systemBackground)` | `background/primary` |
| `Color(.secondarySystemBackground)` | `background/secondary` |
| `Color(.tertiarySystemBackground)` | `background/tertiary` |
| `Color.primary` / `Color(.label)` | `label/primary` |
| `Color.secondary` / `Color(.secondaryLabel)` | `label/secondary` |
| `Color(.tertiaryLabel)` | `label/tertiary` |
| `Color(.quaternaryLabel)` | `label/quaternary` |
| `Color(.separator)` | `separator/non-opaque` |
| `Color(.opaqueSeparator)` | `separator/opaque` |
| `Color(.quaternarySystemFill)` | `fill/quaternary` |
| `Color.accentColor` | `accent/primary` (or the file's brand tint name) |
| `Color(red:green:blue:)` | a primitive variable if reused, else the raw value |

A project token (`Color.brandPrimary`, `Color("AccentColor")`): look for the matching variable before creating one. When you create variables (`variable.create`), set scopes (`variable.update {variable, scopes}`: fills for backgrounds, text fill for labels, stroke for separators); never leave every scope on. Set the iOS code syntax to the Swift name (`variable.update {variable, codeSyntax: {iOS: "Color(.systemBackground)"}}`) so `inspect.code` prints it on the way back.

**Dark mode:** one collection with Light and Dark modes (`variable.createCollection {name, modes: ["Light","Dark"]}`, values per mode). Show the dark screen by setting the mode on its frame: `variable.setMode {ids, collection, mode: "Dark"}`.

## 5. SF Symbols → FigCraft

**FigCraft has no SF Symbol helper** (Figma's `figma.util.getSfSymbolCharacter` has no counterpart). Never type a private-use codepoint by hand. Options:

1. The file's Icon component with an `instanceSwap` property, one component per symbol, each named with the symbol name (`chevron.right`). Best for reuse and for Code Connect.
2. Export the symbol as SVG from Apple's SF Symbols app, set `width`/`height` on the `<svg>` to the size, import it (`file.import {path}`), and bind its fill to a `label/*` variable so it tints with the text. Name the layer with the symbol name.

If a symbol has no SVG on disk and no component, tell the user; do not swap in another glyph.

Link the Icon component to `Image(systemName: …)` with Code Connect (`figcraft-code-connect`) so the next design → code pass prints SwiftUI directly.

## 6. Typography

Mirror SwiftUI text styles as FigCraft text styles (`style.create {type: "text", name, from}`), not as raw font settings on each layer.

| SwiftUI | Text style name |
|---|---|
| `.largeTitle` | `Large Title` |
| `.title` / `.title2` / `.title3` | `Title 1`, `Title 2`, `Title 3` |
| `.headline` / `.subheadline` | `Headline`, `Subheadline` |
| `.body` | `Body` |
| `.callout` | `Callout` |
| `.footnote` | `Footnote` |
| `.caption` / `.caption2` | `Caption 1`, `Caption 2` |
| `.system(…, design: .rounded)` | a style in `SF Pro Rounded` |
| `.fontWeight(.semibold)` | the Semibold face of the layer's style |
| `.custom("SomeFamily-Bold", size: 17)` | a style in that family at that size and weight; never swap in SF Pro silently |

SF Pro must be installed on the machine for FigCraft to draw it. After the first text layer, run `file.fontReport`: every family must be `available: true`. If only Inter is there, ask before substituting: Inter's metrics differ enough to break text fit.

**Custom fonts:**
1. The PostScript name in `.custom(_)` (`Foo-Bold`) is usually family `Foo` + style `Bold` in FigCraft. Set `fontFamily` and `fontStyle`, then read `warnings`: FigCraft says when it drew a nearer face.
2. A family that `file.fontReport` lists as unavailable: **stop and tell the user.** Install the font on the machine (or `font.download {family}` for Google Fonts and Noto, only when the user has turned downloads on). Never substitute silently.
3. Make each distinct custom font use its own named text style (`Brand/Display Bold 17`).

## 7. Modifiers: what to materialize

**Translate (visual):** `.padding`, `.frame(width:height:)`, `.cornerRadius`, `.background`, `.foregroundStyle`, `.font`, `.fontWeight`, `.shadow`, `.opacity`, `.overlay`, `.clipShape`, `.border`. `.glassEffect()` → a glass effect (`effects` glass entry) or a background blur effect style.

**Capture as annotations** (`annotation.add {id, text, category}`): modifiers with design intent but no look. Every file has the categories Development, Interaction, Accessibility and Content; add others (`Layout`, `Behavior`, `Testing`) once with `annotation.addCategory {name}`; adding one that exists fails.

| SwiftUI | Category | Note text |
|---|---|---|
| `.accessibilityLabel`, `.accessibilityHint`, `.accessibilityValue`, `.accessibilityAddTraits` | `Accessibility` | the exact string |
| `.accessibilityIdentifier` | `Accessibility` (or `Testing`) | the identifier |
| `GeometryReader` / `PreferenceKey` layout | `Layout` | one line, e.g. "width tracks parent via GeometryReader" |

Keep few, clear categories (`Accessibility`, `Layout`, `Behavior`).

**Drop (runtime only):** `.onTapGesture`, `.onAppear`, `.task`, `.environment`, `.preferredColorScheme` (that is a variable mode, §4), `.animation` (motion is not a static property; record it in Code Connect or a prototype interaction).

**Model as a variant:** `.disabled(_)` is a state: a `State=Disabled` variant, not a property on the instance. On a component with no `State` yet: `component.addProperty {id, name: "State", type: "variant", default: "Default"}` (it becomes a set), then `component.addVariant {id, property: "State", value: "Disabled"}`. Same for hidden, hover and pressed states.

## 8. Loop back with Code Connect

Once the component exists and the SwiftUI source is in the repo, link them (`figcraft-code-connect`, `language: "swiftui"`). The link makes the next design → code pass print the real SwiftUI call instead of a generated `struct`.

Link the project's **custom** components. FigCraft ships no built-in SwiftUI links for system controls, so linking a system control (a Toggle component to `Toggle(…)`) is allowed and useful here.

## 9. What NOT to translate

- **Previews**: `#Preview { … }` and `PreviewProvider` structs.
- **State plumbing** (`@State`, `@Binding`, `@Observable`, `@AppStorage`): show the rendered values, not the binding.
- **Conditional rendering** (`if isLoading { ProgressView() } else { … }`): one state in the main frame, the others as variants or separate frames.
- **`GeometryReader` / `PreferenceKey`**: auto layout covers it; annotate the intent (§7).
- **`@ViewBuilder` helpers**: inline the result; do not mirror the function as nested frames.
- **`.task` / `.refreshable` / `.searchable` hooks**: show the resulting states (loaded, empty, loading) as variants.

## Output

Per `figcraft-use`, every `batch` returns the created and changed ids. For SwiftUI → FigCraft:

1. **Inspect first.** Match the variables, text styles and components the file already has.
2. **Tokens before components.** Create variables (§4) before any view binds them.
3. **Components before screens.** Each SwiftUI view becomes a component before a screen uses it; do not inline.
4. **One screen at a time.** Build one, take a `screenshot`, get sign-off, then the next.
5. Save with `save_file`.
