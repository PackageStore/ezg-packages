import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { adapt, flatten, assertWhole } from '../scripts/adapt.mjs'
import { loadPredicates, ctxFor } from './harness.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const dump = JSON.parse(readFileSync(join(here, 'fixtures', 'shop-inspect.json'), 'utf8'))
const screenRaw = dump.pages[0].children.find(n => n.name === 'Screen-Shop')
const screen = adapt(screenRaw, { styles: dump.styles })
const byName = name => flatten(screen).find(n => n.name === name)

test('FigCraft fields map to the Plugin API shape', () => {
  const popup = byName('Container-ShopPopup')
  assert.equal(popup.id, '3')
  assert.equal(popup.parent, screen)
  assert.deepEqual(popup.absoluteBoundingBox, { x: 30, y: 400, width: 1020, height: 1200 })
  assert.equal(popup.clipsContent, true)
  assert.deepEqual(popup.constraints, { horizontal: 'MIN', vertical: 'MIN' })
  assert.equal(byName('Frame 1').clipsContent, false)
  assert.equal(byName('Icon-A').fills[0].type, 'SOLID')
  const plate = byName('plate')
  assert.equal(plate.effects[0].type, 'INNER_SHADOW')
  assert.deepEqual(plate.effects[0].offset, { x: 0, y: -8 })
})

test('text style ids and names come through', () => {
  assert.equal(byName('Text_Title').textStyleId, '')
  const label = byName('Label')
  assert.notEqual(label.textStyleId, '')
  assert.deepEqual(label.boundStyleNames, ['Text-Body'])
})

test('constraints, layout, radii, grid style, instances, images and mixed text', async () => {
  const raw = {
    id: 1, name: 'R', type: 'FRAME', clip: false, styles: { grid: 'S:9' },
    layout: { mode: 'vertical' }, cornerRadius: [1, 2, 3, 4],
    constraints: { horizontal: 'leftRight', vertical: 'center' },
    children: [
      { id: 2, name: 'I', type: 'INSTANCE', mainComponent: 7, mainComponentName: 'Btn' },
      { id: 3, name: 'P', type: 'RECTANGLE', cornerRadius: 6, fills: [{ type: 'image', image: 'ab12' }] },
      { id: 4, name: 'T', type: 'TEXT', textStyleRanges: [[0, 2, 'S:1'], [2, 4, 'S:2']] },
      { id: 5, name: 'H', type: 'RECTANGLE', visible: false },
    ],
  }
  const n = adapt(raw)
  assert.equal(n.layoutMode, 'VERTICAL')
  assert.equal(n.gridStyleId, 'S:9')
  assert.deepEqual([n.topLeftRadius, n.topRightRadius, n.bottomRightRadius, n.bottomLeftRadius], [1, 2, 3, 4])
  assert.deepEqual(n.constraints, { horizontal: 'STRETCH', vertical: 'CENTER' })
  assert.deepEqual(await n.children[0].getMainComponentAsync(), { id: '7', name: 'Btn' })
  assert.equal(n.children[1].fills[0].type, 'IMAGE')
  assert.equal(n.children[1].bottomLeftRadius, 6)
  assert.equal(n.children[2].textStyleMixed, true)
  assert.equal(n.children[3].visible, false)
  assert.equal(adapt({ id: 9, name: 'x', type: 'FRAME' }).layoutMode, 'NONE')
})

test('a truncated tree is refused', () => {
  assert.throws(() => assertWhole({ id: 1, name: 'a', children: [{ id: 2, name: 'b', truncated: { offset: 10 } }] }), /truncated/)
  assert.doesNotThrow(() => assertWhole(screenRaw))
})

test('predicates run unchanged on an adapted FigCraft tree', async () => {
  const { PREDICATES } = loadPredicates('s7-clip.js', 's8-popup.js', 'v4-grid.js', 'v6-face-centre.js')
  const project = JSON.parse(readFileSync(join(here, 'fixtures', 'project.json'), 'utf8'))
  const ctx = ctxFor(project)
  const s7 = await PREDICATES['S-7'](screen, { allowPattern: 'Scroll|^Mask-' }, ctx)
  assert.deepEqual(s7.map(f => f.name), ['Container-ShopPopup'])
  const s8 = await PREDICATES['S-8'](screen, { containerPattern: '^Container-.*Popup$', edgeTol: 1 }, ctx)
  assert.ok(s8.some(f => /constraints MIN\/MIN/.test(f.detail)))
  assert.ok(s8.some(f => /clipsContent is on/.test(f.detail)))
  assert.deepEqual((await PREDICATES['V-4'](screen, {}, ctx)).map(f => f.detail), ['no layout grid style'])
  const v6 = await PREDICATES['V-6'](screen, { tol: 1, facePattern: '^(face|plate)$', constructionPattern: '^(lip|shadow)$', maxFaceHeight: 240, maxAscend: 4, axes: 'xy' }, ctx)
  assert.equal(v6.length, 1)
  assert.equal(v6[0].name, 'Btn-Buy')
  assert.match(v6[0].detail, /face plate 330, 1300, 400, 132/)
})
