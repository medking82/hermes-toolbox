// Render the Desktop half with a fake SDK: catches syntax errors, bad hooks and broken RPC wiring.
// Run: DESKTOP_ROOT=~/.hermes/hermes-agent/apps/desktop node tests/desktop.unit.mjs
import { createRequire } from 'node:module'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { strict as assert } from 'node:assert'

const desktop = process.env.DESKTOP_ROOT || path.join(os.homedir(), '.hermes/hermes-agent/apps/desktop')
const req = createRequire(path.join(desktop, 'package.json'))
const esbuild = req('esbuild'), React = req('react'), { renderToStaticMarkup } = req('react-dom/server')

const calls = []
const atom = v => { const ls = new Set(); return { get: () => v, set: n => { v = n; ls.forEach(f => f(n)) }, listen: f => (ls.add(f), () => ls.delete(f)) } }
const state = { gateway: atom('open'), focusedSessionId: atom('s1'), busy: atom(false) }
let draft = '', inserted = null, insertMode = null, delegationSet = null
const teamFlags = { moa: false, delegate: false }
const backend = { preset: 'smart', neo: true, ai: false }
globalThis.__sdk = {
  host: {
    state,
    composer: { getDraft: async () => draft, insertText: async (_s, t, o) => { inserted = t; insertMode = o?.mode; return true } },
    request: async (method, params) => {
      calls.push([method, params])
      if (method.endsWith('.settings')) { if (params.name) backend[params.name] = params.value; return { available: true, ...backend, version: '5.2.0' } }
      if (method === 'plugin.hermes-toolbox.status') return { available: true, kinds: ['code'], nudges: ['edit'] }
      if (method.endsWith('.predict')) return { status: 'local', intent: 'verify' }
      if (method.endsWith('.official')) return { available: true,
        moa: { presets: [{ name: 'default', enabled: true, aggregator: 'magpie:claude/opus', references: ['a', 'b'] }], default: 'default' },
        delegation: { backend: 'default', backends: [{ name: 'default', label: 'Default', available: true }, { name: 'model_map', label: 'Model routes', available: true }] },
        compression: { engine: 'hermes-toolbox', sameAccount: true, prepareAhead: true, enabled: true, model: null, provider: 'auto' }, cache: { ttl: 'auto' } }
      if (method.endsWith('.delegation')) { delegationSet = params.backend; return { available: true, moa: { presets: [], default: 'default' },
        delegation: { backend: params.backend, backends: [] }, compression: { engine: 'compressor', prepareAhead: true, enabled: true, provider: 'auto' }, cache: { ttl: 'auto' } } }
      if (method === 'plugin.hermes-toolbox.team') { if (params.name) teamFlags[params.name] = params.value
        return { available: true, ...teamFlags, route: { eligible: true, provider: 'openai-codex', model: 'gpt-6.2-sol',
          roles: { advise: ['astra'], research: ['terra'], implement: ['terra'], analyze: ['sol'], review: ['main'] } },
          activity: [{ role: 'advise', ok: true, model: 'gpt-6.3-astra', ms: 3100 }], summary: { model: 'gpt-6.1-terra', state: 'cheap', fast: true } } }
      if (method === 'delegation.status') return { active: [{}], max_concurrent_children: 3 }
      if (method === 'session.toolbox_status') return { protocol: 1, committed: 4, hits: 3, summary_model: 'haiku' }
      throw new Error('unknown ' + method)
    },
  },
  COMPOSER_AREAS: { actions: 'actions', underside: 'underside' },
  ToggleRow: ({ label, checked, onChange }) => React.createElement('button', { 'data-toggle': label, onClick: () => onChange(!checked) }, label + (checked ? ' [on]' : ' [off]')),
  useValue: a => a.get(),
  useI18n: () => ({ locale: 'zh-CN' }),
  Button: p => React.createElement('button', p),
  Popover: p => React.createElement('div', null, p.children), PopoverTrigger: p => p.children, PopoverContent: p => React.createElement('div', null, p.children),
}
const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'tb4-')), 'plugin.mjs')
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
await new Promise(r => setTimeout(r, 20))
assert.equal(plugin.version, '5.2.0')
assert.deepEqual(regs.map(r => r.id).sort(), ['next', 'reading', 'team'])
assert.ok(calls.some(([m]) => m === 'plugin.hermes-toolbox.settings'), 'loads settings on start')

const html = renderToStaticMarkup(React.createElement(pages[0].render))
for (const text of ['任务指引', '智能', '深度', '下一句建议 [on]', 'AI 生成建议 [off]', '不限制工具']) assert.ok(html.includes(text), 'panel shows ' + text)
const team = renderToStaticMarkup(React.createElement(regs.find(r => r.id === 'team').render))
assert.ok(team.includes('工具箱'), 'composer button renders')

// End of a turn: busy true -> false triggers a local suggestion, rendered under the composer.
state.busy.set(true); state.busy.set(false)
await new Promise(r => setTimeout(r, 500))
assert.ok(calls.some(([m]) => m === 'plugin.hermes-toolbox.predict'), 'predict after turn')
const strip = renderToStaticMarkup(React.createElement(regs.find(r => r.id === 'next').render))
assert.ok(strip.includes('跑一下测试验证'), 'suggestion strip shows the local intent: ' + strip)

// A non-empty draft suppresses prediction.
calls.length = 0; draft = 'typing'
state.busy.set(true); state.busy.set(false)
await new Promise(r => setTimeout(r, 500))
assert.ok(!calls.some(([m]) => m.endsWith('.predict')), 'no prediction over a draft')

// Mount the settings page for real (effects run) and drive the official-features block.
const { JSDOM } = req('jsdom')
const dom = new JSDOM('<!doctype html><div id=root></div>')
globalThis.window = dom.window; globalThis.document = dom.window.document
globalThis.IS_REACT_ACT_ENVIRONMENT = true
const { createRoot } = req('react-dom/client'), { act } = React
const root = createRoot(document.getElementById('root'))
draft = 'review the plan'
await act(async () => { root.render(React.createElement(pages[0].render)) })
await act(async () => { await new Promise(r => setTimeout(r, 30)) })
const text = document.body.textContent
for (const s of ['同订阅协作（本对话）', 'MoA 顾问 [off]', '智能委派 [off]', '顾问 astra', '检索 terra', '复核 主模型', '最近调用: 顾问 gpt-6.3-astra 3100ms', 'MoA 多模型', 'magpie:claude/opus', '本条用 MoA', '运行中子代理 1', '并发上限 3', '压缩模型（本对话）: gpt-6.1-terra Fast · 同订阅便宜模型', 'context.engine 仍是 hermes-toolbox', '预压缩: 开', '75.0% (3/4)', 'haiku'])
  assert.ok(text.includes(s), 'official block shows ' + s + '\n' + text)
const moaToggle = document.querySelector('[data-toggle="MoA 顾问"]')
await act(async () => { moaToggle.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true })); await new Promise(r => setTimeout(r, 10)) })
assert.equal(teamFlags.moa, true, 'MoA switch reaches the backend')
assert.ok(document.body.textContent.includes('MoA 顾问 [on]'), 'switch reflects backend state')
const button = [...document.querySelectorAll('button')].find(b => b.textContent === '本条用 MoA')
await act(async () => { button.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true })); await new Promise(r => setTimeout(r, 10)) })
assert.equal(inserted, '/moa '); assert.equal(insertMode, 'prefix')
inserted = null; draft = '/moa already'
await act(async () => { button.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true })); await new Promise(r => setTimeout(r, 10)) })
assert.equal(inserted, null, 'no double /moa')
const select = [...document.querySelectorAll('select')].find(s => [...s.options].some(o => o.value === 'model_map'))
await act(async () => { select.value = 'model_map'; select.dispatchEvent(new dom.window.Event('change', { bubbles: true })); await new Promise(r => setTimeout(r, 10)) })
assert.equal(delegationSet, 'model_map')
await act(async () => root.unmount())
disposers.forEach(f => f())
console.log('desktop.unit: OK')
