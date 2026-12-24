---
name: figcraft-code-connect
description: "Create and maintain FigCraft Code Connect links that map FigCraft components (in a `.figcraft` file) to code components, with `codeConnect.set`, `codeConnect.export`/`import`, the repo's `figcraft.connect.json` and `figcraft-cli connect publish`. Use when the user mentions FigCraft Code Connect, connecting FigCraft components to code, `figcraft.connect.json`, or asks to map a FigCraft component to its code. FigCraft counterpart of figma-code-connect; for Figma `.figma.ts` templates use figma-code-connect."
disable-model-invocation: false
---

# FigCraft Code Connect

## Overview

A FigCraft Code Connect link ties a component (or a whole component set) to its code component, per language. Once linked, Dev Mode code (`inspect.code`, `inspect.componentCode`) prints the code component's import and a snippet from the link's template instead of generated markup. That is what makes design-to-code reuse the real component (`figcraft-design-to-code`).

A link has four fields per language:

| Field | Meaning |
|---|---|
| `language` | `react` (default), `leptos`, `vue`, `swiftui`, `compose`, `arkui`, `flutter` |
| `importPath` | module the import comes from (`@/ui/Button`). React prints `import { <name> } from "<importPath>";` |
| `name` | code component name (default: the generated name) |
| `template` | the snippet, with `{Property}` placeholders (default: a call passing every property) |

Links live in the `.figcraft` file. Their portable copy lives in the code repo as `figcraft.connect.json`. That file is the source of truth to commit. Write the link in the design file, export it to the repo, and publish the repo's file back into design files with the CLI.

Load `ezg-figcraft-bridge` first (connect, save, the missing-MCP rule).

> **FigCraft has no `.figma.ts` / `figma.code` templates and no `figma.connect()`.** Do not write `.figma.ts` or `.figma.tsx` files for FigCraft. The FigCraft template is a plain string with placeholders, documented in [references/template-language.md](references/template-language.md).

## Prerequisites

- A FigCraft MCP server is connected; the design file is open (`open_file {path}`).
- The component exists as a main component or component set in this file. Library copies are read-only: link the component in its library file, publish the library, then update.
- No plan, account or publishing is needed: links work on local components.

## Step 1: Find the components

The user may point at a frame, an instance or a variant.
- `run_command {command: "component.list"}` → every component and set `{id, name, type, page, instances}`.
- A frame: `node.find {root: frameId, type: "INSTANCE"}`, then `get_node {id, fields: ["mainComponent","mainComponentName"]}` per instance. For a variant, link its set: `component.properties {id}` returns `set`.
- Already linked: `inspect.componentCode {id}` → `connected` is `null` when not linked; `codeConnect.export {}` lists every link.

If everything is linked, tell the user and stop. Repeat Steps 2–6 for each component.

## Step 2: Read the component's properties

`run_command {command: "component.properties", params: {id}}` → for each property: `name`, `type`, `options` (variants), `default`, `preferred` (instance swap).

| Type | Meaning |
|---|---|
| `text` | text content (labels, titles) |
| `boolean` | a layer shown or hidden (has icon, disabled) |
| `variant` | enum options (size, style, state) |
| `instanceSwap` | swappable nested instance (icon, avatar) |
| `slot` | free content region |

`inspect.componentCode {id, language}` also lists each property's code parameter name (`Has Icon` → `hasIcon`) and the generated definition. Save the list for Step 4.

## Step 3: Find the code component

If the user did not name it:
1. If the repo has `figcraft.connect.json`, read its `importPath` values for the folder layout.
2. Search the codebase for a component with the component's name (`src/components/`, `components/`, `lib/ui/`, `app/components/`, or the engine's UI folder).
3. Read the candidates' props and compare with Step 2: matching variant types, size options, booleans, slot props.
4. Several match: pick the closest props match and say why.
5. None match: show the 2 closest and ask the user to confirm or give the path.

**Confirm with the user** before Step 4: which code component, where it lives, why it matches.

## Step 4: Write the link

```json
{"command": "codeConnect.set", "params": {
  "id": SET_ID, "language": "react", "importPath": "@/ui/Button", "name": "Button",
  "template": "<Button variant={Variant} disabled={Disabled} icon={Icon}>{Label}</Button>"}}
```

It returns `{component, language, code, unknown}`: `code` is the snippet for the default values; `unknown` lists placeholder names that are not properties. **`unknown` must be empty.** Fields left out keep their current value.

Map each property to a code prop where one fits. Never write an attribute name that is not in the code component's props. A property with no code prop is left out.

| Property type | Placeholder | Renders as (React; other languages in the reference) |
|---|---|---|
| `text` | `{Label}` | `"Play"` in an attribute, `{"Play"}` as a child |
| `variant` | `{Variant}` | the variant value: `"Primary"`; SwiftUI `.primary` |
| `boolean` | `{Disabled}` | `{true}` / `{false}` |
| `boolean`, conditional | `{Disabled ? "disabled" : ""}` | one of the two strings |
| `instanceSwap` | `{Icon}` | the swapped component's own connected snippet (its import is added); an unconnected one prints a generated `<Name />` |
| `slot` | `{Content}` | `{null}`: slot content is not emitted (0.18.1) |

Rules found by test (details in the reference):
1. Write placeholders bare: `variant={Variant}`, not `variant="{Variant}"` (that prints `variant="{"Primary"}"`).
2. Conditionals take a property name only: `{Prop ? "a" : "b"}`. No comparisons (`{Variant === "Primary" ? …}` is refused), and the two strings cannot hold `{` or `}`.
3. There is no value mapping (Figma's `getEnum`). A variant prints its own value. To print code values (`primary`, `sm`), rename the variant values to match the code: `component.editProperty {id, name: "Variant", value: "Primary", newValue: "primary"}`. Ask the designer first; the rename shows in the design file.
4. Every variant value must be valid in code, because each prints as is. Check all `options` from Step 2.
5. Connect nested components too. An icon or badge inside a connected component prints through its own link; link the child first (Step 4 on the child), then the parent.
6. Nested instances that are not properties cannot be read by a template (there is no `findInstance`). Expose the needed value as a property on the main (`component.addProperty`, `component.exposeInstance`), or leave it out.

## Step 5: Export to the repo

```json
{"command": "codeConnect.export", "params": {"path": "<repo>/figcraft.connect.json"}}
```

It writes `{version: 1, links: [{component, language, importPath, name, template}]}`, sorted. Commit it with the code. Save the design file (`save_file`).

Other design files take the links from the repo file:
- in a session: `codeConnect.import {path: "<repo>/figcraft.connect.json"}` → `{linked, warnings}` (links each entry to every component or set of that name);
- offline: `figcraft-cli connect publish <file.figcraft> --mappings <repo>/figcraft.connect.json --dry-run`, then the same without `--dry-run` (saves the file in place).

Remove a link: `codeConnect.remove {id, language?}`.

## Step 6: Validate

- `unknown` was empty for every `codeConnect.set`.
- **Try each variant and boolean**: `component.playground {id, properties: {Variant: "Secondary", Disabled: true}, language}` returns the snippet for those values without changing the file. Every snippet must be valid, correctly typed code against the code component's props.
- **Property coverage**: every property from Step 2 is used or left out on purpose. Ask the user about each one left out.
- **No hardcoded children**: instance-swap and child content comes from placeholders, never a component written from a layer name.
- `inspect.code {id: <a screen using it>, language}` shows the snippet in place, with the import.

## What FigCraft lacks (facts, 0.18.1)

- No JavaScript template API: no `getEnum` value maps, no `findInstance` / `findText` / `findLayers`, no `executeTemplate`, no `metadata.props` passed between templates, no `nestable` pills.
- No comparisons in conditionals; no braces inside conditional strings.
- Slot placeholders print `{null}`; slot content is not emitted.
- No suggestion tool for unmapped components (Figma's `get_code_connect_suggestions`): use `component.list` and `inspect.componentCode`.
- In SwiftUI, an instance-swap placeholder printed the nested component's link `name` as a call (`StarIcon()`) rather than its SwiftUI template. Check SwiftUI output with `component.playground`.
