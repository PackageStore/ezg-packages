import test from 'node:test'
import assert from 'node:assert/strict'
import { loadPredicates, tree, ctxFor } from './harness.mjs'

const { PREDICATES } = loadPredicates('s2-generic.js', 's6-reuse.js', 's9-names.js', 'v3-text-style.js')
const S2 = { pattern: '^(Frame|Group)( \\d+)?$' }
const S9 = { pattern: '^(slice_\\d+_\\d+|[^_ ]+)$' }

test('S-2 flags FigCraft default names, not inside instances', async () => {
  const root = tree({ type: 'FRAME', name: 'Screen', children: [
    { type: 'FRAME', name: 'Frame 1' }, { type: 'GROUP', name: 'Group 12' }, { type: 'FRAME', name: 'Framework' },
    { type: 'INSTANCE', name: 'Btn', children: [{ type: 'FRAME', name: 'Frame' }] }] })
  assert.deepEqual((await PREDICATES['S-2'](root, S2, ctxFor())).map(f => f.name), ['Frame 1', 'Group 12'])
})

test('S-9 flags underscores and spaces in nodes and bound styles, keeps slice cells', async () => {
  const root = tree({ type: 'FRAME', name: 'Screen', children: [
    { type: 'TEXT', name: 'Text_Title', boundStyleNames: ['Text_Body'] },
    { type: 'TEXT', name: 'Text-Sub', boundStyleNames: ['Text_Body'] },
    { type: 'FRAME', name: 'Plate', children: [{ type: 'RECTANGLE', name: 'slice_0_1' }] },
    { type: 'RECTANGLE', name: 'Rectangle 3' }] })
  const f = await PREDICATES['S-9'](root, S9, ctxFor())
  assert.deepEqual(f.map(x => x.detail), [
    'name "Text_Title" breaks the naming pattern',
    'bound style "Text_Body" breaks the naming pattern',
    'name "Rectangle 3" breaks the naming pattern'])
})

test('V-3 flags text without a style and mixed text, not inside instances', async () => {
  const root = tree({ type: 'FRAME', name: 'S', children: [
    { type: 'TEXT', name: 'A', textStyleId: '' },
    { type: 'TEXT', name: 'B', textStyleId: 'S:1' },
    { type: 'TEXT', name: 'C', textStyleId: '', textStyleMixed: true },
    { type: 'INSTANCE', name: 'I', children: [{ type: 'TEXT', name: 'D', textStyleId: '' }] }] })
  const f = await PREDICATES['V-3'](root, {}, ctxFor())
  assert.deepEqual(f.map(x => [x.name, x.detail]), [['A', 'text has no text style'], ['C', 'text has mixed text styles']])
})

test('S-6 finds art repeated across screens, once, on the first target only', async () => {
  const card = i => ({ type: 'FRAME', name: 'Card ' + i, width: 200, height: 100, children: [
    { type: 'RECTANGLE', name: 'bg', width: 200, height: 100, fills: [{ type: 'SOLID', color: '#fff' }] },
    { type: 'TEXT', name: 't', width: 50, height: 20, characters: 'x' }] })
  const a = tree({ type: 'FRAME', name: 'A', children: [card(1), card(2)] })
  const b = tree({ type: 'FRAME', name: 'B', children: [card(3), { type: 'INSTANCE', name: 'Card', width: 200, height: 100 }] })
  const ctx = { ...ctxFor(), targets: [a, b] }
  const p = { min: 3, minChildren: 1 }
  const f = await PREDICATES['S-6'](a, p, ctx)
  assert.equal(f.length, 1)
  assert.match(f[0].detail, /^3 copies of "Card 1" FRAME 200x100/)
  assert.deepEqual(await PREDICATES['S-6'](b, p, ctx), [])
  assert.deepEqual(await PREDICATES['S-6'](a, { min: 4, minChildren: 1 }, ctx), [])
})

test('S-6 counts repeated image rects', async () => {
  const img = { type: 'RECTANGLE', name: 'coin', width: 40, height: 40, fills: [{ type: 'IMAGE', image: 'h1' }] }
  const root = tree({ type: 'FRAME', name: 'A', children: [img, img, img].map(x => ({ ...x })) })
  const f = await PREDICATES['S-6'](root, { min: 3, minChildren: 1 }, { ...ctxFor(), targets: [root] })
  assert.equal(f.length, 1)
})
