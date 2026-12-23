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
const state = { gateway: atom('open'), focusedSessionId: atom('s1'), busy: atom(false), focusedUsage: atom({cache_hit_pct: 87, compressions: 2}),
  focusedSessionOwner: atom({ connectionId: 'local', profile: 'work' }), gatewayProfile: atom('work'), connectionId: atom('local') }
const backend = { preset: 'off', neo: true, ai: false, officialNeo: false }
const team = { moa: false, delegate: false, profile: 'default', advisorBlock: null, defaults: { moa: false, delegate: false, jev: false } }
let eligible = true, failRead = false, failOfficial = false
const choices = Object.fromEntries(['advise', 'research', 'implement', 'analyze', 'review'].map(role =>
  [role, { active: false, paused: false, revision: null }]))
let staleChoice = false
let draft = '', inserted = null, insertMode = null, delegationSet = null, navigated = null, failTeam = false, resolved = true, routeKnown = true, ours = false
const role = (families, model) => ({ families, model: resolved ? model : null })
const teamReply = () => ({ available: true, ...team, activity: [{ role: 'advise', ok: true, model: 'claude-mythos-5-2', ms: 3140 }],
  backend: { session: ours ? 'subscription_team' : 'default', ours }, jevVia: 'magpie',
  route: !routeKnown ? null : { eligible, provider: 'magpie', model: 'claude-opus-5-5', resolved, reason: resolved ? null : 'Reading the model list', roles: {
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
      if (name === 'team') { if (params.name) { if (failTeam) throw new Error('down'); team[params.name] = params.value } else if (failRead) throw new Error('offline'); return teamReply() }
      if (name === 'roles') {
        if (params.role) {
          if (staleChoice) return { error: 'changed' }
          const pick = choices[params.role]
          assert.ok(params.revision === null || params.revision === pick.revision)
          pick.active = !!params.revision
          pick.paused = false
        }
        return { available: true, profile: 'work', choices: structuredClone(choices) }
      }
      if (name === 'official') return { available: !failOfficial,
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

assert.equal(plugin.version, '5.7.0')
assert.deepEqual(regs.map(r => r.id).sort(), ['next', 'reading', 'team'])
await tick()

assert.equal(calls.find(([name]) => name.endsWith('.team'))[1].preview, false, 'idle badge skips catalog requests')
// --- composer button and popover: the team roster is the whole popover
const bar = await mount('bar', regs.find(r => r.id === 'team').render)
const trigger = document.querySelector('#bar button[aria-label]')
assert.equal(trigger.getAttribute('aria-label'), '工具箱')
assert.equal(trigger.textContent, '', 'icon-only trigger')
assert.equal(document.querySelectorAll('#bar [data-dot]').length, 0, 'no dot while the team is off')
await click(document.querySelector('#bar [data-popover-open]'))
for (const s of ['本对话的团队', 'claude-opus-5-5', '单模型顾问', '顾问claude-mythos-5-2', '智能委派', '检索claude-haiku-5-5', '执行claude-sonnet-5-5',
  '分析claude-sonnet-5-5', '复核claude-opus-5-5主模型', '上次调用: 顾问 claude-mythos-5-2, 3.1 秒', '全部设置'])
  assert.ok(text('bar').includes(s), 'popover shows ' + s + '\n' + text('bar'))
for (const s of ['任务指引', '/moa', '外观', '普通子代理', '压缩', 'default 后端']) assert.ok(!text('bar').includes(s), 'popover leaves out ' + s)

// switch: answers at once, reaches the backend, lights the dot
await click(sw('bar', '单模型顾问'))
assert.equal(team.moa, true)
assert.equal(sw('bar', '单模型顾问').getAttribute('aria-checked'), 'true')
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
assert.equal(sw('bar', '单模型顾问').disabled, false)
routeKnown = true
await turn()
// settings link
await click([...document.querySelectorAll('#bar button')].find(b => b.textContent === '全部设置'))
assert.equal(navigated, '/settings/plugins/hermes-toolbox/settings')

// --- settings page
draft = 'review the plan'
const page = await mount('page', pages[0].render)
await tick(40)
for (const s of ['本对话的团队', '新安装时，顾问和委派默认关闭', '下一句建议 [on]', '任务指引', '不加任何指引',
  'Hermes 自带的功能', 'default：由 openrouter:claude-opus-4.8 作答，2 个参考模型', '委派后端', '运行中 1 个，最多同时 3 个',
  'context.engine 还写着 hermes-toolbox', '预压缩配置开', '压缩模型Hermes 默认', '会话缓存命中率87%', '本次运行已压缩2', '角色模型 · work', '外观', 'Hermes Toolbox 5.7.0'])
  assert.ok(text('page').includes(s), 'settings page shows ' + s + '\n' + text('page'))
// Jev key: the route line and a link to the host's masked secret form
assert.ok(text('page').includes('Jev：经本机 Magpie（jev-preview）'), text('page'))
await click([...document.querySelectorAll('#page button')].find(b => b.textContent === '填写 Jev API key…'))
assert.equal(navigated, '/settings?tab=plugins&agent=hermes-toolbox&agentProfile=work&connection=local')
assert.ok(!text('bar').includes('填写 Jev API key'), 'popover stays compact')

const pageButton = title => [...document.querySelectorAll('#page button')].find(b => b.textContent === title)
const usageCalls = calls.length
await act(async () => state.focusedUsage.set({cache_hit_pct: 0, compressions: 0}))
assert.ok(text('page').includes('会话缓存命中率0%'))
assert.ok(text('page').includes('本次运行已压缩0'))
await act(async () => state.focusedUsage.set(null))
assert.ok(text('page').includes('会话缓存命中率未上报'))
assert.equal(calls.length, usageCalls, 'cache display uses the host atom without a polling API')
for (const [label, params] of [['配置 MoA', 'model&page=moa'], ['委派设置', 'model&page=delegation'],
                               ['上下文设置', 'memory&page=context'], ['选择压缩模型', 'model&aux=compression']]) {
  await click(pageButton(label))
  assert.equal(navigated, '/settings?tab=config:' + params + '&agentProfile=work&connection=local')
}

// The profile picker is usable before the first turn. Changing an auxiliary slot alone does not opt in.
const button = label => [...document.querySelectorAll('#page button')].find(b => b.getAttribute('aria-label') === label)
const refreshRoles = async () => click(button('刷新角色模型'))
for (const [role, name] of Object.entries({ advise: '顾问', research: '检索', implement: '执行', analyze: '分析', review: '复核' })) {
  await click(button(name + ' · 选择模型'))
  assert.equal(navigated, '/settings?tab=config:model&aux=toolbox_' + role + '&agentProfile=work&connection=local')
}
choices.advise = { provider: 'ollama', model: 'qwen3:8b', revision: 'r1', active: false }
await refreshRoles()
assert.ok(text('page').includes('ollama · qwen3:8b'))
assert.ok(text('page').includes('可能重试主模型'))
assert.ok(!choices.advise.active)
await click(button('顾问 · 使用所选'))
assert.ok(choices.advise.active)
assert.ok(button('顾问 · 恢复自动'))
assert.ok(!calls.some(([name, params]) => name.endsWith('.roles') && ('provider' in params || 'model' in params)))
choices.advise = { provider: 'anthropic', model: 'claude-sonnet-5-5', revision: 'r2', paused: true, active: false }
await refreshRoles()
assert.ok(text('page').includes('已暂停'))
staleChoice = true
await click(button('顾问 · 使用所选'))
assert.ok(text('page').includes('选择已变化'))
staleChoice = false
assert.equal(button('顾问 · 使用所选'), undefined)
await refreshRoles()
await click(button('顾问 · 恢复自动'))
assert.equal(choices.advise.paused, false)
assert.equal(choices.advise.active, false)
assert.equal(choices.advise.model, 'claude-sonnet-5-5', 'reset leaves Hermes assignments alone')

// Preferences can survive uninstall. Never treat a saved switch as a live permission.
const checkButton = () => [...document.querySelectorAll('#bar button')].find(b => b.textContent === '重新检查')
team.advisorBlock = 'both'
team.profile = 'work'
await turn()
for (const where of ['bar', 'page']) {
  assert.ok(text(where).includes('选择模型和服务商'), text(where))
  assert.equal(document.querySelector('#' + where + ' code').textContent, 'hermes -p work plugins enable hermes-toolbox')
  assert.equal(sw(where, '智能委派').disabled, false)
}
assert.equal(sw('page', '单模型顾问: 此智能体默认开启').disabled, true)
assert.equal(document.querySelectorAll('#bar [data-dot]').length, 0)
assert.equal(sw('bar', '单模型顾问').disabled, false, 'can still turn the preference off')
await click(sw('bar', '单模型顾问'))
assert.equal(team.moa, false)
assert.equal(sw('bar', '单模型顾问').disabled, true)
failRead = true
await click(checkButton())
assert.ok(text('bar').includes('检查失败'))
failRead = false
team.profile = 'default'
team.advisorBlock = 'provider'
await click(checkButton())
assert.ok(text('page').includes('指定 Codex 服务商'))
assert.equal(document.querySelector('#bar code').textContent, 'hermes -p default plugins enable hermes-toolbox')
team.profile = 'bad && echo foo'
team.advisorBlock = 'model'
await click(checkButton())
assert.ok(text('bar').includes('选择模型'))
assert.ok(!text('bar').includes('echo foo'))
assert.equal(document.querySelector('#bar code'), null, 'do not accidentally enable a different profile')
team.advisorBlock = 'check'
await click(checkButton())
assert.ok(text('bar').includes('无法读取'))
assert.equal(document.querySelector('#bar code'), null)
team.advisorBlock = null
const n = calls.length
await click(checkButton())
assert.deepEqual(calls.slice(n), [['plugin.hermes-toolbox.team', { session_id: 's1', preview: true }]], 'only refreshes status')
assert.equal(checkButton(), undefined)
assert.equal(sw('bar', '单模型顾问').disabled, false)
await click(sw('bar', '单模型顾问'))
eligible = false
team.advisorBlock = 'model'
await turn()
assert.ok(text('bar').includes('当前模型不支持自动分工'))
assert.equal(checkButton(), undefined, 'a grant cannot make an unsupported route work')
assert.equal(document.querySelectorAll('#bar [data-dot]').length, 0)
eligible = true
team.advisorBlock = null
team.profile = 'default'
await turn()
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
assert.ok(moaOnce(), 'the host resolves defaults, even when the settings snapshot contains no preset')
failOfficial = true
await act(async () => state.busy.set(true))
await tick(15)
assert.ok(text('page').includes('无法读取 Hermes 设置'))
assert.ok(!text('page').includes('缓存策略'))
failOfficial = false
await click(pageButton('重新读取 Hermes 设置'))
assert.ok(text('page').includes('缓存策略'))
await act(async () => state.busy.set(false))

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

// Two draft owners can have the same profile name, the same model, and no session id.
const host = globalThis.__sdk.host
const savedRoutes = [], perSource = new Map()
let pendingRead
host.profileRoutes = async connectionId => ['a', 'b'].map(source => ({
  connectionId: source, profile: 'writer', targetProfile: source + '-backend', mode: 'remote' }))
host.requestProfile = async (route, method, params) => {
  assert.equal(params.profile, route.targetProfile)
  if (!method.endsWith('.roles')) return host.request(method, params)
  assert.equal(params.session_id, '')
  if (params.role) {
    assert.equal(params.expectedProfile, route.targetProfile)
    savedRoutes.push([route.connectionId, params.revision])
    perSource.set(route.connectionId, !!params.revision)
  } else if (pendingRead) await pendingRead
  const assigned = { provider: 'ollama', model: 'draft-model', revision: 'same', active: !!perSource.get(route.connectionId) }
  return { available: true, profile: route.targetProfile, choices: { advise: assigned } }
}
const focusDraft = async source => {
  await act(async () => {
    state.focusedSessionId.set(null)
    state.focusedSessionOwner.set(source ? { profile: 'writer', connectionId: source } : null)
  })
  await tick(40)
}
await focusDraft('a')
await click(button('顾问 · 选择模型'))
assert.ok(navigated.includes('&agentProfile=writer&connection=a'), navigated)
await click(button('顾问 · 使用所选'))
assert.ok(button('顾问 · 恢复自动'))
let unblock
pendingRead = new Promise(resolve => { unblock = resolve })
await refreshRoles()
pendingRead = null
await focusDraft('b')
await act(async () => { unblock() })
assert.ok(!button('顾问 · 恢复自动'), 'late response cannot replace the new draft')
await click(button('顾问 · 使用所选'))
await click(button('顾问 · 恢复自动'))
await focusDraft('a')
assert.ok(button('顾问 · 恢复自动'))
assert.deepEqual(savedRoutes, [['a', 'same'], ['b', 'same'], ['b', null]])
const beforeUnknown = calls.length
await focusDraft(null)
assert.ok(!button('顾问 · 恢复自动'))
assert.equal(calls.length, beforeUnknown, 'unresolved owner never falls back to the window gateway')
for (const r of [bar, page, strip]) await act(async () => r.unmount())
disposers.forEach(f => f())
console.log('desktop.unit: OK')
