import { test } from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, writeFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { checkPage } from '../scripts/tidyCanvas.mjs'
import { DEFAULT_CLI } from '../scripts/figcraft-client.mjs'

const H = join(dirname(fileURLToPath(import.meta.url)), '..')
let ids = 0
const frame = (name, x, y, width, height, type = 'FRAME') => ({ id: ++ids, type, name, x, y, width, height })
const section = (name, x, y, width, height, children) => ({ id: ++ids, type: 'SECTION', name, x, y, width, height, children })
const pageOf = (...children) => ({ id: 1, type: 'PAGE', name: 'P', children })

test('check passes when every child lies inside its section', () => {
  const out = checkPage(pageOf(section('A', 0, 0, 500, 400, [frame('a', 100, 100, 300, 200)])))
  assert.deepEqual(out.outside, [])
  assert.equal(out.pass, true)
})

test('check fails on a child that reaches past the box of its section', () => {
  const a = section('A', 0, 0, 500, 400, [frame('in', 100, 100, 300, 200), frame('out', 100, 300, 460, 150)])
  const b = section('B', 600, 0, 500, 400, [frame('b', 100, 100, 300, 200)])
  const out = checkPage(pageOf(a, b))
  assert.equal(out.pass, false)
  assert.equal(out.outside.length, 1)
  assert.equal(out.outside[0].name, 'out')
  assert.deepEqual([out.outside[0].left, out.outside[0].top, out.outside[0].right, out.outside[0].bottom], [0, 0, 60, 50])
})

test('check finds loose masters, overlaps and wide gaps', () => {
  const out = checkPage(pageOf(frame('S1', 0, 0, 1080, 2400), frame('S2', 1000, 0, 1080, 2400), frame('Btn-A', 2500, 0, 200, 80, 'COMPONENT')))
  assert.deepEqual(out.looseMasters.map(m => [m.name, m.family]), [['Btn-A', 'Btn']])
  assert.equal(out.overlaps.length, 1)
  assert.equal(out.wideGaps[0].gap, 420)
})

test('tidy on a real headless FigCraft file makes the page pass', { skip: !existsSync(DEFAULT_CLI) && 'figcraft-cli not installed' }, () => {
  const dir = mkdtempSync(join(tmpdir(), 'tidy-'))
  const script = join(dir, 'build.json'), file = join(dir, 't.figcraft')
  writeFileSync(script, JSON.stringify([
    { command: 'page.rename', params: { id: 1, name: 'Screens' } },
    { command: 'node.create', params: { type: 'frame', name: 'Screen-A', x: 0, y: 0, width: 1080, height: 2400 } },
    { command: 'node.create', params: { type: 'frame', name: 'Screen-B', x: 900, y: 3000, width: 1080, height: 2400 } },
    { command: 'node.create', params: { type: 'component', name: 'Btn-Buy', x: 5000, y: 0, width: 200, height: 80 } },
    { command: 'node.create', params: { type: 'component', name: 'Btn-Sell', x: 6000, y: 900, width: 200, height: 80 } },
    { command: 'node.create', params: { type: 'section', name: 'Row', x: 8000, y: 0, width: 300, height: 300 } },
  ]))
  execFileSync('perl', ['-e', 'alarm 60; exec @ARGV', DEFAULT_CLI, 'run', script, '--out', file], { stdio: 'pipe' })
  const tidy = (mode, ...extra) => {
    try {
      return { code: 0, out: JSON.parse(execFileSync('node', [join(H, 'scripts', 'tidyCanvas.mjs'), '--file', file, '--page', 'Screens', '--mode', mode, ...extra], { encoding: 'utf8' })) }
    } catch (e) {
      return { code: e.status, out: JSON.parse(e.stdout) }
    }
  }
  const before = tidy('check')
  assert.equal(before.code, 1)
  assert.equal(before.out.looseMasters.length, 2)
  const done = tidy('tidy', '--save')
  assert.equal(done.code, 0, JSON.stringify(done.out))
  const after = tidy('check')
  assert.equal(after.code, 0, JSON.stringify(after.out))
  assert.deepEqual(after.out.rows.flat().sort(), ['Btn', 'Screen-A', 'Screen-B'])
})
