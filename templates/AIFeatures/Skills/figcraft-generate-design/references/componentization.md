# Componentize repeated and reusable elements

Componentize on the first pass. Do not ship a flat tree of one-off frames and wait for a "now make it componentized" request.

- **Design-system instances are already components.** Where Step 2 found a component, instancing it is the preferred path.
- **For anything the design system lacks, make a local component when the element repeats or maps to a reusable source component** (`<ListRow>`, `<StatCard>`, `<NavItem>`). Build it **once**, make it a component, then place instances and set per-instance content. Do not hand-build N near-identical frames.
- **Mirror the source's component boundaries.** One source component maps to one main component.

```json
[
 {"command": "node.create", "as": "row", "params": {"type": "frame", "name": "List-Row", "x": MAIN_X, "y": 0,
   "props": {"layout": "horizontal", "gap": 12, "padding": [12, 16, 12, 16], "crossAlign": "center", "clip": false}}},
 {"command": "node.create", "as": "title", "params": {"type": "text", "name": "Title", "text": "Title", "parent": {"$ref": "row"}}},
 {"command": "component.create", "as": "rowMain", "params": {"ids": [{"$ref": "row"}]}},
 {"command": "component.addProperty", "params": {"id": {"$ref": "rowMain"}, "name": "Title", "type": "text", "layer": {"$ref": "title"}}},
 {"command": "instance.create", "as": "r1", "params": {"component": {"$ref": "rowMain"}, "parent": LIST_ID}},
 {"command": "instance.setProperties", "params": {"ids": [{"$ref": "r1"}], "properties": {"Title": "First item"}}},
 {"command": "instance.create", "as": "r2", "params": {"component": {"$ref": "rowMain"}, "parent": LIST_ID}},
 {"command": "instance.setProperties", "params": {"ids": [{"$ref": "r2"}], "properties": {"Title": "Second item"}}}
]
```

`component.create` keeps the layer's id: the frame becomes the main component in place. Move the master onto the `Components` page (`object.moveToPage` into its family `SECTION`, per `figcraft-hygiene` S-10 — never leave masters on `Screens`) and place only **instances** inside the view, as with design-system components. Add one text property per text the instances change; then instances never need direct `characters` edits.
