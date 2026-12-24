# FigCraft → SwiftUI (design → code)

Translate a FigCraft design into idiomatic SwiftUI. Assumes the shared context in [SKILL.md](../SKILL.md) (bridge loaded, `inspect.code` is a reference, the screenshot is the truth). The general design-to-code rules (reuse project components, every asset in place, verification) are in `figcraft-design-to-code`; this doc adds the SwiftUI part.

The tables are samples, not complete lists: use them to infer the mapping for similar input. If you reach for `ZStack`, `HStack` or `.offset(x:y:)` to imitate something the system already provides (a tab bar, toolbar, segmented control, list separator, material), stop and recognize the pattern (§3, §7).

## 1. Pull the design

Run in one `batch` (all read-only):

- `screenshot {ids: [frameId]}`: the visual target;
- `inspect.code {id: frameId, language: "swiftui"}`: the structural reference;
- `inspect.properties {id}` on the frame and on key children: values with their variable and style names;
- `inspect.assets {ids: [frameId]}`: images and icons to export;
- `annotation.list {ids: [frameId]}`: designer notes (accessibility labels, behavior).

If the id is a page or a non-renderable layer, `inspect.code` has nothing to work on: find the top-level frame with `get_node {id, depth: 1}` and use its id. Do not settle for the screenshot alone: exact texts and names live in the layer data, not in the picture.

## 2. Multi-screen files: scaffold navigation first

If the file holds more than one screen (onboarding, a tabbed app, a flow with several entry points), do not translate one screen at a time. Build the navigation, the gate and the shared data first.

1. **Pick the top-level container** from how the screens relate. The file's prototype links help: `proto.*` connections and flows (`get_node` shows interactions) say which screen opens which.
   - **Bottom tab bar repeated across screens** → `TabView` with one `Tab` per destination.
   - **Linear flow (Welcome → Sign in → Home)** → `NavigationStack`, gated by `@AppStorage("hasOnboarded")` or `@State` on the root. The stored flag decides the first screen on cold launch.
   - **Modal flow (Compose, Settings)** → `.sheet(isPresented:)` or `.fullScreenCover(isPresented:)`.
2. **Stub each screen** first (`ContentUnavailableView("Profile", systemImage: "person.crop.circle")` or `Text("TODO: Welcome")`) and wire the routing so you can click through before any layout exists.
3. **Set up sample data once** at the root (`@State` array or an `@Observable` model) so every screen reads the same shape.
4. **Then translate each screen** against the scaffold, simplest first to prove the data shape.
5. **A screen with an add or create affordance needs its destination built too** ("+" button, "Add" row, edit affordance). A row implies a detail `NavigationLink` only when it shows a trailing chevron or the user asks.

**Create / edit form.** A "New X" / "Edit X" screen is a `Form` with an inline title. The frame name decides presentation: "Sheet" / "Modal" → `.sheet` (wrap the `Form` in a `NavigationStack`, with an `xmark` `.cancellationAction`); "Nav Stack" / "Push" / "Drill" → a pushed `navigationDestination` (no cancel button). The confirm action is a `checkmark` `.confirmationAction` styled `.borderedProminent` (iOS 26: `.glassProminent`), `.disabled` until the form is valid. Use the semantic placements with glyphs, not text "Cancel" / "Done".

## 3. Recognize iOS patterns by structure, not names

Layer names vary. Recognize the HIG component from:
- **shape and position** in the frame (top region: title, nav bar; bottom region: tab bar, toolbar; repeating children of similar height: rows; full-width stacked cards: grouped sections);
- **the screenshot**;
- **layer names** as hints only;
- **the contents** (leading icon + trailing chevron → navigation row; leading icon + trailing toggle → settings toggle; large title at the top → `.navigationTitle(_, displayMode: .large)`).

| FigCraft structure | SwiftUI |
|---|---|
| Rounded cards grouped in sections | `List { Section { … } }` + `.listStyle(.insetGrouped)` |
| Labeled inputs, toggles, pickers in sections | `Form { Section { … } }` |
| Edge-to-edge rows, hairline separators, sticky uppercase headers | `List { … }` + `.listStyle(.plain)` |
| Rows with leading icon, label, trailing chevron | `NavigationLink` rows in a `List` |
| Full-screen view with a large title | `NavigationStack` + `.navigationTitle(…)` |
| Bottom bar with icons + labels | `TabView` with `Tab { … }` |
| Card stack, vertical scroll | `ScrollView { LazyVStack { … } }` |
| Card stack, horizontal scroll | `ScrollView(.horizontal, showsIndicators: false) { LazyHStack { … } }` |
| Sheet pulled from the bottom | `.sheet(isPresented:)` |
| Search pill + round icon button at the bottom | `.searchable(…)` + `.toolbar { ToolbarItem(placement: .bottomBar) }` (iOS 26+) |

`.listStyle(.plain)` must be **explicit** for edge-to-edge lists: the default inside a `NavigationStack` is inset grouped.

**Reach for `List` / `Form` before `VStack` + `Divider`.** Similar rows with hairlines are a `List`; labeled inputs are a `Form`. A hand-built `VStack { Row(); Divider(); … }` loses separators, insets, swipe actions, selection and scrolling. `VStack` is for a small cluster of unlike content.

## 4. Colors

`inspect.code` prints colors as `Color(red:green:blue:opacity:)`, or as the variable's iOS code syntax when one is set. Use `inspect.properties` to get the variable name behind each color, then walk this order:

1. **Project tokens** when they exist: `Color.brandPrimary`, `Color("AccentColor")`, a tokens file (`Color+*.swift`, `Theme.swift`, `Tokens.swift`), or a color set in `Assets.xcassets`. Match by the variable's role.
2. **System HIG colors** when the variable's name or role says it is one (`background/primary` → `Color(.systemBackground)`, `label/secondary` → `Color.secondary`, `separator` → `Color(.separator)`). Dark mode comes free.
3. **The file's own color variables → a named color set** in `Assets.xcassets` with the variable's name (`brand/coral` → `BrandCoral`), keeping the **exact** value and adding a dark appearance when the collection has a Dark mode (`variable.export {format: "json"}` gives every mode's value). Reference it as `Color("BrandCoral")`. **Never remap a brand color to a system color** (`Color.red`).
4. **Raw `Color(red:green:blue:)`** only for a one-off value with no variable.

**Brand accent → `AccentColor`.** A single brand tint used across controls (buttons, toggles, progress) goes into the `AccentColor` color set. A variable used on one element type (a badge, a kicker label) becomes its own color set, not `AccentColor`: putting it there recolors every system control. If the frame does not show what color interactive controls use, leave `AccentColor` at the Xcode default and flag it.

To make the next pass print token names directly, offer to set iOS code syntax on the variables: `variable.update {variable, codeSyntax: {iOS: "Color(\"BrandCoral\")"}}`. That edits the design file; ask first.

## 5. SF Symbols

FigCraft does not output SF Symbol names. Sources, in order:
1. a Code Connect snippet (`figcraft-code-connect`) for that icon component: use it verbatim;
2. the icon layer or component name when it is an SF Symbol name (`chevron.right`, `square.and.arrow.up`);
3. an annotation on the layer.
Otherwise export the icon (`file.exportLayers {ids, assets: true, dir}`) and ask the user whether a matching SF Symbol should replace it. Never guess a symbol name from the picture.

## 6. Code Connect snippets

A component linked for SwiftUI (`codeConnect.set {language: "swiftui"}`) prints its snippet inside `inspect.code`, and `inspect.componentCode {id, language: "swiftui"}` gives `connected.code`. **Use it verbatim**: the link holds the team's mapping. Fill placeholders like `action: action`; do not restyle.

An unlinked component prints as a generated `struct <Name>: View` with its properties as `var` parameters. Treat it as a reference: find the matching SwiftUI component in the project (grep the name) and use it.

**Snippets that match a SwiftUI control — use the control.** A component named or shaped like a system control is drawing the system look:

| Component | SwiftUI |
|---|---|
| Segmented control | `Picker(…, selection: $sel) { … }.pickerStyle(.segmented)` |
| Toggle / Switch | `Toggle(…, isOn: $on)` |
| Slider | `Slider(value: $v, in: …)` |
| Stepper | `Stepper(…, value: $v)` |
| Picker / Menu | `Picker(…, selection: $sel) { … }` |
| Date picker | `DatePicker(…, selection: $date)` |
| Progress bar | `ProgressView(value: …)` |
| Spinner | `ProgressView()` |
| Text field | `TextField(…, text: $text)` |
| Button | `Button(…) { }` |

Go custom only when the design departs from the system look (other shape, colors that are not a tint, custom selected state).

**Navigation chrome → toolbar APIs:** a top bar with title, back chevron and trailing buttons is `.navigationTitle("…")` + `.toolbar { ToolbarItem(placement: .topBarTrailing) { … } }`, using the literal title text from the layer. A centered small title → `.navigationBarTitleDisplayMode(.inline)`; a large left title → `.large`. A bottom tab bar is `TabView { Tab("…", systemImage: "…") { … } }`; a separate search pill is `Tab(role: .search)`.

**Device chrome — discard:** status bar, home indicator and device bezel layers belong to the mock, not the app.

**Toolbar buttons:** a tinted round toolbar button is `Button { … } label: { Image(systemName: "checkmark") }.buttonStyle(.borderedProminent)`; iOS 26 draws the glass circle. Do not rebuild it with `.frame` + `.background` + `.clipShape(.circle)`.

## 7. Glass and materials (iOS 26)

FigCraft has glass effects (`effects` with glass radius, refraction, dispersion). When a layer uses one, or a background blur, on a **custom** floating surface, map it to `.glassEffect()` or `.background(.regularMaterial, in: .capsule)`. `Button`, `TabView` and `.toolbar` content already get the system material: adding `.glassEffect()` to them double-renders. When in doubt, write the plain control. A soft fade at a scroll edge → `.scrollEdgeEffectStyle(.soft, for: .top)` / `.bottom`.

## 8. Typography

`inspect.code` prints every text as `.font(.custom("<family>", size: N).weight(.w))`, even with a text style applied. Read the style name from `inspect.properties` (Typography row `Font`, `token`).

**Named text styles → Dynamic Type.** Map the style name, not the size:

| Style name | SwiftUI |
|---|---|
| Large Title | `.largeTitle` |
| Title 1 / Title1 | `.title` |
| Title 2 | `.title2` |
| Title 3 | `.title3` |
| Headline | `.headline` |
| Subheadline | `.subheadline` |
| Body | `.body` |
| Callout | `.callout` |
| Footnote | `.footnote` |
| Caption 1 | `.caption` |
| Caption 2 | `.caption2` |

`…/Emphasized` keeps the style and adds weight: `.font(.body).fontWeight(.semibold)`. Strip leading or optical prefixes (`Tight Leading/Title 3/Emphasized` → `.title3` + semibold, with `.lineSpacing` only when the leading shows). Spaces and case in the name do not matter.

**No style applied, SF Pro at a standard size:** use the text style.

| Size + weight | SwiftUI |
|---|---|
| 34 Regular | `.largeTitle` |
| 28 Regular | `.title` |
| 22 | `.title2` |
| 20 | `.title3` |
| 17 Semibold | `.headline` |
| 17 Regular | `.body` |
| 16 | `.callout` |
| 15 | `.subheadline` |
| 13 | `.footnote` |
| 12 | `.caption` |
| 11 | `.caption2` |

Use `.system(size:)` only when no style fits (a big display number), and base it on a text-style metric so it tracks Dynamic Type.

**SF Pro variants:** `SF Pro Rounded` → `.system(size:, weight:, design: .rounded)`; `SF Pro Expanded/Condensed/Compressed` → keep the style and add `.fontWidth(.expanded)` (or `.condensed`, `.compressed`). Never `.custom("SF Pro …")` for these, and never drop the width.

**Non-Apple fonts — flag and ask.** If the family is Inter, Helvetica, Roboto or any non-SF family, do not silently write `.custom("Inter", size: 17)`. Tell the user SF Pro gives Dynamic Type, optical sizes and symbol tinting, and ask whether to substitute. Inter is FigCraft's default text font, so it often appears without intent. To keep a custom font, scale it: `.font(.custom("BrandSans-Bold", size: 17, relativeTo: .body))`, picking `relativeTo:` by the text's role.

Absolute line heights and SF Pro's negative tracking: usually ignore.

## 9. Assets

There are no download URLs. Export each asset to disk: `file.exportLayers {ids: [frameId], assets: true, dir}` (icons as SVG, images as PNG), or `export {ids: [layerId], format, scale: 3, path}` for @3x PNG. Add them to the asset catalog and reference them by name. Never leave `inspect.code`'s `Image("Vector")` placeholders in app code.

No bytes for an asset: **stop and tell the user** before substituting. Fallbacks: an SF Symbol placeholder (`person.crop.circle.fill`), initials in a colored circle, a `Color(.systemGray5)` rect. Never a random photo.

## 10. What NOT to copy from the reference code

- **Fixed frames and `.offset`.** Use `HStack`, `VStack`, `Spacer`, `.padding`, `.frame(maxWidth: .infinity)`. `inspect.code`'s `.frame(width: 390, height: 844, alignment: .topLeading)` on a screen is the artboard size, not layout.
- **`Color.white` / `Color.black` screen backgrounds**: use `Color(.systemBackground)`; for dark-only apps, `.preferredColorScheme(.dark)` at the root.
- **Color emoji as design content**: ask whether to keep it or use SF Symbols (they tint, scale with Dynamic Type and render reliably).
- **Hand-drawn blur or glass stacks**: system materials (§7).
- **A separator drawn on every row of a list**: `List` draws them.
- **Device chrome assets** (status bar glyphs, bezels).
- **A top row of back chevron + centered title + trailing button**: `NavigationStack` chrome (§6).
- **A bottom row of 4–5 icon + label pairs**: `TabView`.
- **`Image("Line")` for a line layer**: `inspect.code` prints lines as image assets. A full-width hairline is a `Divider()` (or the `List` separator).
- **`Divider().frame(width: 1, height: 36).background(…)`**: for a vertical rule use `Rectangle().fill(Color(.separator)).frame(width: 1, height: 36)`.
- **`.offset` on flowing content**: use the stack flow or `.overlay(alignment:)`. Offsets are fine for deliberately placed decoration.
- **A chart drawn from rotated rectangles and ellipses**: Swift Charts (`LineMark`, `PointMark`, `BarMark`).
- **Selection as an `Int` plus a parallel `[String]`**: an enum, `CaseIterable` (and `Identifiable` if iterated).
- **Empty `Button {} label: { … }`**: at least `Button(action: { /* TODO */ }) { … }`.
- **Round icon buttons from `.frame().background(Circle())`**: `.buttonStyle(.bordered)` + `.buttonBorderShape(.circle)` + `.controlSize(.large)`.
- **A full-bleed image padded with its text**: let the image span the width; pad only the text.
- **A frame named `Sheet` / `Modal` / `Popover`**: build it as `.sheet` / `.popover` content with a dismiss control, not an inline subview.
- **Padding that repeats a container's own insets**: `List`, `Form`, `NavigationStack` and the safe area already inset. Add padding only where the design departs from the default; prefer `.padding()` and `.listRowInsets(…)`.

## Output

Write the SwiftUI into the user's project where they ask (or propose a place). Standard SwiftUI modifiers always beat transliterated fixed frames and offsets from the reference.
