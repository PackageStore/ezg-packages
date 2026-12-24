# Discovery phase (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

Discovery reads the code and the FigCraft file before any mutation. The code
half is the same as in `figma-generate-library/references/discovery-phase.md`
§1 (read it for token-source search order, CSS custom properties, Tailwind,
DTCG, CSS-in-JS, iOS and Android sources, dark mode, shadows, typography and
components): nothing there depends on the design tool. This file covers the
FigCraft half.

## 1. Code → tokens shortcut

FigCraft reads the Figma REST "local variables" JSON
(`GET /v1/files/:key/variables/local`) with `variable.import {variables: <object | JSON text | path>}`;
collections join same-named collections, values go by mode name. When a
codebase already has its tokens as JSON, converting them to that shape and
importing is an alternative to building them step by step (`scripts/tokens.py`).
`variable.export {format: "json"}` writes the same shape, so export a small
FigCraft collection first to see the exact layout before writing a converter.

## 2. FigCraft file inspection

One read: `python3 <scripts>/inspect.py --file F` (pages, components and sets,
collections with modes and counts, variables, styles, libraries, missing
fonts). Live equivalents over MCP:

| Need | Command |
|---|---|
| Pages | `page.list` |
| Collections, modes, variables (names, types, scopes, values) | `variable.list` |
| Components and sets (page, instance count, folder) | `component.list` |
| One set's properties | `component.properties {id}` |
| Styles | `style.list {type?}` |
| Naming inside a component | `get_node {id, depth: 4, fields: ["name", "type"]}` |
| Libraries | `library.list {assets: true}` |

## 3. Library discovery

FigCraft has no `get_libraries` / `search_design_system`. Libraries are
`.figcraft` files published with `library.publish` (or a FigCraft server with
`library.publishToServer`) and enabled in a file with `library.add {path}`.

- `library.list` → the libraries this file has enabled (version, updates,
  errors) and what this file publishes. `library.list {assets: true}` adds each
  library's components, styles, collections and variables — that listing is
  the search: match names in it.
- No libraries listed means none are enabled; there is no org-wide catalog to
  page through. Record "no design system assets available" only after
  `library.list {assets: true}` and the local inventory both come back empty.
- Reuse a library component with `library.place {library, component, x, y}` or
  `library.import` (a local read-only main to instantiate); a variable with
  `library.importVariable` / `library.bindVariable`; a style with
  `library.applyStyle`; a collection with `library.extendCollection` (local
  overrides per mode).

Reuse / rebuild / wrap rules are the same as in the skill's §5.

## 4. Building the plan

Before mutating, print:

**Token → variable mapping**

| Code token | Value(s) | FigCraft collection | Variable name | Type | Scopes | Code syntax |
|---|---|---|---|---|---|---|

**Component → component set mapping**

| Code component | Props / variants | FigCraft set | Axes | Properties | Exists? |
|---|---|---|---|---|---|

**Gaps**: tokens in code with no variable, variables with no code token,
components in code with no set, sets with no code component, values that differ.

FigCraft type limits: variables are `color`, `number`, `string`, `boolean`.
Code tokens for durations or easing curves have no FigCraft variable type:
list them as gaps (or as `number` / `string` variables if the user agrees).

## 5. Conflict resolution

Same as `figma-generate-library`: code wins for values the product ships;
FigCraft wins for names designers rely on (keep the name, put the code name in
code syntax and Code Connect); otherwise ask (skill §6, Decision forks).
