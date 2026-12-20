// Mount the Desktop half with a fake SDK in jsdom: catches syntax errors, bad hooks and broken RPC wiring.
// Run: node tests/desktop.unit.mjs   (uses ~/.hermes/hermes-agent/apps/desktop/node_modules, or DESKTOP_ROOT)
import { createRequire } from 'node:module'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { strict as assert } from 'node:assert'

const desktop = process.env.DESKTOP_ROOT || path.join(os.homedir(), '.hermes/hermes-agent/apps/desktop')
const req = createRequire(path.join(desktop, 'package.json'))
const esbuild = req('esbuild'), React = req('react'), { JSDOM } = req('jsdom')
const dom = new JSDOM('<!doctype html><div id=bar></div><div id=page></div><div id=strip></div>')
globalThis.window = dom.window; globalThis.document = dom.window.document
globalThis.IS_REACT_ACT_ENVIRONMENT = true
const { createRoot } = req('react-dom/client'), { act } = React
const h = React.createElement

const calls = []
const atom = v => { const ls = new Set(); return { get: () => v, set: n => { v = n; ls.forEach(f => f(n)) }, listen: f => (ls.add(f), () => ls.delete(f)) } }
const state = { gateway: atom('open'), focusedSessionId: atom('s1'), busy: atom(false) }
const backend = { preset: 'off', neo: true, ai: false, officialNeo: false }
const team = { moa: false, delegate: false }
let draft = '', inserted = null, insertMode = null, delegationSet = null, navigated = null, failTeam = false, resolved = true, routeKnown = true, ours = false
const role = (families, model) => ({ families, model: resolved ? model : null })
const teamReply = () => ({ available: true, ...team, activity: [{ role: 'advise', ok: true, model: 'claude-mythos-5-2', ms: 3140 }],
  backend: { session: ours ? 'subscription_team' : 'default', ours }, jevVia: 'magpie',
  route: !routeKnown ? null : { eligible: true, provider: 'magpie', model: 'claude-opus-5-5', resolved, reason: resolved ? null : 'Reading the model list', roles: {
    advise: role(['mythos', 'fable'], 'claude-mythos-5-2'), research: role(['haiku'], 'claude-haiku-5-5'), implement: role(['sonnet'], 'claude-sonnet-5-5'),
    analyze: role(['sonnet'], 'claude-sonnet-5-5'), review: role(['main'], 'claude-opus-5-5') } } })
globalThis.__sdk = {
  host: {
    state, navigate: to => { navigated = to },
    composer: { getDraft: async () => draft, insertText: async (_s, t, o) => { inserted = t; insertMode = o?.mode; return true } },
    request: async (method, params) => {
      calls.push([method, params])
      const name = method.replace('plugin.hermes-toolbox.', '')
      if (name === 'settings') { if (params.name) backend[params.name] = params.value; return { available: true, ...backend, version: '5.3.0' } }
      if (name === 'status') return { available: true, kinds: ['code'], nudges: ['edit'] }
      if (name === 'predict') return { status: 'local', intent: 'verify' }
      if (name === 'team') { if (params.name) { if (failTeam) throw new Error('down'); team[params.name] = params.value } return teamReply() }
      if (name === 'official') return { available: true,
        moa: { presets: [{ name: 'default', enabled: true, aggregator: 'openrouter:claude-opus-4.8', references: ['a', 'b'] }], default: 'default' },
        delegation: { backend: 'default', backends: [{ name: 'default', label: 'Default', available: true }, { name: 'model_map', label: 'Model routes', available: true }] },
        compression: { engine: 'hermes-toolbox', prepareAhead: true, enabled: true, model: null, provider: 'auto' }, cache: { ttl: 'auto' } }
      if (name === 'delegation') { delegationSet = params.backend; return { available: true, moa: { presets: [], default: 'default' },
        delegation: { backend: params.backend, backends: [] }, compression: { engine: 'compressor', prepareAhead: true, enabled: true }, cache: { ttl: 'auto' } } }
      if (method === 'delegation.status') return { active: [{}], max_concurrent_children: 3 }
      throw new Error('unknown ' + method)
    },
  },
  COMPOSER_AREAS: { actions: 'actions', underside: 'underside' },
  pluginSettingsHref: (id, page) => `/settings/plugins/${id}/${page}`,
  ToggleRow: ({ label, checked, onChange }) => h('button', { 'data-toggle': label, onClick: () => onChange(!checked) }, label + (checked ? ' [on]' : ' [off]')),
  Switch: ({ checked, disabled, onCheckedChange, ...p }) => h('button', { role: 'switch', 'aria-checked': checked, 'aria-label': p['aria-label'], disabled, onClick: () => onCheckedChange(!checked) }),
  SegmentedControl: ({ options, value, onChange }) => h('div', { role: 'group' }, options.map(o => h('button', { key: o.id, 'aria-pressed': o.id === value, onClick: () => onChange(o.id) }, o.label))),
  StatusDot: p => h('span', { 'data-dot': p.tone }),
  useValue: a => { const [v, set] = React.useState(a.get()); React.useEffect(() => a.listen(set), [a]); return v },
  useI18n: () => ({ locale: 'zh-CN' }),
  Button: ({ size, variant, ...p }) => h('button', p),
  Popover: ({ open, onOpenChange, children }) => h('div', { 'data-open': open }, h('button', { 'data-popover-open': '', onClick: () => onOpenChange(!open) }), children),
  PopoverTrigger: p => p.children, PopoverContent: p => h('div', { id: 'content' }, p.children),
}
const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'tb5-')), 'plugin.mjs')
await esbuild.build({
  entryPoints: [new URL('../desktop/plugin.js', import.meta.url).pathname], bundle: true, format: 'esm', outfile: out, logLevel: 'silent',
  plugins: [{ name: 'fake', setup(b) {
    b.onResolve({ filter: /^@hermes\/plugin-sdk$/ }, () => ({ path: 'sdk', namespace: 'fake' }))
    b.onResolve({ filter: /^react$/ }, () => ({ path: 'react', namespace: 'fake' }))
    b.onLoad({ filter: /^sdk$/, namespace: 'fake' }, () => ({ contents: 'module.exports=globalThis.__sdk', loader: 'js' }))
    b.onLoad({ filter: /^react$/, namespace: 'fake' }, () => ({ contents: 'module.exports=globalThis.__react', loader: 'js' }))
  } }],
})
globalThis.__react = React
const plugin = (await import(out)).default
const regs = [], pages = [], storage = new Map(), disposers = []
plugin.register({
  register: r => regs.push(r), registerSettingsPage: p => pages.push(p), onDispose: f => disposers.push(f),
  storage: { get: (k, d) => storage.has(k) ? storage.get(k) : d, set: (k, v) => storage.set(k, v) },
})
const tick = (ms = 20) => act(async () => { await new Promise(r => setTimeout(r, ms)) })
const click = el => act(async () => { el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true })); await new Promise(r => setTimeout(r, 15)) })
const mount = async (where, render) => { const root = createRoot(document.getElementById(where)); await act(async () => root.render(h(render))); await tick(); return root }
const text = where => document.getElementById(where).textContent
const sw = (where, label) => document.querySelector(`#${where} [role=switch][aria-label="${label}"]`)
const turn = async (ms = 40) => { await act(async () => { state.busy.set(true); state.busy.set(false) }); await tick(ms) }

assert.equal(plugin.version, '5.6.1')
assert.deepEqual(regs.map(r => r.id).sort(), ['next', 'reading', 'team'])
await tick()

// --- composer button and popover: the team roster is the whole popover
const bar = await mount('bar', regs.find(r => r.id === 'team').render)
const trigger = document.querySelector('#bar button[aria-label]')
assert.equal(trigger.getAttribute('aria-label'), '工具箱')
assert.equal(trigger.textContent, '', 'icon-only trigger')
assert.equal(document.querySelectorAll('#bar [data-dot]').length, 0, 'no dot while the team is off')
await click(document.querySelector('#bar [data-popover-open]'))
for (const s of ['本对话的团队', 'claude-opus-5-5', 'MoA 顾问', '顾问claude-mythos-5-2', '智能委派', '检索claude-haiku-5-5', '执行claude-sonnet-5-5',
  '分析claude-sonnet-5-5', '复核claude-opus-5-5主模型', '上次调用: 顾问 claude-mythos-5-2, 3.1 秒', '全部设置'])
  assert.ok(text('bar').includes(s), 'popover shows ' + s + '\n' + text('bar'))
for (const s of ['任务指引', '/moa', '外观', '普通子代理', '压缩', 'default 后端']) assert.ok(!text('bar').includes(s), 'popover leaves out ' + s)

// switch: answers at once, reaches the backend, lights the dot
await click(sw('bar', 'MoA 顾问'))
assert.equal(team.moa, true)
assert.equal(sw('bar', 'MoA 顾问').getAttribute('aria-checked'), 'true')
assert.equal(document.querySelector('#bar button[aria-label^="工具箱"]').getAttribute('aria-label'), '工具箱（团队已开）')
assert.equal(document.querySelectorAll('#bar [data-dot]').length, 1)
// a failed save rolls back and says so
failTeam = true
await click(sw('bar', '智能委派'))
assert.equal(sw('bar', '智能委派').getAttribute('aria-checked'), 'false', 'rolled back')
assert.ok(text('bar').includes('没保存上'), 'failure is visible')
failTeam = false
// a turn boundary refreshes without blanking the roster
await act(async () => { state.busy.set(true) })
assert.ok(text('bar').includes('claude-mythos-5-2'), 'no flicker during refresh')
await act(async () => { state.busy.set(false) })
await tick()
// before the catalog arrives, families are shown instead of exact models, with the reason
resolved = false
await turn()
assert.ok(text('bar').includes('顾问mythos / fable'), text('bar'))
assert.ok(text('bar').includes('模型目录：Reading the model list'), text('bar'))
resolved = true
// delegation on while this chat's backend has no team roles: say so and offer the switch
team.delegate = true
await turn()
assert.ok(text('bar').includes('本对话的子代理用的是 default 后端'), text('bar'))
await click([...document.querySelectorAll('#bar button')].find(b => b.textContent === '新对话改用 Subscription team'))
assert.equal(delegationSet, 'subscription_team')
assert.ok(text('bar').includes('已切到 Subscription team'), 'switch confirmed, button gone: ' + text('bar'))
assert.ok(![...document.querySelectorAll('#bar button')].some(b => b.textContent === '新对话改用 Subscription team'))
ours = true
await turn()
assert.ok(!text('bar').includes('default 后端'), 'note gone once the backend is ours')
delegationSet = null; team.delegate = false
// a chat with no turn yet: switches work, roster waits
routeKnown = false
await turn()
assert.ok(text('bar').includes('在这个对话发一条消息后显示团队'), text('bar'))
assert.equal(sw('bar', 'MoA 顾问').disabled, false)
routeKnown = true
await turn()
// settings link
await click([...document.querySelectorAll('#bar button')].find(b => b.textContent === '全部设置'))
assert.equal(navigated, '/settings/plugins/hermes-toolbox/settings')

// --- settings page
draft = 'review the plan'
const page = await mount('page', pages[0].render)
await tick(40)
for (const s of ['本对话的团队', '两个开关都关着时不往对话加任何内容', '下一句建议 [on]', '任务指引', '不加任何指引',
  'Hermes 自带的功能', 'default：由 openrouter:claude-opus-4.8 作答，2 个参考模型', '普通子代理用的模型', '运行中 1 个，最多同时 3 个',
  'context.engine 还写着 hermes-toolbox', '预压缩开', 'Hermes 默认（在 设置 → 模型 → 辅助模型 里指定）', '外观', 'Hermes Toolbox 5.6.1'])
  assert.ok(text('page').includes(s), 'settings page shows ' + s + '\n' + text('page'))
// Jev key: the route line and a link to the host's masked secret form
assert.ok(text('page').includes('Jev：经本机 Magpie（jev-preview）'), text('page'))
await click([...document.querySelectorAll('#page button')].find(b => b.textContent === '填写 Jev API key…'))
assert.equal(navigated, '/settings?tab=plugins&agent=hermes-toolbox')
assert.ok(!text('bar').includes('填写 Jev API key'), 'popover stays compact')
for (const s of ['diff', '团队按对话选'])
  assert.ok(!text('page').includes(s), 'settings page leaves out ' + s)
const seg = label => [...document.querySelectorAll('#page [role=group] button')].find(b => b.textContent === label)
await click(seg('智能'))
assert.equal(backend.preset, 'smart')
await tick(40)
assert.ok(text('page').includes('上一轮: 改代码, 提醒过改后验证'), text('page'))
const moaOnce = () => [...document.querySelectorAll('#page button')].find(b => b.textContent === '在草稿前加 /moa')
await click(moaOnce())
assert.equal(inserted, '/moa '); assert.equal(insertMode, 'prefix')
inserted = null; draft = '/moa already'
await click(moaOnce())
assert.equal(inserted, null, 'no double /moa')
const select = document.querySelector('#toolbox-backend')
await act(async () => { select.value = 'model_map'; select.dispatchEvent(new dom.window.Event('change', { bubbles: true })); await new Promise(r => setTimeout(r, 15)) })
assert.equal(delegationSet, 'model_map')

// --- suggestion strip
draft = ''
const strip = await mount('strip', regs.find(r => r.id === 'next').render)
calls.length = 0
await turn(500)
assert.ok(calls.some(([m]) => m.endsWith('.predict')), 'predict after a turn')
assert.ok(text('strip').includes('跑一下测试验证'), text('strip'))
await click(document.querySelector('#strip button'))
assert.equal(inserted, '跑一下测试验证'); assert.equal(text('strip'), '', 'gone once used')
// a draft suppresses prediction
calls.length = 0; draft = 'typing'
await turn(500)
assert.ok(!calls.some(([m]) => m.endsWith('.predict')), 'no prediction over a draft')
// Hermes' own suggestions on: Toolbox stays quiet and the page says why
draft = ''; backend.officialNeo = true
await click(seg('关闭'))   // any save refreshes the settings
calls.length = 0
await turn(500)
assert.ok(!calls.some(([m]) => m.endsWith('.predict')), 'no duplicate suggestion')
assert.ok(text('page').includes('Toolbox 不再重复给'), text('page'))
assert.ok(!document.querySelector('#page [data-toggle="下一句建议"]'), 'no dead switch')

for (const r of [bar, page, strip]) await act(async () => r.unmount())
disposers.forEach(f => f())
console.log('desktop.unit: OK')
