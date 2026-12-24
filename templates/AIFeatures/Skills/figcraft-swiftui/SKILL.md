---
name: figcraft-swiftui
description: "SwiftUI ↔ FigCraft translation, both directions: implement a FigCraft design (`.figcraft` file) in SwiftUI (design → code), or push SwiftUI views, screens or tokens into a FigCraft file (code → design). Use when Swift, SwiftUI, iOS, iPhone or iPad comes up together with FigCraft or a `.figcraft` file: 'implement this FigCraft screen in SwiftUI', 'build this FigCraft design in Swift', 'push this SwiftUI view to FigCraft', 'mirror my Swift code in a FigCraft file'. FigCraft counterpart of figma-swiftui; for figma.com files use figma-swiftui."
disable-model-invocation: false
---

# FigCraft ↔ SwiftUI

Translation between FigCraft designs and SwiftUI code, both directions. This file is a router; the guidance lives in the references.

## Pick the direction

| Direction | Trigger | Reference |
|---|---|---|
| **Design → code** | SwiftUI in the user's iOS project from a FigCraft frame | [references/design-to-code.md](references/design-to-code.md) |
| **Code → design** | SwiftUI views, screens or tokens into a FigCraft file | [references/code-to-design.md](references/code-to-design.md) |

If a `.figcraft` file and `.swift` files are both present and no verb settles it, ask the user which direction before you load a reference.

## Shared context (both directions)

1. **Load `ezg-figcraft-bridge` first** (server choice, connect, save, the missing-MCP rule). Open the file with `open_file {path}`; find layer ids with `inspect_document {depth: 1, fields: ["name","type"]}` or `node.find {name}`.
2. **`inspect.code {id, language: "swiftui"}` is the read tool.** It returns real SwiftUI (`HStack`/`VStack`, `.padding(EdgeInsets…)`, `.frame(width:height:alignment:)`, `.offset`, `.font(.custom(…))`, `Color(red:green:blue:opacity:)`). It is a **structural reference, not output**: fixed frames, offsets and custom fonts approximate the layout. The `screenshot` of the frame is the source of truth in both directions.
3. **Tokens come from `inspect.properties {id}`**, not from the code. Each row carries the variable or style name in `token` (`brand/coral`, `Headline`). `inspect.code` names a color only when its variable has an iOS code syntax (`variable.update {variable, codeSyntax: {iOS: "Color.brandCoral"}}`); text styles never show in the SwiftUI code.
4. **SF Symbols: FigCraft has no SF Symbol support** (no glyph-to-name output, no name-to-glyph helper). Design → code: take symbol names from Code Connect snippets, layer names or annotations, and never guess a name from the picture. Code → design: import the symbol's SVG (exported from Apple's SF Symbols app) or use the file's Icon component.
5. **Recognize the iOS pattern, not the layer name.** Large title + back chevron + trailing action = `NavigationStack` chrome; a bottom row of icon + label pairs = `TabView`; repeating same-height rows with leading and trailing chrome = `List`. Match those system patterns instead of rebuilding them from primitives.
6. **Code → design writes with FigCraft commands.** Load `figcraft-use` before any write. A full screen: also `figcraft-generate-design`. Components or a design system: also `figcraft-generate-library`.

## What FigCraft lacks for iOS work (facts, 0.18.1)

- No SF Symbols (see 4).
- No Apple iOS UI kit library and no community libraries. Libraries are `.figcraft` files enabled with `library.add {path}` or shared from a `figcraft-server`.
- No HIG semantic tokens in the output; a color is a hex or your variable's code syntax.
- Variables export to JSON, CSS, Tailwind and Dart (`variable.export {format}`), not to Swift or an asset catalog.

## References

| Doc | When to load |
|---|---|
| [references/design-to-code.md](references/design-to-code.md) | Translating a FigCraft frame into SwiftUI |
| [references/code-to-design.md](references/code-to-design.md) | Pushing SwiftUI views, screens or tokens into FigCraft |
