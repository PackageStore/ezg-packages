# FigCraft commands by area

Baseline command index by area (updated for FigCraft `0.20.0` highlights: `icons.*`, `design.{audit,fix,assert,rules}`, `component.createSet`, `library.relink`, `inspect.{designContext,compare,contrast}`, `file.exportAssets`, `text.{usedFonts,calculate}`, `image.vectorize`, `motion.*`, `responsive.*`, nested `node.create {children}`). `*` = undoable. For exact `0.20.0` params (716 commands), use live `list_commands {filter: "<id>"}` or search `.claude/skills/ezg-figcraft-bridge/references/commands.txt`.

## Layers (create, set, find)

- `node.create` * — Create layer `{type: rectangle|ellipse|polygon|star|line|arrow|vector|text|frame|section|component|slice, x?, y? , width?, height?, …}`
- `node.set` * — Set properties `{ids?, props — every key: see core.md § node.set keys}`
- `node.get` — Get layer `{id, fields?: [node keys], outline?: bool}`
- `node.find` — Find layers `{root? , name?, type? , text?, component? , limit?}`
- `node.reparent` * — Move layer into `{ids?, parent, index?}`
- `node.reorder` * — Reorder layer `{id, index}`

## Frames

- `frame.create` * — Create frame `{preset? , x?, y?, width?, height?, parent?, index?, name?, props?, select?}`
- `frame.swapOrientation` * — Swap orientation `{ids?}`
- `frame.presets` — List frame presets

## Shapes

- `shape.rectangle` * — Rectangle `{x, y, width, height, parent?, index?, name?, props?, select?}`
- `shape.ellipse` * — Ellipse `{x, y, width, height, parent?, index?, name?, props?, select?}`
- `shape.polygon` * — Polygon `{x, y, width, height, parent?, index?, name?, props? {pointCount}, select?}`
- `shape.star` * — Star `{x, y, width, height, parent?, index?, name?, props? {pointCount, innerRadius}, select?}`
- `shape.line` * — Line `{x, y, width , parent?, index?, name?, props? {rotation}, select?}`
- `shape.arrow` * — Arrow `{x, y, width , parent?, index?, name?, props?, select?}`

## Text

- `text.create` * — Text `{text | characters, x, y, parent?, index?, name? , width? , props? , select?}`
- `text.onPath` * — Text on path `{text? , path? , start? , flip?}`
- `text.pathOptions` * — Text path options `{start? , flip?, ids?}`
- `text.removeFromPath` * — Remove text from path `{ids?}`
- `text.bold` * — Bold `{ids?}`
- `text.italic` * — Italic `{ids?}`
- `text.underline` * — Underline `{ids?}`
- `text.strikethrough` * — Strikethrough `{ids?}`
- `text.link` * — Create link `{url, ids?}`
- `text.bulletList` * — Bulleted list `{ids?}`
- `text.numberList` * — Numbered list `{ids?}`
- `text.alignLeft` * — Align left `{ids?}`
- `text.alignCenter` * — Align center `{ids?}`
- `text.alignRight` * — Align right `{ids?}`
- `text.alignJustify` * — Justify `{ids?}`
- `text.sizeUp` * — Increase font size `{ids?}`
- `text.sizeDown` * — Decrease font size `{ids?}`
- `text.weightUp` * — Increase font weight `{ids?}`
- `text.weightDown` * — Decrease font weight `{ids?}`
- `text.lineHeightUp` * — Increase line height `{ids?}`
- `text.lineHeightDown` * — Decrease line height `{ids?}`
- `text.trackingUp` * — Increase letter spacing `{ids?}`
- `text.trackingDown` * — Decrease letter spacing `{ids?}`
- `text.caseOriginal` * — Original case `{ids?}`
- `text.caseUpper` * — Uppercase `{ids?}`
- `text.caseLower` * — Lowercase `{ids?}`
- `text.caseTitle` * — Title case `{ids?}`
- `text.caseSmallCaps` * — Small caps `{ids?}`
- `text.case` * — Letter case `{case: original|upper|lower|title|smallCaps, ids?}`
- `text.decoration` * — Decoration `{decoration: none|underline|strikethrough, ids?}`
- `text.listStyle` * — List style `{style | list: none|bulleted|numbered, ids?}`
- `text.wrapStyle` * — Wrap style `{style: auto|balance|pretty, ids?}`
- `text.direction` * — Text direction `{direction: auto|ltr|rtl, ids?}`
- `text.directionAuto` * — Text direction: auto `{ids?}`
- `text.directionLtr` * — Text direction: left to right `{ids?}`
- `text.directionRtl` * — Text direction: right to left `{ids?}`
- `text.paragraphIndent` * — Paragraph indent `{indent , ids?}`
- `text.paragraphSpacing` * — Paragraph spacing `{spacing , ids?}`
- `text.maxLines` * — Max lines `{lines , ids?}`
- `text.setFeatures` * — OpenType features `{features: {tag: bool | null }, replace? , id?/ids?}`
- `text.setVariations` * — Variable font axes `{variations: {axis: number | null }, replace? , id?/ids?}`
- `text.preview` — Preview a change `{command: style.apply|library.applyStyle|text.setVariations|text.style|node.set|fill.set|stroke.set|selection.setPaint…}`
- `text.endPreview` — End text preview
- `text.set` * — Set text `{id?, characters | text}`
- `text.style` * — Style text range `{id?, start?, end?, fontFamily?, fontStyle?, fontWeight?, fontVariations? | variationSettings?, fontSize?, lineHeight?…}`
- `text.edit.begin` — Edit text `{id, caret?}`
- `text.edit.insert` * — Type text `{text}`
- `text.edit.key` * — Text key `{key: Backspace|Delete|Left|Right|Up|Down|Home|End|Enter|Tab|Escape|SelectAll, shift?, alt?, cmd?}`
- `text.listIndent` * — Indent list
- `text.listOutdent` * — Outdent list
- `text.edit.caret` — Set caret `{index, extend?}`
- `text.edit.selectWord` — Select word `{index}`
- `text.edit.selectLine` — Select line `{index}`
- `text.edit.preedit` — Compose text `{text , cursor?}`
- `text.edit.selection` — Text selection
- `text.edit.end` — Stop editing text
- `text.openLink` — Open link
- `text.fonts` — List fonts `{family? , style?, features? , axes?}`
- `text.rescanFonts` * — Rescan installed fonts
- `text.loadFont` * — Load font file `{path | data}`
- `text.missingFonts` — Missing fonts
- `text.refit` * — Fit text to fonts `{ids?}`
- `text.fit` * — Fit text to its box `{ids? , maxLines? , minSize? , orphans?}`

## Vectors

- `vector.create` * — Vector `{path | points [[x,y],..], closed?, x?, y? , width?, height? , parent?, index?, name?, props?, select?}`
- `vector.flatten` * — Flatten `{ids?}`
- `vector.outlineStroke` * — Outline stroke `{ids?}`
- `vector.reverse` * — Reverse path direction `{ids?}`
- `vector.fillRule` * — Set fill rule `{ids? | id?, region? , rule: nonZero|evenOdd}`
- `vector.reverseLoop` * — Reverse loop `{ids? | id?, region, loop}`
- `vector.simplify` * — Simplify vector `{ids?, tolerance?}`
- `vector.offset` * — Offset path `{ids?, offset}`
- `vector.join` * — Join selection `{ids?}`
- `vector.smoothJoin` * — Smooth join selection `{ids?}`
- `vector.edit.begin` — Edit vector `{id? | ids?}`
- `vector.edit.end` — Done editing
- `vector.edit.state` — Vector edit state
- `vector.edit.tool` — Vector edit tool `{tool: move|pen|bend|paint|lasso|cut|eraser|width}`
- `vector.edit.select` — Select points `{vertices?: [i, ...], segments?: [i, ...], handles?: [[segment, start], ...], regions?: [i, ...] , id? , add?}`
- `vector.edit.selectAll` — Select all points
- `vector.edit.moveVertices` * — Move points `{vertices?, dx, dy}`
- `vector.edit.nudge` * — Nudge points `{dx, dy}`
- `vector.edit.position` * — Point position `{x?, y?}`
- `vector.edit.setHandle` * — Set handle `{segment, start , x, y , independent?}`
- `vector.edit.moveHandles` * — Move handles `{dx, dy , handles?: [[segment, start], ...] , independent?}`
- `vector.edit.mirroring` * — Handle mirroring `{mode: none|angle|angleAndLength, vertices?}`
- `vector.edit.smooth` * — Smooth or sharpen points `{vertices?, smooth?}`
- `vector.edit.bend` * — Bend segment `{segment, t , x, y}`
- `vector.edit.addVertex` * — Add point `{segment, t}`
- `vector.deleteHeal` * — Delete and heal selection `{vertices?}`
- `vector.edit.delete` * — Delete points `{vertices?, segments?}`
- `vector.edit.cornerRadius` * — Point corner radius `{radius, vertices?}`
- `vector.edit.strokeCap` * — Point stroke cap `{cap: none|round|square|lineArrow|triangleArrow|reversedTriangle|circleFilled|diamondFilled|null , vertices?}`
- `vector.edit.strokeJoin` * — Point stroke join `{join: miter|bevel|round|null , vertices?}`
- `vector.edit.paint` * — Paint bucket `{x, y}`
- `vector.edit.cut` * — Cut path `{segment, t?}`
- `vector.edit.erase` * — Erase `{points: [[x, y], ...] , radius?}`
- `vector.edit.connect` * — Connect points `{a, b}`
- `vector.edit.lasso` — Lasso select `{points: [[x, y], ...] , add?}`
- `vector.edit.pen` * — Pen point `{x, y , dx?, dy?}`
- `vector.edit.penEnd` — End pen path
- `vector.edit.bounds` — Selected points' bounds
- `vector.edit.resize` * — Resize points `{width?, height?, center?}`
- `vector.edit.rotate` * — Rotate points `{angle , cx?, cy?}`
- `vector.edit.transform` * — Transform points `{matrix: [a, b, c, d, e, f] , vertices?}`
- `vector.edit.widthPoint` * — Width point `{action?: add|set|remove, index?, t? , width? | scale? , side?}`

## Images

- `image.place` * — Place image `{data | path, x?, y?, width?, height?, parent?, name? , target? , mode?}`
- `image.adjust` * — Adjust image `{ids?, target? , index? , preset? , filters?}`
- `image.replace` * — Replace image `{ids?, target? , index? , data | path}`
- `image.savePreset` * — Save image preset `{name, filters? , ids?, target?, index?}`
- `image.deletePreset` * — Delete image preset `{name}`
- `image.crop` * — Crop image `{ids? , index?}`
- `image.presets` — Image presets

## Auto layout

- `layout.add` * — Add auto layout `{ids?, direction?}`
- `layout.remove` * — Remove auto layout `{ids?}`
- `layout.removeAll` * — Remove all auto layout `{ids?}`
- `layout.suggest` * — Suggest auto layout `{ids?, direction?}`
- `layout.setTrack` * — Set grid track size `{ids?, axis: columns|rows, index , sizing: fixed|hug|fill, value?}`

## Components

- `component.create` * — Create component `{ids?}`
- `component.createMultiple` * — Create multiple components `{ids?}`
- `component.combineVariants` * — Combine as variants `{ids?}`
- `component.addVariant` * — Add variant `{id? , property?, value?}`
- `component.exposeInstance` * — Expose nested instance `{id? , exposed?}`
- `component.makeSlot` * — Make slot `{id? , name? , preferred? [component or set ids]}`
- `component.removeSlot` * — Remove slot `{id?}`
- `component.hideWhenPublishing` * — Hide when publishing `{ids? , on?}`
- `component.detach` * — Detach instance `{ids?}`
- `component.resetInstance` * — Reset all changes `{ids?}`
- `component.resetOverride` * — Reset override `{id?, group?}`
- `component.goToMain` — Go to main component `{id?}`
- `component.pushChanges` * — Push changes to main component `{id?}`
- `component.restoreMain` * — Restore main component `{id?}`
- `component.addProperty` * — Add component property `{id? , name, type: boolean|text|instanceSwap|variant|slot, default? , layer? , preferred?}`
- `component.editProperty` * — Edit component property `{id? , name, newName?, default? , value? + newValue? , index? , preferred?}`
- `component.deleteProperty` * — Delete component property `{id? , name}`
- `component.bindProperty` * — Bind layer to property `{layer?, property , field?: visible|characters|mainComponent|slot}`
- `component.properties` — Component properties `{id?}`
- `component.list` — List components
- `component.playground` — Component playground `{id? , properties? {name: value} , language? css|html|react|leptos|vue|swiftui|compose|arkui|flutter , path? , scale?}`

## Instances

- `instance.create` * — Create instance `{component , x?, y?, parent?}`
- `instance.place` * — Place instance `{component, x, y}`
- `instance.exposed` — Exposed nested instances `{id?}`
- `instance.slotInsert` * — Insert into slot `{id? , slot? , component, index? , replace?}`
- `instance.resetSlot` * — Reset slot `{id? , slot?}`
- `instance.swap` * — Swap instance `{ids?, component}`
- `instance.swapAt` * — Swap instance at point `{component , x, y}`
- `instance.setProperties` * — Set instance properties `{ids?, properties {name: value}}`

## Variables

- `variable.createCollection` * — Create variable collection `{name, modes? [names]}`
- `variable.addMode` * — Add mode `{collection, name, from?}`
- `variable.create` * — Create variable `{collection, name, type: color|number|string|boolean, value | values {modeName: value}, description?}`
- `variable.set` * — Set variable value `{variable, mode? , value | {alias: variable} | {alpha} | {mix}}`
- `variable.delete` * — Delete variable `{variable}`
- `variable.bind` * — Bind variable `{ids?, field , variable}`
- `variable.setMode` * — Set variable mode `{ids? , collection, mode}`
- `variable.list` — List variables
- `variable.update` * — Edit variable `{variable, name?, description?, scopes? , hiddenFromPublishing? , codeSyntax? {WEB?, iOS?, ANDROID?: name code uses }}`
- `variable.duplicate` * — Duplicate variable `{variable}`
- `variable.renameMode` * — Rename mode `{collection, mode, name}`
- `variable.removeMode` * — Delete mode `{collection, mode}`
- `variable.moveMode` * — Move mode `{collection, mode, to}`
- `variable.renameCollection` * — Rename collection `{collection, name}`
- `variable.deleteCollection` * — Delete collection `{collection}`
- `variable.resetOverride` * — Reset variable override `{variable , mode?}`
- `variable.extendCollection` * — Extend collection `{collection , name?}`
- `variable.export` — Export variables `{collections? [ids or names; default every collection of this file, not library copies], format? | dart: a Dart file f…}`
- `variable.import` * — Import variables `{variables}`

## Styles

- `style.create` * — Create style `{type: paint|text|effect|grid, name, from? , description?, value?}`
- `style.apply` * — Apply style `{ids?, style , target? , start?, end?}`
- `style.detach` * — Detach style `{ids?, which: fill|stroke|effect|grid|text, start?, end?}`
- `style.update` * — Edit style `{style, name?, description?, value?, from?}`
- `style.bind` * — Bind variable in style `{style, field, variable?}`
- `style.duplicate` * — Duplicate style `{style}`
- `style.move` * — Move styles `{styles [ids], before? , folder?}`
- `style.renameFolder` * — Rename style folder `{folder , name}`
- `style.delete` * — Delete style `{style}`
- `style.list` — List styles `{type?}`

## Libraries

- `libraries.open` — Libraries
- `libraries.publish` — Publish library…
- `library.publish` * — Publish library `{description?, include? [component/set ids, style ids, variable collection ids or names: exactly these], exclude? [same]}`
- `library.list` — List libraries `{assets?}`
- `library.publishToServer` — Publish library to server `{server? , key?, description?, include?, exclude?}`
- `library.add` * — Add library `{path}`
- `library.usage` — Library usage `{library? , days?}`
- `library.swap` * — Swap library `{from , to}`
- `library.remove` * — Remove library `{id}`
- `library.updates` — Library updates
- `library.check` — Check team libraries for updates `{library?}`
- `library.acceptUpdates` * — Accept library updates `{ids? [library ids; all when omitted]}`
- `library.place` * — Place library component `{library , component , x?, y?}`
- `library.swapAt` * — Swap instance to library component `{library, component , x, y}`
- `library.import` * — Import library component `{library, component}`
- `library.applyStyle` * — Apply library style `{library, style , ids?, target?}`
- `library.importVariable` * — Import library variable `{library, variable}`
- `library.bindVariable` * — Bind library variable `{library, variable , field , ids?}`
- `library.aliasVariable` * — Alias library variable `{library, alias , variable , mode?}`
- `library.setVariableMode` * — Set library variable mode `{library, collection , mode , ids?}`
- `library.extendCollection` * — Extend library collection `{library, collection , name?}`

## Fills

- `fill.add` * — Add fill `{ids?, paint? | color? , regions?}`
- `fill.remove` * — Remove fill `{ids?, index, regions?}`
- `fill.set` * — Set fill `{ids?, index?, paint | color, opacity?, visible?, blend?, regions?}`
- `fill.copy` — Copy fill `{id?, index?}`
- `fill.paste` * — Paste fill `{ids?, index? , regions?}`
- `fill.pattern` * — Pattern fill `{source , ids?, index? , tile? , scale? , spacing? [x, y], align? , opacity?, visible?, blend?}`
- `fill.move` * — Move fill `{ids?, from, to, regions?}`

## Strokes

- `stroke.add` * — Add stroke `{ids?, paint? | color?}`
- `stroke.remove` * — Remove stroke `{ids?, index}`
- `stroke.set` * — Set stroke `{ids?, index?, paint | color, opacity?, visible?, blend?}`
- `stroke.copy` — Copy stroke `{id?, index?}`
- `stroke.paste` * — Paste stroke `{ids?, index?}`
- `stroke.widthProfile` * — Width profile `{ids?, preset? | points? [[t , scale ], ...]}`
- `stroke.brush` * — Brush `{ids?, preset , spacing? , sizeJitter? , rotationJitter? , scatter? , seed?}`
- `stroke.move` * — Move stroke `{ids?, from, to}`

## Effects

- `effect.add` * — Add effect `{ids?, type? , effect? {..}}`
- `effect.remove` * — Remove effect `{ids?, index}`
- `effect.set` * — Set effect `{ids?, index, effect {..}}`
- `effect.copy` — Copy effect `{id?, index?}`
- `effect.paste` * — Paste effect `{ids?, index?}`
- `effect.move` * — Move effect `{ids?, from, to}`

## Paint

- `paint.documentColors` — Document colours `{page?, limit?}`

## Edit (undo, duplicate, copy, paste)

- `edit.undo` — Undo
- `edit.redo` — Redo
- `edit.delete` * — Delete `{ids?}`
- `edit.duplicate` * — Duplicate `{ids?, dx?, dy? , map?}`
- `edit.copy` — Copy `{ids?}`
- `edit.cut` * — Cut `{ids?}`
- `edit.paste` * — Paste `{parent?, x?, y?}`
- `edit.pasteDesignLayers` * — Paste design layers `{html | data , parent?, x?, y?}`
- `edit.pasteOver` * — Paste over selection
- `edit.pasteReplace` * — Paste to replace `{ids?}`
- `edit.copyProperties` — Copy properties `{id?}`
- `edit.pasteProperties` * — Paste properties `{ids?}`
- `edit.findReplace` * — Find and replace `{find, replace? , layerNames? , select?}`
- `edit.setDefaultProperties` — Set default properties `{id?}`
- `edit.repeat` * — Repeat last command
- `edit.pickColor` — Pick color `{apply?}`

## Selection

- `select.set` — Select `{ids: [..]}`
- `select.add` — Add to selection `{ids}`
- `select.remove` — Remove from selection `{ids}`
- `select.layersAt` — Layers at a point `{x, y}`
- `select.all` — Select all
- `select.none` — Select none
- `select.inverse` — Select inverse
- `select.area` — Select area `{x, y, width, height , add? , deep?}`
- `select.children` — Select children
- `select.parent` — Select parent
- `select.next` — Select next sibling
- `select.previous` — Select previous sibling
- `select.matching` — Select matching layers
- `select.sameFill` — Select same fill
- `select.sameStroke` — Select same stroke
- `select.sameEffect` — Select same effect
- `select.sameText` — Select same text properties
- `select.sameFont` — Select same font
- `select.sameInstance` — Select same instance
- `select.sameProperties` — Select same properties
- `select.byName` — Select layers by name `{query, page?}`

## Selection (mixed values)

- `selection.colors` — Selection colors `{ids?}`
- `selection.setPaint` * — Change selection color `{targets: [{id, fills, index, range: [start,end] | null}], paint}`
- `selection.applyColorStyle` * — Apply selection color style `{targets, style , library?}`
- `selection.createColorStyle` * — Create selection color style `{targets, name, description?}`
- `selection.bindColorVariable` * — Apply selection color variable `{targets, variable}`
- `selection.detachColor` * — Detach selection color `{targets}`
- `selection.selectColor` — Select layers with color `{targets}`

## Object (rename, hide, lock)

- `object.rename` * — Rename `{ids?, name?}`
- `object.batchRename` * — Batch rename `{ids?, find? , regex? , replace? , name? , start?}`
- `object.toggleVisible` * — Show/Hide selection `{ids?, visible?}`
- `object.toggleLock` * — Lock/Unlock selection `{ids?, locked?}`
- `object.hideOthers` * — Hide other layers
- `object.opacityKeys` * — Opacity from number keys `{digits , ids?}`
- `object.removeFill` * — Remove fill `{ids?}`
- `object.removeStroke` * — Remove stroke `{ids?}`
- `object.swapFillStroke` * — Swap fill and stroke `{ids?}`
- `object.flipH` * — Flip horizontal `{ids?}`
- `object.flipV` * — Flip vertical `{ids?}`
- `object.rotate180` * — Rotate 180° `{ids?}`
- `object.rotateLeft` * — Rotate 90° left `{ids?}`
- `object.rotateRight` * — Rotate 90° right `{ids?}`
- `object.group` * — Group selection `{ids?, name?}`
- `object.ungroup` * — Ungroup selection `{ids?}`
- `object.frameSelection` * — Frame selection `{ids?, name?}`
- `object.removeFrame` * — Remove frame `{ids?}`
- `object.convertToGroup` * — Convert to group `{ids?}`
- `object.convertToFrame` * — Convert to frame `{ids?}`
- `object.convertToSection` * — Convert to section `{ids?}`
- `object.wrapInSection` * — Wrap in new section `{ids?, name?}`
- `object.resizeToFit` * — Resize to fit `{ids?}`
- `object.mask` * — Use as mask `{ids?}`
- `object.releaseMask` * — Release mask `{ids?}`
- `object.moveToPage` * — Move to page `{ids?, page}`
- `object.setThumbnail` * — Set as thumbnail `{id?}`
- `object.rasterize` * — Rasterize selection `{ids?, scale?}`

## Align

- `align.left` * — Align left `{ids?}`
- `align.hcenter` * — Align horizontal centers `{ids?}`
- `align.right` * — Align right `{ids?}`
- `align.top` * — Align top `{ids?}`
- `align.vcenter` * — Align vertical centers `{ids?}`
- `align.bottom` * — Align bottom `{ids?}`

## Distribute

- `distribute.horizontal` * — Distribute horizontal spacing `{ids?, spacing?}`
- `distribute.vertical` * — Distribute vertical spacing `{ids?, spacing?}`

## Arrange

- `arrange.spacing` * — Spacing `{ids?, horizontal?, vertical?, fromGesture?}`
- `arrange.tidy` * — Tidy up `{ids?, spacing?}`
- `arrange.reorder` * — Reorder selection `{ids?, source, target, swap?, fromGesture?}`
- `arrange.packH` * — Pack horizontal `{ids?}`
- `arrange.packV` * — Pack vertical `{ids?}`
- `arrange.roundToPixels` * — Round to pixels `{ids?}`
- `arrange.front` * — Bring to front `{ids?}`
- `arrange.forward` * — Bring forward `{ids?}`
- `arrange.backward` * — Send backward `{ids?}`
- `arrange.back` * — Send to back `{ids?}`

## Transform

- `transform.nudge` * — Nudge `{dx, dy, big?}`
- `transform.nudgeSize` * — Resize by nudge `{dw, dh, big?}`
- `transform.move` * — Move `{ids?, dx, dy}`
- `transform.moveTo` * — Move to `{ids?, x, y}`
- `transform.rotate` * — Rotate `{ids?, degrees, cx?, cy?}`
- `transform.rotationOrigin` — Move rotation origin `{on?}`
- `transform.setRotationOrigin` — Set rotation origin `{x, y | reset: true}`
- `transform.scale` * — Scale `{ids?, factor, cx?, cy?}`
- `transform.resize` * — Resize `{ids?, width?, height?, anchor?}`

## Boolean groups

- `bool.union` * — Union selection `{ids?}`
- `bool.subtract` * — Subtract selection `{ids?}`
- `bool.intersect` * — Intersect selection `{ids?}`
- `bool.exclude` * — Exclude selection `{ids?}`
- `bool.flatten` * — Flatten boolean `{ids?}`

## Layout grids

- `grid.add` * — Add layout grid `{ids?, grid? {kind: grid|columns|rows, ..}}`
- `grid.remove` * — Remove layout grid `{ids?, index}`
- `grid.move` * — Move layout grid `{ids?, from, to}`

## Guides

- `guide.add` * — Add guide `{vertical , offset, frame? | page?}`
- `guide.move` * — Move guide `{index, offset, frame? | page?}`
- `guide.remove` * — Remove guide `{index?, frame? | page?}`
- `guide.select` — Select guide `{index?, frame? | page?}`
- `guide.clear` * — Remove all guides `{frame? | page?}`

## Sections

- `section.toggleContents` * — Hide/Show section contents `{ids?, hidden?}`

## Files

- `file.new` — New design file `{name?}`
- `file.newBoard` — New board `{name?}`
- `file.open` — Open `{path | data + name , variables? , reload?}`
- `file.openRecent` — Open recent `{path? | index? , clear? , remove?}`
- `file.fontReport` — Inspect document fonts
- `file.save` — Save `{path?, overwrite?}`
- `file.saveAs` — Save as `{path | data: true}`
- `file.markSaved` — Mark saved
- `file.export` — Export `{ids? , format? , scale? | size? , path? , bleed? , cropMarks?, bleedMarks?, cmyk? , contentsOnly? , includeBoundingBo…}`
- `file.exportLayers` — Export layers `{ids? , assets? , dir? , zip? , bleed? , cropMarks?, bleedMarks?, cmyk? : for every PDF instead of each setting's own,…}`
- `file.exportSvg` — Export selection as SVG `{ids?, path?, scale? | size?, contentsOnly?, includeBoundingBox?, svgOutlineText?, svgIdAttribute?, svgSimplifyStroke?}`
- `file.exportFramesPdf` — Export frames to PDF `{path?, page? , bleed? , cropMarks?, bleedMarks?, cmyk?}`
- `file.import` * — Import `{path | data + name, x?, y?, center? , variables?}`
- `file.placeImage` * — Place image `{path | data, x?, y?, width?, height?, parent?, name?, target?, mode?}`
- `file.close` — Close tab `{index?, force?}`
- `file.moveTab` — Move tab `{from, to}`
- `file.recover` — Recover file `{path | data}`
- `file.rename` * — Rename file `{name}`
- `file.colorProfile` * — Color profile `{profile?: srgb|displayP3, convert?}`
- `file.duplicate` — Duplicate file
- `file.revert` — Revert to saved
- `file.saveVersion` — **[BLOCKED user-wide; git tracks history]** Save to version history `{name?, description?}`
- `file.versionHistory` — Show version history
- `file.newFromTemplate` — New from template `{template , name?}`

## Documents and tabs

- `doc.switch` — Switch document `{index}`
- `doc.nextTab` — Next tab
- `doc.previousTab` — Previous tab
- `doc.list` — List documents
- `doc.home` — Home

## Pages

- `page.add` * — Add page `{name?}`
- `page.select` — Go to page `{id | index}`
- `page.rename` * — Rename page `{id?, name}`
- `page.delete` * — Delete page `{id?}`
- `page.duplicate` * — Duplicate page `{id?}`
- `page.move` * — Move page `{id?, index}`
- `page.setBackground` * — Page background `{id?, color}`
- `page.list` — List pages

## Templates

- `template.list` — List templates

## Data fill

- `data.fill` — Fill copies with data `{id , rows: [{<layer name>: text | {text?, fill? , visible?, fit? }, name? }] , gap? , formats? , dir? , format? , scale?}`

## Batch

- `command.batch` — Run several commands `{label?, onError?, commands: [{command, params, as?}]}`

## Export settings

- `export.add` * — Add export setting `{ids?, setting? {size: 2x|512w|512h|{by: scale|width|height, value}, suffix?, format?: png|jpg|svg|pdf|webp|xml , blee…}`
- `export.update` * — Edit export setting `{ids?, index, size? , suffix?, format? , bleed? , cropMarks?, bleedMarks?, cmyk? , vdCompat? , colorProfile? , quality…}`
- `export.remove` * — Remove export setting `{ids?, index}`

## Fonts

- `font.download` * — Download font `{family}`
- `font.downloads` — Font downloads

## Versions

- `version.list` — List versions
- `version.restore` * — Restore version `{id | index}`
- `version.rename` — Rename version `{id | index, name, description?}`
- `version.delete` — Delete version `{id | index}`
- `version.preview` — View version `{id | index}`
- `version.autosave` — **[BLOCKED user-wide; git tracks history]** Autosave version
- `version.exitPreview` — Back to current version
- `version.duplicate` — Duplicate version `{id | index}`

## Branches

- `branch.create` — Create branch `{name?}`
- `branch.list` — List branches
- `branch.open` — Open branch `{id}`
- `branch.review` — Review branch `{id?}`
- `branch.updateFromMain` — Update from main `{id?, resolutions?}`
- `branch.merge` — Merge branch `{id?, resolutions?}`
- `branch.archive` — Archive branch `{id?}`

## Comments

- `comment.add` * — Add comment `{x, y, text, page?, author?, anchor?}`
- `comment.reply` * — Reply to comment `{id | link, text, author?}`
- `comment.edit` * — Edit comment `{id | link, text, reply? , author?}`
- `comment.react` * — React to comment `{id | link, emoji, reply? , on? , author?}`
- `comment.resolve` * — Resolve comment `{id | link, resolved?}`
- `comment.move` * — Move comment `{id | link, x, y, anchor?}`
- `comment.delete` * — Delete comment `{id | link, reply? , author?}`
- `comment.markRead` — Mark comment as read `{id? | link? , read? , author?}`
- `comment.open` — Open comment `{id | link, view? , author?}`
- `comment.next` — Next comment `{id? , dir? , page?, filter?, sort?, query?, frame?, resolved?, mentions? , author?}`
- `comment.zoom` — Zoom to comments `{ids}`
- `comment.link` — Copy link to comment `{id | link}`
- `comment.people` — People in comments
- `comment.list` — List comments `{page? , filter? , sort? , query? , frame? , resolved? , author? , mentions?}`
- `comment.prompt` — Copy comments for AI `{ids? , page? , filter? , sort? , query?, includeResolved?}`

## Inspect and code

- `inspect.code` — Code for layer `{id?, language?: css|html|react|leptos|vue|tailwind|swiftui|compose|arkui|flutter , mobile? , unit?: px|rem , rootFont…}`
- `inspect.readyForDev` — Ready for dev `{status?: readyForDev|changed|completed|any , page?}`
- `inspect.assets` — Inspect assets `{ids?}`
- `inspect.properties` — Inspect properties `{id?, colorFormat?: hex|rgb|css|hsl|hsb}`
- `inspect.componentCode` — Component code `{id? , language?: react|leptos|vue|swiftui|compose|arkui|flutter}`

## Dev mode

- `dev.resolveChange` * — Resolve change `{ids?, reason?}`
- `dev.compare` — Compare changes `{id? , version? , show?}`
- `dev.focus` — Focus view `{id? | direction?: next|previous}`
- `dev.unfocus` — Exit focus view
- `devResource.add` * — Add dev resource `{id? , url , name?}`
- `devResource.edit` * — Edit dev resource `{id?, index , url?, name?}`
- `devResource.remove` * — Remove dev resource `{id?, index?}`
- `devResource.list` — List dev resources `{id?}`
- `devMode.addMeasurement` * — Add measurement `{from? , to? , side?}`
- `devMode.removeMeasurement` * — Remove measurement `{from? , index?}`
- `devMode.measurements` — List measurements `{page? , id?}`

## Code Connect

- `codeConnect.set` * — Connect to code `{id? , language?: react|leptos|vue|swiftui|compose|arkui|flutter , importPath?, name? , template?}`
- `codeConnect.remove` * — Disconnect from code `{id? , language?}`
- `codeConnect.export` — Export code connections `{path?}`
- `codeConnect.import` * — Import code connections `{json | path}`

## Annotations

- `annotation.add` * — Add annotation `{id? , label? | text? , properties?: [width|height|top|left|rotation|opacity|cornerRadius|direction|gap|padding|alignm…}`
- `annotation.edit` * — Edit annotation `{id?, index, label? | text?, properties?: [..] , category?}`
- `annotation.remove` * — Remove annotation `{id?, index?}`
- `annotation.list` — List annotations `{ids? | id? , page? , category?}`
- `annotation.categories` — Annotation categories
- `annotation.addCategory` * — Add annotation category `{name, color?}`
- `annotation.editCategory` * — Edit annotation category `{id , name?, color?}`
- `annotation.removeCategory` * — Delete annotation category `{id}`

## Measure

- `measure.distances` — Measure distances `{ids? , to?}`
- `measure.padding` — Measure auto layout padding `{id?}`

## Prototype

- `proto.interaction.add` * — Add interaction `{id?, trigger? {type: onClick|onHover|onPress|onDrag|mouseEnter|mouseLeave|mouseDown|mouseUp|afterDelay {ms}|keyPress …}`
- `proto.interaction.clear` * — Remove all interactions `{ids?}`
- `proto.interaction.remove` * — Remove interaction `{id?, index}`
- `proto.interaction.set` * — Edit interaction `{id?, index, interaction? {..} , trigger?, action? , actions?, transition?, durationMs? | duration_ms?, easing?, delay…}`
- `proto.flow.add` * — Add flow starting point `{start? , name?}`
- `proto.flow.rename` * — Rename flow `{start, name?, description?}`
- `proto.flow.remove` * — Remove flow `{start}`
- `proto.settings` * — Prototype settings `{device? , background?, rotation? portrait|landscape , color? , width?, height? , responsive? bool}`
- `proto.present` — Present `{start?}`
- `proto.preview` — Open prototype preview `{start?}`
- `proto.closePreview` — Close prototype preview
- `proto.presentOptions` — Presentation options `{scale? fit|fitWidth|fill|actual, deviceFrame? bool, hotspotHints? bool, inspect? bool, hideUi? bool}`
- `proto.linkNotice` — Notice before leaving for a link `{show?}`
- `proto.action.add` * — Add prototype action `{id?, index , path? , action {type: …, as proto.interaction.add; setVariable takes `expression` text, conditional bloc…}`
- `proto.action.set` * — Edit prototype action `{id?, index, path [action, block, action, …], action {…}}`
- `proto.action.remove` * — Remove prototype action `{id?, index, path}`
- `proto.action.move` * — Reorder prototype action `{id?, index, path, to}`
- `proto.conditional.addBlock` * — Add else if / else `{id?, index, path , else? bool , expression? | condition? ; default condition: the first variable equal to its value}`
- `proto.conditional.setCondition` * — Edit condition `{id?, index, path , block, expression | condition}`
- `proto.conditional.removeBlock` * — Remove if / else if / else `{id?, index, path , block}`
- `proto.evaluate` — Evaluate prototype expression `{expression | expr , id?}`

## Boards (whiteboard)

- `board.sticky` * — Sticky note `{x, y , text?, color? , author? , parent?}`
- `board.nextSticky` * — Next sticky note `{id? , side?: right|below|left|above , edit?}`
- `board.addConnected` * — Add connected shape `{id? , side?: right|below|left|above , at? , edit?}`
- `board.shape` * — Shape with text `{shape: rectangle|roundedRectangle|ellipse|diamond|triangle|triangleDown|parallelogramRight|parallelogramLeft|trapezoi…}`
- `board.connector` * — Connector `{from, to , fromSide?, toSide? , fromAt?, toAt? , style?: straight|elbow|curved, startCap?, endCap? , label?}`
- `board.reattach` * — Reattach connector `{id? , end: from|to, target , side? , at?}`
- `board.reshape` * — Reshape connector `{id? , portion , x, y}`
- `board.mindMap` * — Mind map `{x?, y? , text? , children? , parent?, edit?}`
- `board.mindMapAdd` * — Add mind map node `{id? , relation?: child|sibling , text?, edit?}`
- `board.label` * — Connector label `{id , text}`
- `board.stamp` * — Stamp `{x, y , stamp: thumbsUp|heart|plusOne|star|question|check}`
- `board.ink` * — Marker stroke `{path | points [[x,y],..], highlighter? , color?, select?}`
- `board.setColor` * — Board color `{ids?, color}`
- `board.setStyle` * — Board style `{ids?, shape? , fontSize? , style?: straight|elbow|curved, startCap?, endCap?}`
- `board.timer` — Timer `{action: start|pause|resume|add|stop, minutes?}`
- `board.timerState` — Timer state
- `board.vote` — Voting session `{action: start|cast|retract|end|clear|delete, votes? , on? , ids? , id , index , voter?}`
- `board.voteResults` — Voting results `{voter?}`
- `board.grid` — Board grid `{style?: dots|lines|graph|none , spacing? , major? , size? , contrast? , reset? ; omit all: just read it}`
- `board.table` * — Table `{rows?, columns? , cells? , x?, y?}`
- `board.tableEdit` * — Edit table `{id? , action: addRow|addColumn|removeRow|removeColumn, index?}`
- `board.template` * — Board template `{name , x?, y?}`
- `board.templates` — List board templates

## Widgets

- `widget.insert` — Insert widget `{plugin , x?, y? , fuel?}`
- `widget.click` — Click widget `{id , target , fuel?}`
- `widget.setText` — Edit widget field `{id , field , value , fuel?}`
- `widget.menu` — Widget menu `{id , item , value? , fuel?}`
- `widget.hover` — Hover widget `{ids? [layers of widgets]}`
- `widget.list` — List widgets

## Plugins

- `plugin.list` — List plugins
- `plugin.import` — Import plugin from manifest… `{path | manifest , wasm}`
- `plugin.remove` — Remove plugin `{id}`
- `plugin.run` — Run plugin `{id, command? , params? , fuel?}`
- `plugin.ui` — Plugin panel `{id?}`
- `plugin.event` — Use plugin panel control `{id, control, value?}`
- `plugin.close` — Close plugin panel `{id}`
- `plugins.runLast` — Run last plugin
- `plugins.manage` — Manage plugins…
- `plugin.directory.list` — Browse plugin directory `{server? , query?}`
- `plugin.directory.install` — Install plugin from directory `{id, version? , confirm: true , server?, sha256?}`
- `plugin.directory.publish` — Publish plugin to directory `{path | plugin , server}`
- `plugin.directory.unpublish` — Unpublish plugin from directory `{id, version? , server}`

## Live sessions

- `collab.diff` — Show sync changes `{against?}`
- `collab.host` — Start live session `{port? , bind?: "local" | "lan" | an IP address}`
- `collab.share` — Share with a join code `{via?: "online" | "local" , access?: "edit" | "comment" | "view" : which code `code` is, server? , key? , name? , port…}`
- `collab.stop` — Stop live session
- `collab.join` — Join live session `{code | link}`
- `collab.reconnect` — Reconnect live session
- `collab.leave` — Leave live session `{session?}`
- `collab.publish` — Publish to server `{server: ws://host:port/?key=… or wss://host/path/?key=… , key? , name?}`
- `collab.serverInfo` — Server info `{server: ws://host:port/ or wss://host/path/}`
- `collab.manageFile` — Manage published file `{file , server?, owner? , action: links | createLink | revoke | share | unshare | rename | remove , access? , label? ,…}`
- `collab.report` — Report file to server operator `{reason}`
- `collab.peers` — People in this file
- `collab.follow` — Follow `{client?}`
- `collab.removePerson` — Remove from session `{client}`
- `collab.cursor` — Show cursor at `{x?, y?}`
- `collab.cursorChat` — Cursor chat `{text?}`
- `collab.spotlight` — Spotlight me `{on?}`
- `collab.files` — Your online files `{refresh?}`
- `collab.openFile` — Open online file `{file , server?}`
- `collab.forgetFile` — Forget online file `{file, server?}`
- `collab.recoverFile` — Recover online file `{path , file, server?, session, client, seq, secret?}`
- `collab.registerLinks` — Open invite links in FigCraft `{on?}`

## Layers panel

- `layers.collapseAll` — Collapse layers

## Shape builder

- `shapeBuilder.regions` — Shape builder regions `{ids?}`
- `shapeBuilder.merge` * — Merge regions `{ids?, regions?: [i, ...], points?: [[x, y], ...]}`
- `shapeBuilder.remove` * — Remove regions `{ids?, regions?: [i, ...], points?: [[x, y], ...]}`
- `shapeBuilder.mode` — Shape builder mode `{mode: merge|remove}`

## View

- `view.zoomIn` — Zoom in
- `view.zoomOut` — Zoom out
- `view.zoom100` — Zoom to 100%
- `view.zoom50` — Zoom to 50%
- `view.zoom200` — Zoom to 200%
- `view.zoomFit` — Zoom to fit
- `view.zoomSelection` — Zoom to selection
- `view.set` — Set view `{zoom?, cx?, cy? , vw?, vh?}`
- `view.zoomAt` — Zoom tool `{x, y , out? , width?, height?}`
- `view.get` — Get view
- `view.prevFrame` — Zoom to previous frame
- `view.nextFrame` — Zoom to next frame
- `view.prevPage` — Previous page
- `view.nextPage` — Next page
- `view.pixelGrid` — Pixel grid `{on?}`
- `view.layoutGrids` — Layout grids `{on?}`
- `view.rulers` — Rulers `{on?}`
- `view.slices` — Slices `{on?}`
- `view.comments` — Comments `{on?}`
- `view.multiplayerCursors` — Multiplayer cursors `{on?}`
- `view.pan` — Pan the view `{dx, dy , big?}`
- `view.outlines` — Outlines `{on?}`
- `view.outlinesSelection` — Outlines for selection `{on?}`
- `view.outlinesHiddenLayers` — Include hidden layers in outlines `{on?}`
- `view.outlinesObjectBounds` — Include object bounds in outlines `{on?}`
- `view.maskOutlines` — Mask outlines `{on?}`
- `view.pixelPreview` — Pixel preview `{on?, scale?}`
- `view.frameOutlines` — Frame outlines `{on?}`
- `view.proofSrgb` — Soft-proof sRGB `{on?}`
- `view.snapGeometry` — Snap to geometry `{on?}`
- `view.snapObjects` — Snap to objects `{on?}`
- `view.snapPixel` — Snap to pixel grid `{on?}`
- `view.toggleUi` — Show/Hide UI `{on?}`
- `view.minimize` — Minimize the interface `{on?}`
- `view.fullscreen` — Full screen `{on?}`
- `view.layers` — Layers panel
- `view.assets` — Assets panel
- `view.design` — Design panel
- `view.prototype` — Prototype panel
- `view.designPrototype` — Switch between Design and Prototype
- `view.devMode` — Developer Mode
- `view.leftSidebar` — Show/Hide left sidebar
- `view.panelWidths` — Reset panel widths `{left?, right?}`
- `view.nextRegion` — Focus next region
- `view.previousRegion` — Focus previous region
- `view.contextMenu` — Show context menu
- `view.themeLight` — Light theme
- `view.themeDark` — Dark theme
- `view.themeSystem` — Follow system theme

## Tools

- `tool.set` — Choose tool `{tool: move|scale|hand|frame|section|slice|rectangle|line|arrow|ellipse|polygon|star|pen|pencil|text|comment|shapeBuil…}`
- `tool.crosshair` — Move the placement crosshair `{dx?, dy? , big?}`
- `tool.place` — Place with the tool `{tool? , x?, y?}`
- `tool.pencilBrush` — Pencil brush `{preset? , spacing?, sizeJitter?, rotationJitter?, scatter?, seed?}`
- `tool.scaleAnchor` — Scale anchor `{anchor?: tl|t|tr|l|c|r|bl|b|br}`
- `tool.move` — Move
- `tool.scale` — Scale
- `tool.hand` — Hand
- `tool.frame` — Frame
- `tool.section` — Section
- `tool.slice` — Slice
- `tool.rectangle` — Rectangle
- `tool.line` — Line
- `tool.arrow` — Arrow
- `tool.ellipse` — Ellipse
- `tool.polygon` — Polygon
- `tool.star` — Star
- `tool.pen` — Pen
- `tool.pencil` — Pencil
- `tool.text` — Text
- `tool.textOnPath` — Text on a path
- `tool.comment` — Comment
- `tool.shapeBuilder` — Shape builder
- `tool.sticky` — Sticky note `{color?}`
- `tool.shape` — Shapes `{shape?}`
- `tool.connector` — Connector `{style?: straight|elbow|curved}`
- `tool.marker` — Marker `{color?}`
- `tool.highlighter` — Highlighter `{color?}`
- `tool.eraser` — Eraser
- `tool.stamp` — Stamp `{stamp?}`

## Preferences

- `pref.keepTool` — Keep tool selected after use `{on?}`
- `pref.highlightHover` — Highlight layers on hover `{on?}`
- `pref.renameDuplicates` — Rename duplicated layers `{on?}`
- `pref.showDimensions` — Show dimensions on objects `{on?}`
- `pref.numberKeysOpacity` — Use number keys for opacity `{on?}`
- `pref.scrollWheelZoom` — Scroll wheel zoom `{on?}`
- `pref.reduceMotion` — Reduce motion `{on?}`
- `pref.uiScale` — Interface size `{scale?}`
- `pref.uiScaleUp` — Larger interface
- `pref.uiScaleDown` — Smaller interface
- `pref.uiScaleReset` — Default interface size
- `pref.autoSave` — Save files automatically `{on?}`
- `pref.startOnHome` — Start on the Home screen `{on?}`
- `pref.nudge` — Nudge amount `{small?, big?}`
- `pref.userName` — Your name `{name}`
- `pref.publishServer` — Server for online sharing `{url?: ws://host:port/ or wss://host/path/}`
- `pref.language` — Interface language `{language: system|en|bs|cs|ru|es|es-419|fr|de|pt-BR|ja|ka|ko|vi|zh-Hans|zh-Hant|…; else English}`

## Window

- `window.new` — New window `{path?, index?}`
- `window.focus` — Bring window to front `{id}`

## App

- `app.preferences` — Preferences
- `app.actions` — Actions

## Help

- `help.shortcuts` — Keyboard shortcuts
- `help.about` — About FigCraft
- `help.page` — Help page
- `help.gettingStarted` — Getting started `{show?}`
