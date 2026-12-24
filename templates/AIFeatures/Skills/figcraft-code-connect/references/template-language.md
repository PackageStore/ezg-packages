# FigCraft Code Connect template language

Tested on FigCraft 0.18.1 headless (`figcraft-cli run`). A template is one string. Everything outside `{…}` is copied as written.

## Placeholders

`{Name}`: `Name` is a component property name as `component.properties` lists it (spaces allowed: `{Has Icon}`), or its code parameter name (`{hasIcon}`). Any other `{…}` is left as written and reported in `unknown`.

`{Name ? "a" : "b"}`: prints `a` when the property is true or set, else `b`. Only a property name before `?`. Both strings in double quotes, with no `{` or `}` inside. `{Variant === "Primary" ? "a" : "b"}` is refused with `template: write {Variant ? "a" : "b"}`.

## How values print

Component set `Button`: Variant (Primary|Secondary), Label (text, "Play"), Has Icon (boolean), Icon (instance swap; `Star` linked as `<StarIcon />` from `@/icons`).

React template `<Button variant={Variant} hasIcon={Has Icon} icon={Icon}>{Label}</Button>`:

```
import { Button } from "@/ui/Button";
import { StarIcon } from "@/icons";

<Button variant="Primary" hasIcon={true} icon={<StarIcon />}>{"Play"}</Button>
```

- Text and variant values print as string literals. In an attribute position `{X}` becomes `"value"`; as a child it becomes `{"value"}`.
- Booleans print `{true}` / `{false}` in an attribute.
- An instance swap prints the swapped component's snippet. When that component is linked for the language, its import is added. When it is not linked, a generated `<Heart />` prints with no import.
- Writing quotes around a placeholder doubles them: `variant="{Variant}"` → `variant="{"Primary"}"`. Write `variant={Variant}`.

SwiftUI template `GameButton({Label}, style: {Variant}, enabled: {Has Icon}) { {Icon} }`:

```
GameButton("Play", style: .primary, enabled: true) { StarIcon() }
```

- A variant prints as an enum case: lower camel case with a leading dot (`.primary`). Do not add your own dot.
- The instance swap printed `StarIcon()` (the link's `name`), not the Star link's SwiftUI template (`Image(systemName: "star.fill")`).

Slot property `Content` on `Card`, template `<Card>{Content}</Card>` → `<Card>{null}</Card>`, also after `instance.slotInsert` filled the slot.

## Where the snippet shows

- `codeConnect.set` result `code`: the snippet at the component's default values.
- `inspect.code {id: <instance>}`: the snippet with that instance's values, `connected: true`.
- `inspect.code {id: <frame>}`: the frame's generated code with each connected instance printed as its snippet, imports merged at the top.
- `inspect.componentCode {id}`: `connected: {importPath, name, template, import, code}`.
- `component.playground {id, properties, language}`: the snippet for any property values, on a copy; the file does not change.

## Link file

`codeConnect.export {path}` writes:

```json
{
  "links": [
    {"component": "Button", "importPath": "@/ui/Button", "language": "react", "name": "Button",
     "template": "<Button variant={Variant} hasIcon={Has Icon} icon={Icon}>{Label}</Button>"}
  ],
  "version": 1
}
```

`component` is the component or set **name**. `codeConnect.import` and `figcraft-cli connect publish` link each entry to every component or set with that name, so keep component names unique in a file. Unknown components and bad templates are skipped with a warning.
