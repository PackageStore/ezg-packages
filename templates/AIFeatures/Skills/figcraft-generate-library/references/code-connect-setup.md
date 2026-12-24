# Code Connect setup (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

Only when the chosen scope includes Code Connect. The full workflow (templates,
placeholders, the repo's `figcraft.connect.json`, `figcraft-cli connect`) is in
the `figcraft-code-connect` skill; this is the library-build summary.

## 1. What it does

A link from a FigCraft component (or set) to its code component per language.
Dev Mode then shows the real import and call (`inspect.componentCode`) instead
of generated code.

## 2. The commands

| Figma MCP | FigCraft |
|---|---|
| `add_code_connect_map` (one mapping) | `codeConnect.set {id, language, importPath, name, template?}` → `{component, code, unknown}` |
| `get_code_connect_map` (verify) | `inspect.componentCode {id}` (`connected`), `codeConnect.export` |
| `send_code_connect_mappings` (bulk) | `codeConnect.import {json \| path}` with the JSON `codeConnect.export` writes |
| remove | `codeConnect.remove {id, language?}` |

Languages: `react`, `leptos`, `vue`, `swiftui`, `compose`, `arkui`, `flutter`.
`template` placeholders: `{property}` and `{property ? "a" : "b"}`; `unknown`
lists placeholders that are not properties. Example result:

```
import { Button } from "@/components/Button";

<Button state="Default" />
```

## 3. Variable code syntax

Token round-tripping goes through code syntax (`variable.update {codeSyntax}`,
`references/token-creation.md` §5); Dev Mode CSS prints `var(--name, <hex>)`.

## 4. Strategy

- **Per component** (preferred for new builds): `codeConnect.set` right after a
  component validates.
- **Final pass**: write the links file and `codeConnect.import` it once.
- **Hybrid**: per component while building, `codeConnect.export {path}` into the
  code repository at the end.

## 5. Verify

`inspect.componentCode {id}` on each connected set: `connected.code` shows the
import and call. `codeConnect.export` lists every link.

## 6. Constraints

- A link is per component set (a variant links through its set).
- `importPath` and `name` are taken as given; nothing checks the code exists.
- It works on a local, unpublished file (checked on 0.18.1).
