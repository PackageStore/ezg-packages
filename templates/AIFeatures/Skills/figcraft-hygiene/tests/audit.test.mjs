import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, writeFileSync, readFileSync, copyFileSync, mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { run, parseArgs } from '../scripts/audit.mjs'
import { DEFAULT_CLI } from '../scripts/figcraft-client.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const fx = (...p) => join(here, 'fixtures', ...p)
const project = fx('project.json')
const dump = fx('shop-inspect.json')
const tmp = (name) => join(mkdtempSync(join(tmpdir(), 'fco-')), name)

async function audit(args) {
  const lines = [], errs = []
  const code = await run(args, { out: s => lines.push(s), err: s => errs.push(s) })
  return { code, text: lines.join('\n'), err: errs.join('\n') }
}

function projectWithDebt(entries) {
  const dir = mkdtempSync(join(tmpdir(), 'fch-'))
  mkdirSync(join(dir, 'debt'))
  const p = JSON.parse(readFileSync(project, 'utf8'))
  writeFileSync(join(dir, 'debt', 'shop.json'), JSON.stringify({ entries }))
  copyFileSync(fx('shop.figcraft'), join(dir, 'shop.figcraft'))
  writeFileSync(join(dir, 'project.json'), JSON.stringify(p))
  return join(dir, 'project.json')
}

test('parseArgs rules', () => {
  assert.throws(() => parseArgs(['--screens', 'A']), /--project/)
  assert.throws(() => parseArgs(['--project', 'p', '--screens', 'A', '--page', 'B']), /exactly one/)
  assert.throws(() => parseArgs(['--project', 'p', '--page', 'B', '--file', 'x', '--from-json', 'y']), /at most one/)
  assert.equal(parseArgs(['--project', 'p', '--page', 'B', '--attach']).attach, 7980)
  assert.equal(parseArgs(['--project', 'p', '--page', 'B', '--attach', '8000']).attach, 8000)
})

test('offline dump: every rule row runs and the blocking rows fail the screen', async () => {
  const out = tmp('out.json')
  const r = await audit(['--project', project, '--from-json', dump, '--screens', 'Screen-Shop', '--json', out])
  assert.equal(r.code, 1, r.err)
  const doc = JSON.parse(readFileSync(out, 'utf8'))
  const rules = new Set(doc.findings.map(f => f.rule))
  for (const id of ['S-2', 'S-3', 'S-7', 'S-8', 'S-9', 'S-10', 'V-3', 'V-4', 'V-6']) assert.ok(rules.has(id), `${id} missing: ${r.text}`)
  assert.ok(doc.findings.some(f => f.rule === 'S-10' && /family section Card/.test(f.detail)))
  assert.equal(doc.findings.find(f => f.rule === 'S-9').name, 'Text_Title')
  assert.equal(doc.targets[0].name, 'Screen-Shop')
})

test('--fail-on none passes; --rules limits the rows; unknown screen is a config error', async () => {
  assert.equal((await audit(['--project', project, '--from-json', dump, '--page', 'Screens', '--fail-on', 'none'])).code, 0)
  const r = await audit(['--project', project, '--from-json', dump, '--nodes', '5', '--rules', 'S-1'])
  assert.equal(r.code, 1)
  assert.match(r.text, /S-1 \[block\] .*Frame 1 - no FRAME child/)
  assert.equal((await audit(['--project', project, '--from-json', dump, '--screens', 'Nope'])).code, 2)
})

test('debt waives a finding and an unknown debt code is exit 2', async () => {
  const p = projectWithDebt([{ rule: 'S-1', nodeId: '5', code: 'designer-intent' }, { rule: 'S-2', nodeId: '999', code: 'other', issue: '#1' }])
  const r = await audit(['--project', p, '--from-json', dump, '--nodes', '5', '--rules', 'S-1,S-2'])
  assert.match(r.text, /debt: 1 waived, 1 stale/)
  const bad = projectWithDebt([{ rule: 'S-1', nodeId: '5', code: 'nope' }])
  assert.equal((await audit(['--project', bad, '--from-json', dump, '--nodes', '5'])).code, 2)
})

test('--jobs runs several audits from one dump', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'fcj-'))
  const jobs = join(dir, 'jobs.json')
  writeFileSync(jobs, JSON.stringify([{ name: 'screen', screens: ['Screen-Shop'], rules: ['S-7'] }, { name: 'missing', nodes: ['424242'] }]))
  const r = await audit(['--project', project, '--from-json', dump, '--jobs', jobs, '--json', join(dir, 'all.json')])
  assert.equal(r.code, 2)
  const all = JSON.parse(readFileSync(join(dir, 'all.json'), 'utf8'))
  assert.equal(all.jobs[0].findings.length, 1)
  assert.match(all.jobs[1].error, /not found: 424242/)
})

test('an unreachable FigCraft is exit 3', async () => {
  const r = await run(['--project', project, '--attach', '9', '--page', 'Screens'],
    { out: () => {}, err: () => {}, connect: async () => { throw new Error('ECONNREFUSED') } })
  assert.equal(r, 3)
})

test('live headless run on the .figcraft file gives the same verdict as the dump', { skip: !existsSync(DEFAULT_CLI) && 'figcraft-cli not installed' }, async () => {
  const p = projectWithDebt([])
  const live = tmp('live.json'), off = tmp('off.json')
  const a = await audit(['--project', p, '--screens', 'Screen-Shop', '--json', live])
  const b = await audit(['--project', p, '--from-json', dump, '--screens', 'Screen-Shop', '--json', off])
  assert.equal(a.code, 1, a.err)
  const key = d => JSON.parse(readFileSync(d, 'utf8')).findings.map(f => `${f.rule}@${f.nodeId}`).sort()
  assert.deepEqual(key(live), key(off))
})
