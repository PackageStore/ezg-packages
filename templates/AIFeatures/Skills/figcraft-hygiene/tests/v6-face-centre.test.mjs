import test from 'node:test'
import assert from 'node:assert/strict'
import { loadPredicates, tree, ctxFor } from './harness.mjs'

const { PREDICATES } = loadPredicates('v6-face-centre.js')
const params = {
  tol: 1, facePattern: '^(face|plate)$', maxFaceHeight: 240, maxAscend: 4, axes: 'xy',
  constructionPattern: '^(lip|stroke|outline|gloss|highlight|rim|shine|shadow|track|bg|background|hit)$',
}
const run = (root, p = params) => PREDICATES['V-6'](root, p, ctxFor())
const screen = children => tree({ type: 'FRAME', name: 'Screen', box: [0, 0, 1080, 2400], children })
const lip = (oy, spread = 0) => [{ type: 'INNER_SHADOW', offset: { x: 0, y: oy }, spread, radius: 0 }]
const label = box => ({ type: 'TEXT', name: 'Label', box })

test('label centred on the face above a 10 px lip passes', async () => {
  const s = screen([{ type: 'FRAME', name: 'Btn', box: [0, 0, 200, 100], children: [
    { type: 'FRAME', name: 'face', box: [0, 0, 200, 100], effects: lip(-10) },
    label([50, 25, 100, 40]),
  ] }])
  assert.equal((await run(s)).length, 0)
})

test('label centred on the whole box sits half a lip low and fails', async () => {
  const s = screen([{ type: 'FRAME', name: 'Btn', box: [0, 0, 200, 100], children: [
    { type: 'FRAME', name: 'face', box: [0, 0, 200, 100], effects: lip(-10) },
    label([50, 30, 100, 40]),
  ] }])
  const f = await run(s)
  assert.equal(f.length, 1)
  assert.equal(f[0].name, 'Btn')
  assert.match(f[0].detail, /0, 5 px off the face centre/)
})

test('content that reaches into the lip fails', async () => {
  const s = screen([{ type: 'FRAME', name: 'Chip', box: [0, 0, 318, 100], children: [
    { type: 'INSTANCE', name: 'Plate', box: [0, 4, 318, 92], children: [
      { type: 'RECTANGLE', name: 'Rectangle 1', box: [0, 4, 318, 92], effects: lip(-8, 4) },
    ] },
    { type: 'FRAME', name: 'Icon', box: [12, 12, 76, 76] },
    { type: 'TEXT', name: 'Time', box: [110, 42, 190, 53] },
  ] }])
  const f = await run(s)
  assert.equal(f.length, 1)
  assert.doesNotMatch(f[0].detail, /Icon leaves/)
  assert.match(f[0].detail, /Time leaves the face on the bottom by 7 px/)
})

test('the innermost face wins over a face instance that holds its lip', async () => {
  const s = screen([{ type: 'FRAME', name: 'Boost', box: [0, 0, 240, 100], children: [
    { type: 'INSTANCE', name: 'Face', box: [4, 4, 84, 93], children: [
      { type: 'BOOLEAN_OPERATION', name: 'lip', box: [4, 4, 84, 93] },
      { type: 'ELLIPSE', name: 'face', box: [4, 4, 84, 84] },
    ] },
    { type: 'INSTANCE', name: 'Icon', box: [14, 14, 64, 64] },
    label([96, 35, 130, 30]),
  ] }])
  assert.equal((await run(s)).length, 0)
})

test('content beside the face is not part of it', async () => {
  const s = screen([{ type: 'FRAME', name: 'Pill', box: [0, 0, 240, 100], children: [
    { type: 'ELLIPSE', name: 'face', box: [0, 0, 100, 100] },
    { type: 'INSTANCE', name: 'Icon', box: [20, 30, 60, 40] },
    label([110, 0, 120, 100]),
  ] }])
  assert.equal((await run(s)).length, 0)
})

test('hidden content, construction layers and tall plates are skipped', async () => {
  const s = screen([
    { type: 'FRAME', name: 'Btn', box: [0, 0, 200, 100], children: [
      { type: 'FRAME', name: 'face', box: [0, 0, 200, 100] },
      { type: 'VECTOR', name: 'gloss', box: [0, 0, 40, 40] },
      { ...label([0, 0, 50, 20]), visible: false },
      label([50, 30, 100, 40]),
    ] },
    { type: 'FRAME', name: 'Popup', box: [0, 500, 1000, 800], children: [
      { type: 'INSTANCE', name: 'Plate', box: [0, 500, 1000, 800] },
      label([0, 500, 300, 50]),
    ] },
  ])
  assert.equal((await run(s)).length, 0)
})

test('axes y ignores a horizontal offset', async () => {
  const s = screen([{ type: 'FRAME', name: 'Money', box: [0, 0, 240, 100], children: [
    { type: 'RECTANGLE', name: 'Plate', box: [0, 0, 240, 100] },
    { type: 'INSTANCE', name: 'Icon', box: [6, 6, 88, 88] },
    label([106, 30, 100, 40]),
  ] }])
  assert.equal((await run(s)).length, 1)
  assert.equal((await run(s, { ...params, axes: 'y' })).length, 0)
})

test('a text component frame that paints nothing is measured by its text ink', async () => {
  const ink = { type: 'TEXT', name: 'Text', box: [70, 30, 60, 30], absoluteRenderBounds: { x: 70, y: 30, width: 60, height: 30 } }
  const s = screen([{ type: 'FRAME', name: 'Btn', box: [0, 0, 200, 100], children: [
    { type: 'FRAME', name: 'face', box: [0, 0, 200, 100], effects: lip(-10) },
    { type: 'INSTANCE', name: 'Label', box: [40, 20, 150, 60], fills: [{ type: 'SOLID', visible: false }],
      absoluteRenderBounds: { x: 40, y: 20, width: 150, height: 60 }, children: [ink] },
  ] }])
  assert.equal((await run(s)).length, 0)
})

test('a face inside a hidden state is checked from its shown leaves', async () => {
  const s = screen([{ type: 'FRAME', name: 'Ad', visible: false, box: [0, 0, 400, 400], children: [
    { type: 'FRAME', name: 'Close', box: [0, 0, 200, 100], children: [
      { type: 'FRAME', name: 'face', box: [0, 0, 200, 100], effects: lip(-10) },
      { type: 'FRAME', name: 'Container', box: [0, 0, 200, 100], children: [
        label([50, 30, 100, 40]),
        { ...label([0, 0, 10, 10]), name: 'Spare', visible: false },
      ] },
    ] },
  ] }])
  const f = await run(s)
  assert.equal(f.length, 1)
  assert.match(f[0].detail, /0, 5 px off/)
})

test('a button cut by a clip gives the same result as the same button uncut', async () => {
  const ink = (box, shown) => ({ ...label(box), absoluteRenderBounds: { x: shown[0], y: shown[1], width: shown[2], height: shown[3] } })
  const btn = (labelNode) => ({ type: 'FRAME', name: 'Btn', box: [0, 100, 200, 100], children: [
    { type: 'FRAME', name: 'face', box: [0, 100, 200, 100] }, labelNode,
  ] })
  const centred = [50, 130, 100, 40], low = [50, 145, 100, 40]
  const uncut = (box) => screen([btn(ink(box, box))])
  // the viewport ends at y 150: the button and its label show only their upper part
  const inList = (box, depth) => {
    let node = btn(ink(box, [box[0], box[1], box[2], 150 - box[1]]))
    for (let i = 0; i < depth; i++) node = { type: 'FRAME', name: 'Row-' + i, box: [0, 100, 200, 100], children: [node] }
    return screen([{ type: 'FRAME', name: 'Scroll-List', box: [0, 0, 400, 150], clipsContent: true, children: [node] }])
  }
  assert.equal((await run(uncut(centred))).length, 0)
  for (const depth of [0, 1, 3]) assert.equal((await run(inList(centred, depth))).length, 0, 'depth ' + depth)
  const want = (await run(uncut(low)))[0].detail
  assert.match(want, /0, 15 px off the face centre/)
  for (const depth of [0, 1, 3]) assert.equal((await run(inList(low, depth)))[0].detail, want, 'depth ' + depth)
})

test('a button half off a clipping screen frame is measured whole', async () => {
  const fab = (box, shown) => tree({ type: 'FRAME', name: 'Screen', box: [0, 0, 1080, 2400], clipsContent: true, children: [
    { type: 'FRAME', name: 'Fab', box: [-60, 500, 120, 120], children: [
      { type: 'ELLIPSE', name: 'face', box: [-60, 500, 120, 120] },
      { type: 'INSTANCE', name: 'Icon', box, absoluteRenderBounds: { x: shown[0], y: shown[1], width: shown[2], height: shown[3] }, children: [
        { type: 'VECTOR', name: 'Shape', box },
      ] },
    ] },
  ] })
  assert.equal((await run(fab([-40, 520, 80, 80], [0, 520, 40, 80]))).length, 0)
  assert.match((await run(fab([-20, 520, 80, 80], [0, 520, 60, 80])))[0].detail, /20, 0 px off the face centre/)
})

test('art cut to a shape by a mask inside the part counts by what the mask shows', async () => {
  const card = (clips) => screen([{ type: 'FRAME', name: 'Scroll-List', box: [0, 0, 400, 150], clipsContent: clips, children: [
    { type: 'FRAME', name: 'Mask-Card', box: [0, 100, 200, 100], clipsContent: true, children: [
      { type: 'RECTANGLE', name: 'face', box: [0, 100, 200, 100] },
      { type: 'FRAME', name: 'Mask-Art', box: [20, 120, 160, 60], clipsContent: true,
        absoluteRenderBounds: { x: 20, y: 120, width: 160, height: clips ? 30 : 60 }, children: [
          { type: 'RECTANGLE', name: 'Pattern', box: [-100, 0, 500, 400] },
        ] },
    ] },
  ] }])
  assert.equal((await run(card(false))).length, 0)
  assert.equal((await run(card(true))).length, 0)
})
