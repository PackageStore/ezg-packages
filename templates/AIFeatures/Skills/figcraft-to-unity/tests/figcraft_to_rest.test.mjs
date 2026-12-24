import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, mkdirSync, readFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { tmpdir, homedir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { convertDocument, needsRender, color, folderName, screenFrames } from '../scripts/figcraft_to_rest.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const CLI = join(homedir(), '.local', 'bin', 'figcraft-cli')

const doc = {
  name: 'Game UI',
  pages: [
    { id: 1, name: 'Screens', background: '#F5F5F5', type: 'PAGE', children: [
      { id: 2, name: 'Screen-Shop', type: 'FRAME', x: 0, y: 0, width: 1080, height: 2400, clip: true,
        absoluteBounds: { x: 0, y: 0, width: 1080, height: 2400 }, fills: [{ type: 'solid', color: '#202040' }],
        children: [
          { id: 6, name: 'Btn-Buy', type: 'INSTANCE', mainComponent: 4, x: 390, y: 1800, width: 300, height: 120,
            absoluteBounds: { x: 390, y: 1800, width: 300, height: 120 }, constraints: { horizontal: 'center', vertical: 'bottom' },
            children: [{ id: 7, name: 'Label', type: 'TEXT', x: 100, y: 40, width: 30, height: 15, characters: 'Buy',
              fontFamily: 'Inter', fontStyle: 'Bold Italic', fontSize: 40, letterSpacing: '10%', lineHeight: 'Auto', textAlign: 'center',
              absoluteBounds: { x: 490, y: 1840, width: 30, height: 15 } }] },
          { id: 8, name: 'Art-Hero', type: 'RECTANGLE', x: 100, y: 100, width: 200, height: 150,
            absoluteBounds: { x: 100, y: 100, width: 200, height: 150 }, fills: [{ type: 'image', image: 'abc123', scale_mode: 'crop' }] },
          { id: 9, name: 'Dot', type: 'ELLIPSE', x: 500, y: 500, width: 60, height: 60, absoluteBounds: { x: 500, y: 500, width: 60, height: 60 } },
          { id: 10, name: 'Card', type: 'RECTANGLE', x: 0, y: 0, width: 10, height: 10, cornerRadius: [4, 4, 0, 0], absoluteBounds: { x: 0, y: 0, width: 10, height: 10 } },
        ] },
    ] },
    { id: 3, name: 'Components', type: 'PAGE', children: [
      { id: 11, name: 'Btn', type: 'COMPONENT_SET', children: [
        { id: 4, name: 'State=Default', type: 'COMPONENT', width: 300, height: 120, description: 'UNITY: runtime-axis=State',
          children: [{ id: 5, name: 'Label', type: 'TEXT', characters: 'Buy' }] },
      ] },
    ] },
  ],
}

test('the REST file has the document, pages and component maps the bridge reads', () => {
  const { file, images, renders } = convertDocument(doc, { name: 'Game UI' })
  assert.equal(file.name, 'Game UI')
  assert.equal(file.document.type, 'DOCUMENT')
  assert.deepEqual(file.document.children.map(p => [p.id, p.type, p.name]), [['0:1', 'CANVAS', 'Screens'], ['0:3', 'CANVAS', 'Components']])
  assert.deepEqual(file.components['4'], { key: '4', name: 'State=Default', description: 'UNITY: runtime-axis=State', componentSetId: '11' })
  assert.equal(file.componentSets['11'].name, 'Btn')
  assert.deepEqual(images, ['abc123'])
  assert.deepEqual(renders.map(r => r.restId).sort(), ['10', '9'])
})

test('nodes carry REST geometry, paints, constraints and text style', () => {
  const screen = convertDocument(doc).file.document.children[0].children[0]
  assert.deepEqual(screen.size, { x: 1080, y: 2400 })
  assert.deepEqual(screen.relativeTransform, [[1, 0, 0], [-0, 1, 0]])
  assert.equal(screen.clipsContent, true)
  assert.deepEqual(screen.fills[0].color, color('#202040'))
  const [inst, art] = screen.children
  assert.equal(inst.componentId, '4')
  assert.deepEqual(inst.constraints, { horizontal: 'CENTER', vertical: 'BOTTOM' })
  const label = inst.children[0]
  assert.equal(label.id, 'I6;5', 'an instance child takes the id of its master child')
  assert.equal(label.style.fontWeight, 700)
  assert.equal(label.style.italic, true)
  assert.equal(label.style.letterSpacing, 4)
  assert.equal(label.style.lineHeightUnit, 'INTRINSIC_%')
  assert.equal(label.style.textAlignHorizontal, 'CENTER')
  assert.deepEqual(art.fills[0], { type: 'IMAGE', visible: true, opacity: 1, blendMode: 'NORMAL', imageRef: 'abc123', scaleMode: 'STRETCH' })
  assert.deepEqual(screen.children[3].rectangleCornerRadii, [4, 4, 0, 0])
})

test('render rule, colours and folder names follow the bridge', () => {
  assert.equal(needsRender({ type: 'VECTOR' }), true)
  assert.equal(needsRender({ type: 'RECTANGLE', fills: [{ type: 'SOLID' }] }), false)
  assert.equal(needsRender({ type: 'RECTANGLE', cornerRadius: 3 }), true)
  assert.equal(needsRender({ type: 'FRAME', cornerRadius: 3, children: [{ type: 'TEXT' }] }), false)
  assert.equal(needsRender({ type: 'GROUP', children: [{ type: 'VECTOR' }, { type: 'ELLIPSE' }] }), true)
  assert.deepEqual(color('#FF000080'), { r: 1, g: 0, b: 0, a: 128 / 255 })
  assert.deepEqual(color({ r: 0, g: 0, b: 0, a: 0.25 }), { r: 0, g: 0, b: 0, a: 0.25 })
  assert.equal(folderName('Game UI.v2'), 'Game UI_v2')
  assert.equal(folderName(''), 'Document')
  assert.deepEqual(screenFrames(doc).map(f => f.name), ['Screen-Shop'])
})

test('live export of a .figcraft file writes the offline bundle', { skip: !existsSync(CLI) && 'figcraft-cli not installed' }, () => {
  const unity = mkdtempSync(join(tmpdir(), 'unity-'))
  mkdirSync(join(unity, 'Assets'))
  const out = execFileSync('node', [join(here, '..', 'scripts', 'figcraft_to_rest.mjs'), '--unity', unity,
    '--file', join(here, 'fixtures', 'shop-unity.figcraft'), '--doc-name', 'Shop UI'], { encoding: 'utf8' })
  assert.match(out, /1 image fills, 1 renders, 1 visual-check references/)
  const file = JSON.parse(readFileSync(join(unity, 'Assets', 'FigmaOutput.json'), 'utf8'))
  assert.equal(file.name, 'Shop UI')
  const fill = file.document.children[0].children[0].children.find(n => n.name === 'Art-Hero').fills[0]
  const png = readFileSync(join(unity, 'Assets/_Project/UI/Sprites/Shop UI', `${fill.imageRef}.png`))
  assert.equal(png.subarray(1, 4).toString(), 'PNG')
  const ref = readFileSync(join(unity, 'Library/FigmaVisualCheck/Screen-Shop/figma.png'))
  assert.deepEqual([ref.readUInt32BE(16), ref.readUInt32BE(20)], [1080, 2400], 'the reference is the frame at 1x')
})
