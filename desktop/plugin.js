import * as sdk from '@hermes/plugin-sdk'
import { createElement as h, useEffect, useRef, useState } from 'react'
const { host, COMPOSER_AREAS, ToggleRow, Switch, SegmentedControl, StatusDot, useValue, useI18n, Button, Popover, PopoverTrigger, PopoverContent } = sdk

const id = 'hermes-toolbox'
const version = '5.6.1'
const locales = ['en', 'zh', 'zh-hant']
const L = {
  title: ['Toolbox', '工具箱', '工具箱'], titleOn: [' (team on)', '（团队已开）', '（團隊已開）'],
  // team
  team: ['Team for this chat', '本对话的团队', '本對話的團隊'],
  teamHelp: ['Models from your own subscription that the main model may call. Nothing is added to the chat while both are off, and no other account or paid API is ever used.',
    '主模型可以调用的同订阅模型。两个开关都关着时不往对话加任何内容；不换账号，不走付费 API。',
    '主模型可以呼叫的同訂閱模型。兩個開關都關著時不往對話加任何內容；不換帳號，不走付費 API。'],
  moa: ['Advisor', 'MoA 顾问', 'MoA 顧問'],
  moaHelp: ['A second opinion from the tier above when the main model is stuck.', '主模型卡住时，向上一级模型要第二意见。', '主模型卡住時，向上一級模型要第二意見。'],
  delegate: ['Delegation', '智能委派', '智慧委派'],
  byDefault: ['On by default for this agent', '此智能体默认开启', '此智慧體預設開啟'],
  byDefaultHelp: ['Applies to chats that never set their own switch, including group chats and Kanban workers. Those two need a Hermes restart to get the tool.',
    '用于没有单独设置过开关的对话，包括群聊和看板任务。群聊和看板要重启 Hermes 后才有这个工具。',
    '用於沒有單獨設定過開關的對話，包括群聊和看板任務。群聊和看板要重新啟動 Hermes 後才有這個工具。'],
  delegateHelp: ['Subtasks the main model marks with a team role go to cheaper models of the same subscription; review stays on the main model.',
    '主模型标了团队角色的子任务交给同订阅更便宜的模型，复核仍用主模型。', '主模型標了團隊角色的子任務交給同訂閱更便宜的模型，複核仍用主模型。'],
  needBackend: ['This chat\'s subagents use the {name} backend, so team roles are not offered here. Switch to Subscription team; it applies to new chats and plain subagents keep the default route.',
    '本对话的子代理用的是 {name} 后端，所以这里没有团队角色。切到「Subscription team」后对新对话生效，不带角色的子代理仍走默认路线。',
    '本對話的子代理用的是 {name} 後端，所以這裡沒有團隊角色。切到「Subscription team」後對新對話生效，不帶角色的子代理仍走預設路線。'],
  useBackend: ['Use Subscription team for new chats', '新对话改用 Subscription team', '新對話改用 Subscription team'],
  noRoute: ['Send a message in this chat to see its team.', '在这个对话发一条消息后显示团队。', '在這個對話發一則訊息後顯示團隊。'],
  routed: ['route chosen', '已选路线', '已選路線'],
  backendSet: ['Subscription team is set. New chats get team roles; this chat keeps its current tools.', '已切到 Subscription team。新对话才有团队角色，本对话的工具不变。', '已切到 Subscription team。新對話才有團隊角色，本對話的工具不變。'],
  jev: ['Jev gate', 'Jev 辅助门控', 'Jev 輔助門控'],
  jevHelp: ['Optional fast Jev check suggesting when to call the advisor or delegation. With a Jev API key it calls TypeSafe directly; without one it goes through the local Magpie gateway.', '可选：用 Jev 快速判断是否建议调用顾问或委派。填了 Jev API key 就直连 TypeSafe，没填就经本机 Magpie。', '可選：用 Jev 快速判斷是否建議呼叫顧問或委派。填了 Jev API key 就直連 TypeSafe，沒填就經本機 Magpie。'],
  jevTypesafe: ['Jev: TypeSafe direct (jev-preview)', 'Jev：直连 TypeSafe（jev-preview）', 'Jev：直連 TypeSafe（jev-preview）'],
  jevMagpie: ['Jev: local Magpie (jev-preview)', 'Jev：经本机 Magpie（jev-preview）', 'Jev：經本機 Magpie（jev-preview）'],
  jevKey: ['Jev API key…', '填写 Jev API key…', '填寫 Jev API key…'],
  r_advise: ['Advise', '顾问', '顧問'], r_research: ['Research', '检索', '檢索'], r_implement: ['Implement', '执行', '執行'],
  r_analyze: ['Analyze', '分析', '分析'], r_review: ['Review', '复核', '複核'],
  main: ['main model', '主模型', '主模型'], noModel: ['not in this subscription', '此订阅没有', '此訂閱沒有'],
  noList: ['Model list: {reason}', '模型目录：{reason}', '模型目錄：{reason}'],
  notEligible: ['This model is not on a subscription route, so there is no team. Use direct Codex or Claude, or Magpie codex/, claude/, agy-cli/, Athena or Themis.',
    '当前模型不走订阅路由，没有可用团队。请用直连 Codex、Claude，或 Magpie 的 codex/、claude/、agy-cli/、Athena、Themis。',
    '目前模型不走訂閱路由，沒有可用團隊。請用直連 Codex、Claude，或 Magpie 的 codex/、claude/、agy-cli/、Athena、Themis。'],
  noChat: ['Open a chat to set its team.', '打开一个对话后在这里设置它的团队。', '開啟一個對話後在這裡設定它的團隊。'],
  last: ['Last call', '上次调用', '上次呼叫'], failed: ['failed', '失败', '失敗'], sec: ['s', '秒', '秒'],
  saveFailed: ['Could not save. Try again.', '没保存上，请再试一次。', '沒儲存上，請再試一次。'],
  allSettings: ['All settings', '全部设置', '全部設定'],
  // next prompt
  neo: ['Next-prompt suggestion', '下一句建议', '下一句建議'],
  neoHelp: ['After a reply, offer one follow-up under the input. Click to insert it; it is never sent for you.',
    '回复结束后在输入框下方给一句后续建议，点击填入，不会替你发送。', '回覆結束後在輸入框下方給一句後續建議，點擊填入，不會替你送出。'],
  neoOfficial: ['Hermes already suggests the next prompt as ghost text, so Toolbox stays quiet. To use Toolbox suggestions, set display.prompt_suggestions to false.',
    'Hermes 自带的下一句建议（输入框灰字）已开启，Toolbox 不再重复给。想用 Toolbox 的，把 display.prompt_suggestions 设为 false。',
    'Hermes 內建的下一句建議（輸入框灰字）已開啟，Toolbox 不再重複給。想用 Toolbox 的，把 display.prompt_suggestions 設為 false。'],
  ai: ['Write suggestions with AI', '用 AI 写建议', '用 AI 寫建議'],
  aiHelp: ['Uses the auxiliary model "Toolbox · Next prompt" and its quota. Off uses local rules.',
    '使用辅助模型「Toolbox · Next prompt」，会消耗它的额度；关闭时用本地规则。', '使用輔助模型「Toolbox · Next prompt」，會消耗它的額度；關閉時用本機規則。'],
  failure: ['How do I reproduce this failure?', '怎么复现这个错误？', '怎麼重現這個錯誤？'],
  verify: ['Run the tests to verify it', '跑一下测试验证', '跑一下測試驗證'],
  restart: ['Restarted. Check it works now', '已重启，确认一下是否生效', '已重啟，確認一下是否生效'],
  commit: ['Commit the changes', '提交这些改动', '提交這些改動'],
  compare: ['Which option fits best? Go with it', '哪个方案最合适？直接按它做', '哪個方案最合適？直接按它做'],
  dismiss: ['Dismiss suggestion', '忽略这条建议', '略過這條建議'],
  // guidance
  preset: ['Task guidance', '任务指引', '任務指引'],
  off: ['Off', '关闭', '關閉'], smart: ['Smart', '智能', '智慧'], deep: ['Deep', '深度', '深度'],
  offHelp: ['Nothing is added. The model works on its own.', '不加任何指引，模型自行处理。', '不加任何指引，模型自行處理。'],
  smartHelp: ['One line of method for debugging, code changes, risky operations and large tasks. It never limits tools, permissions or answer length.',
    '调试、改代码、高风险操作、大任务时附一句做法提示；不限制工具、权限或回答长度。', '除錯、改程式、高風險操作、大任務時附一句做法提示；不限制工具、權限或回答長度。'],
  deepHelp: ['Smart, and asks the model to check its key assumption before concluding.', '在智能基础上，要求结论前核对关键假设。', '在智慧基礎上，要求結論前核對關鍵假設。'],
  lastTurn: ['Last turn', '上一轮', '上一輪'], none: ['no guidance added', '未加指引', '未加指引'],
  k_debug: ['debugging', '调试', '除錯'], k_code: ['code change', '改代码', '改程式'], k_risk: ['risky operation', '高风险', '高風險'], k_large: ['large task', '大任务', '大任務'],
  n_retry: ['suggested a new approach after 2 failures', '连续失败后提醒过换思路', '連續失敗後提醒過換思路'],
  n_stuck: ['asked for a summary after 4 failures', '多次失败后提醒过总结', '多次失敗後提醒過總結'],
  n_edit: ['reminded to test after the edit', '提醒过改后验证', '提醒過改後驗證'],
  n_tested: ['tests ran after the edit', '改后已跑测试', '改後已跑測試'],
  // Hermes built-ins
  official: ['Built into Hermes', 'Hermes 自带的功能', 'Hermes 內建的功能'],
  officialHelp: ['Separate from the team above. Shown here so both are in one place.', '和上面的团队无关，放在这里方便一起看。', '和上面的團隊無關，放在這裡方便一起看。'],
  slashMoa: ['/moa preset', '/moa 预设', '/moa 預設'],
  slashMoaLine: ['{name}: {agg} answers, with {n} reference models', '{name}：由 {agg} 作答，{n} 个参考模型', '{name}：由 {agg} 作答，{n} 個參考模型'],
  slashMoaHelp: ['For one turn the preset answers instead of your model, then your model is restored.', '只管一轮：这一轮改由预设里的模型作答，结束后切回你的模型。', '只管一輪：這一輪改由預設裡的模型作答，結束後切回你的模型。'],
  slashMoaNone: ['No preset yet. Add one in Settings, Model, Mixture of Agents.', '还没有预设。到 设置 → 模型 → Mixture of Agents 添加。', '還沒有預設。到 設定 → 模型 → Mixture of Agents 新增。'],
  moaOnce: ['Put /moa in the draft', '在草稿前加 /moa', '在草稿前加 /moa'],
  backend: ['Model for plain subagents', '普通子代理用的模型', '一般子代理用的模型'],
  backendHelp: ['Only for subagents the main model starts itself with delegate_task. Applies to new chats, so this chat keeps its prompt cache.',
    '只影响主模型直接用 delegate_task 开的子代理。新对话生效，当前对话的提示缓存不受影响。', '只影響主模型直接用 delegate_task 開的子代理。新對話生效，目前對話的提示快取不受影響。'],
  running: ['{n} running, up to {max} at once', '运行中 {n} 个，最多同时 {max} 个', '執行中 {n} 個，最多同時 {max} 個'],
  cache: ['Compression and cache', '压缩与缓存', '壓縮與快取'],
  prepare: ['Summary prepared ahead', '预压缩', '預壓縮'], on: ['on', '开', '開'], offWord: ['off', '关', '關'],
  compModel: ['Compression model', '压缩模型', '壓縮模型'], compAuto: ['Hermes default (set it under Settings, Models, Auxiliary)', 'Hermes 默认（在 设置 → 模型 → 辅助模型 里指定）', 'Hermes 預設（在 設定 → 模型 → 輔助模型 裡指定）'],
  ttl: ['Prompt cache lifetime', '提示缓存时长', '提示快取時長'],
  staleEngine: ['context.engine still says hermes-toolbox. Toolbox no longer ships an engine; set it to compressor.',
    'context.engine 还写着 hermes-toolbox。Toolbox 已不提供引擎，请改成 compressor。', 'context.engine 還寫著 hermes-toolbox。Toolbox 已不提供引擎，請改成 compressor。'],
  // appearance
  look: ['Appearance', '外观', '外觀'], width: ['Reading width', '阅读宽度', '閱讀寬度'], auto: ['Auto', '自动', '自動'],
  language: ['Language', '语言', '語言'],
  error: ['Toolbox is not answering. Restart Hermes if you just updated it.', 'Toolbox 没有响应。刚更新过的话请重启 Hermes。', 'Toolbox 沒有回應。剛更新過的話請重新啟動 Hermes。'],
  retry: ['Try again', '重试', '重試'],
}
// One spacing scale (4 / 8 / 12 / 24) and two text sizes; colours come from the host theme only.
const stack = gap => ({ display: 'grid', gap, minWidth: 0 })
const quiet = { color: 'var(--ui-text-secondary)', fontSize: 12, lineHeight: 1.5 }
const heading = { fontSize: 13, fontWeight: 600, lineHeight: 1.4 }
const field = { background: 'var(--ui-bg-elevated)', color: 'inherit', border: '1px solid var(--ui-stroke-secondary)', borderRadius: 8, padding: '6px 10px', font: 'inherit' }
const call = (method, params = {}) => host.request(`plugin.${id}.${method}`, { session_id: host.state.focusedSessionId.get() || '', ...params }, method === 'predict' ? 20000 : 8000)
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, k) => values[k] ?? '')

export default { id, name: 'Hermes Toolbox', version, register(ctx) {
  let state = { cfg: null, error: false, proposal: null, team: null, teamError: false }, disposed = false
  const listeners = new Set()
  let language = ctx.storage.get('language', 'auto')
  const widths = ['640', '768', '960']
  let width = widths.includes(ctx.storage.get('readingWidth', 'default')) ? ctx.storage.get('readingWidth') : 'default'
  const update = patch => { state = { ...state, ...patch }; listeners.forEach(fn => fn(state)) }
  function useBox() {
    const [value, set] = useState(state)
    useEffect(() => { listeners.add(set); set(state); return () => listeners.delete(set) }, [])
    const { locale } = useI18n()
    const lang = language === 'auto' ? (/^zh[-_](?:hant|tw|hk|mo)/i.test(locale || '') ? 'zh-hant' : (locale || '').startsWith('zh') ? 'zh' : locale) : language
    const i = Math.max(0, locales.indexOf(lang))
    return [value, k => L[k]?.[i] || k]
  }
  async function load() {
    if (host.state.gateway.get() !== 'open') return
    try { const cfg = await call('settings'); if (!disposed) update({ cfg: cfg?.available ? cfg : null, error: !cfg?.available }) }
    catch { if (!disposed) update({ error: true }) }
  }
  async function save(name, value) {
    try {
      const cfg = await call('settings', { name, value })
      if (!disposed) update({ cfg: cfg?.available ? cfg : state.cfg, error: !!cfg?.error || !cfg?.available, ...(name === 'neo' && !value ? { proposal: null } : {}) })
    } catch { update({ error: true }) }
  }
  // The team of the focused chat. Old data stays on screen while a refresh is in flight.
  async function loadTeam() {
    const sid = host.state.focusedSessionId.get()
    if (!sid || host.state.gateway.get() !== 'open') return
    try {
      const r = await call('team')
      if (!disposed && host.state.focusedSessionId.get() === sid && r?.available) update({ team: { sid, ...r }, teamError: false })
    } catch {}
  }
  async function flip(name, value, scope = 'chat') {
    const before = state.team
    if (!before) return
    const next = scope === 'profile' ? { defaults: { ...before.defaults, [name]: value } } : { [name]: value }
    update({ team: { ...before, ...next }, teamError: false })  // answer the tap at once, then confirm
    const mine = () => state.team?.sid === before.sid
    try {
      const r = await call('team', scope === 'profile' ? { name, value, scope } : { name, value })
      if (!r?.available || r.error) throw new Error('refused')
      if (mine()) update({ team: { sid: before.sid, ...r } })
    } catch { if (mine()) update({ team: before, teamError: true }) }
  }

  // ---------------------------------------------------------------- team
  function Roster({ t, explain = false }) {
    const [{ team, teamError }] = useBox()
    const sid = useValue(host.state.focusedSessionId)
    const [switched, setSwitched] = useState(false)
    const data = team?.sid === sid ? team : null
    if (!sid) return h('p', { style: { ...quiet, margin: 0 } }, t('noChat'))
    if (!data) return null
    // No route until this chat's first turn: the switches still work, the roster waits for the route.
    const route = data.route, ok = route ? !!route.eligible : true, roles = route?.eligible ? route.roles : {}
    const who = role => {
      const r = roles[role]
      if (!r) return '—'
      if (r.model) return r.model
      const families = Array.isArray(r) ? r : r.families || []  // a 5.2 backend still running sends a plain list
      return route.resolved ? t('noModel') : families.map(f => f === 'main' ? t('main') : f).join(' / ')
    }
    const line = (role, on, value, note) => h('div', { key: role, role: 'listitem', style: { display: 'grid', gridTemplateColumns: '4.5em minmax(0,1fr)', columnGap: 12, alignItems: 'baseline', opacity: on ? 1 : .45, fontSize: 13, lineHeight: 1.7 } },
      h('span', { style: { color: 'var(--ui-text-secondary)' } }, t('r_' + role)),
      h('span', { style: { minWidth: 0, overflowWrap: 'anywhere' } }, value, note && h('span', { style: { ...quiet, marginInlineStart: 8 } }, note)))
    const toggle = (name, label, help) => h('div', { style: stack(2) },
      h('label', { style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, ...heading } }, label,
        h(Switch, { size: 'xs', checked: !!data[name], disabled: !ok, 'aria-label': label, onCheckedChange: v => flip(name, v) })),
      explain && h('span', { style: quiet }, help),
      explain && data.defaults && h('label', { style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, ...quiet } }, t('byDefault'),
        h(Switch, { size: 'xs', checked: !!data.defaults[name], 'aria-label': `${label}: ${t('byDefault')}`, onCheckedChange: v => flip(name, v, 'profile') })))
    const last = data.activity?.at(-1), backend = data.backend
    const switchBackend = async () => {
      const r = await call('delegation', { backend: 'subscription_team' }).catch(() => null)
      if (!r || r.error) update({ teamError: true }); else setSwitched(true)
    }
    const when = row => row.routed ? t('routed') : `${(row.ms / 1000).toFixed(1)} ${t('sec')}`
    return h('div', { style: stack(12) },
      h('div', { style: { display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12 } },
        h('strong', { style: { fontSize: 14, fontWeight: 600 } }, t('team')), route?.model && h('span', { style: { ...quiet, overflowWrap: 'anywhere', textAlign: 'end' } }, route.model)),
      explain && h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, t('teamHelp')),
      !ok && route && h('p', { role: 'status', style: { ...quiet, margin: 0 } }, t('notEligible')),
      !route && h('p', { role: 'status', style: { ...quiet, margin: 0 } }, t('noRoute')),
      route?.eligible && !route.resolved && route.reason && h('p', { role: 'status', style: { ...quiet, margin: 0 } }, fill(t('noList'), { reason: route.reason })),
      ok && h('div', { style: stack(4) }, toggle('moa', t('moa'), t('moaHelp')),
        route?.eligible && h('div', { role: 'list' }, line('advise', data.moa, who('advise')))),
      ok && h('div', { style: stack(4) }, toggle('delegate', t('delegate'), t('delegateHelp')),
        route?.eligible && h('div', { role: 'list' }, ['research', 'implement', 'analyze'].map(r => line(r, data.delegate, who(r))),
          line('review', data.delegate, who('review'), roles.review?.model === route.model ? t('main') : '')),
        data.delegate && backend && !backend.ours && (switched
          ? h('p', { role: 'status', style: { ...quiet, margin: 0, maxWidth: '65ch' } }, t('backendSet'))
          : h('div', { style: stack(8) },
            h('p', { role: 'status', style: { ...quiet, margin: 0, maxWidth: '65ch' } }, fill(t('needBackend'), { name: backend.session })),
            h(Button, { size: 'sm', variant: 'outline', type: 'button', onClick: switchBackend, style: { justifySelf: 'start' } }, t('useBackend'))))),
      ok && toggle('jev', t('jev'), t('jevHelp')),
      ok && explain && data.jevVia && h('div', { style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 } },
        h('span', { role: 'status', style: quiet }, t(data.jevVia === 'typesafe' ? 'jevTypesafe' : 'jevMagpie')),
        h(Button, { size: 'sm', variant: 'outline', type: 'button', onClick: () => host.navigate(`/settings?tab=plugins&agent=${id}`) }, t('jevKey'))),
      last && h('p', { role: 'status', style: { ...quiet, margin: 0 } }, `${t('last')}: ${t('r_' + last.role)} ` +
        (last.ok ? (last.model ? last.model + ', ' : '') : `${t('failed')}${last.reason ? ' (' + last.reason + ')' : ''}, `) + when(last)),
      explain && data.defaults && h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, t('byDefaultHelp')),
      teamError && h('p', { role: 'alert', style: { ...quiet, margin: 0 } }, t('saveFailed')))
  }
  function Team() {
    const [{ team }, t] = useBox()
    const [open, setOpen] = useState(false)
    const sid = useValue(host.state.focusedSessionId)
    if (!sid) return null
    const on = team?.sid === sid && (team.moa || team.delegate)
    const label = t('title') + (on ? t('titleOn') : '')
    const settings = () => { setOpen(false); if (typeof sdk.pluginSettingsHref === 'function') host.navigate(sdk.pluginSettingsHref(id, 'settings')) }
    return h(Popover, { open, onOpenChange: o => { setOpen(o); if (o) loadTeam() } },
      h(PopoverTrigger, { asChild: true }, h(Button, { size: 'sm', variant: 'ghost', type: 'button', 'aria-label': label, title: label,
        style: { position: 'relative', width: 32, height: 32, padding: 0, borderRadius: 8, flexShrink: 0, background: open ? 'var(--ui-bg-secondary)' : undefined } },
        h('svg', { 'aria-hidden': true, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', style: { width: 18, height: 18 } },
          h('rect', { x: 2, y: 7, width: 20, height: 14, rx: 2.5 }), h('path', { d: 'M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M2 13h5m3 0h4m3 0h5M8.5 11.5v3m7-3v3' })),
        on && h(StatusDot, { tone: 'good', 'aria-hidden': true, style: { position: 'absolute', top: 5, right: 5, width: 6, height: 6, borderRadius: 3 } }))),
      h(PopoverContent, { side: 'top', style: { width: 'min(340px,90vw)', padding: 16, maxHeight: '70vh', overflowY: 'auto' } },
        h('div', { style: stack(12) }, h(Roster, { t }),
          h(Button, { size: 'sm', variant: 'ghost', type: 'button', onClick: settings, style: { justifySelf: 'start', marginInlineStart: -8 } }, t('allSettings')))))
  }

  // ---------------------------------------------------------------- settings page
  function Guidance({ t }) {
    const [{ cfg }] = useBox()
    const [last, setLast] = useState(null)
    const busy = useValue(host.state.busy), sid = useValue(host.state.focusedSessionId)
    useEffect(() => { let live = true; if (sid && cfg?.preset !== 'off') call('status').then(r => live && setLast(r)).catch(() => {}); return () => { live = false } }, [sid, busy, cfg?.preset])
    const seen = cfg.preset !== 'off' && last && [...(last.kinds || []).map(k => t('k_' + k)), ...(last.nudges || []).map(k => t('n_' + k))]
    return h('div', { style: stack(8) },
      h(SegmentedControl, { options: ['off', 'smart', 'deep'].map(k => ({ id: k, label: t(k) })), value: cfg.preset, onChange: v => save('preset', v) }),
      h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, t(cfg.preset + 'Help')),
      seen && h('p', { role: 'status', style: { ...quiet, margin: 0 } }, `${t('lastTurn')}: ${seen.length ? seen.join(', ') : t('none')}`))
  }
  function Official({ t }) {
    const sid = useValue(host.state.focusedSessionId), busy = useValue(host.state.busy)
    const [info, setInfo] = useState(null), [live, setLive] = useState(null), [failed, setFailed] = useState(false)
    useEffect(() => { let on = true
      call('official').then(r => on && setInfo(r?.available ? r : null)).catch(() => {})
      host.request('delegation.status', {}, 4000).then(r => on && setLive(r)).catch(() => {})
      return () => { on = false } }, [sid, busy])
    if (!info) return null
    const preset = info.moa.presets.find(p => p.name === info.moa.default && p.enabled) || info.moa.presets.find(p => p.enabled)
    async function moaOnce() {
      try { if (!/^\/moa\b/.test(await host.composer.getDraft(sid) || '')) await host.composer.insertText(sid, '/moa ', { mode: 'prefix' }) }
      catch { setFailed(true) }
    }
    async function choose(name) {
      const r = await call('delegation', { backend: name }).catch(() => null)
      if (r?.moa) setInfo(r)
      setFailed(!r || !!r.error)
    }
    const c = info.compression
    const fact = (k, v) => h('div', { key: k, style: { display: 'grid', gridTemplateColumns: 'minmax(0,14em) minmax(0,1fr)', columnGap: 12, fontSize: 13, lineHeight: 1.7 } },
      h('span', { style: { color: 'var(--ui-text-secondary)' } }, t(k)), h('span', { style: { overflowWrap: 'anywhere' } }, v))
    return h('div', { style: stack(24) },
      h('div', { style: stack(8) }, h('span', { style: heading }, t('slashMoa')),
        h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, preset ? fill(t('slashMoaLine'), { name: preset.name, agg: preset.aggregator || '—', n: preset.references.length }) + ' ' + t('slashMoaHelp') : t('slashMoaNone')),
        preset && sid && h(Button, { size: 'sm', variant: 'outline', type: 'button', disabled: busy, onClick: moaOnce, style: { justifySelf: 'start' } }, t('moaOnce'))),
      h('div', { style: stack(8) }, h('label', { htmlFor: 'toolbox-backend', style: heading }, t('backend')),
        h('select', { id: 'toolbox-backend', style: { ...field, justifySelf: 'start' }, value: info.delegation.backend, onChange: e => choose(e.target.value) },
          info.delegation.backends.map(b => h('option', { key: b.name, value: b.name, disabled: !b.available }, b.label || b.name))),
        h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, t('backendHelp') + (live ? ' ' + fill(t('running'), { n: (live.active || []).length, max: live.max_concurrent_children ?? '—' }) : ''))),
      h('div', { style: stack(4) }, h('span', { style: heading }, t('cache')),
        c.engine === 'hermes-toolbox' && h('p', { role: 'alert', style: { ...quiet, margin: 0 } }, t('staleEngine')),
        fact('prepare', c.enabled && c.prepareAhead ? t('on') : t('offWord')),
        fact('compModel', c.model || t('compAuto')),
        fact('ttl', info.cache.ttl)),
      failed && h('p', { role: 'alert', style: { ...quiet, margin: 0 } }, t('saveFailed')))
  }
  function Reading() {
    useBox()
    const size = widths.includes(width) ? `:root{--portal-column-conversation:${width}px!important;--composer-width:${width}px!important}` : ''
    return size ? h('style', null, size) : null
  }
  function Panel() {
    const [{ cfg, error }, t] = useBox()
    const sid = useValue(host.state.focusedSessionId)
    useEffect(() => { load(); loadTeam() }, [sid])
    if (!cfg) return h('div', { style: stack(8) }, error && h('p', { role: 'alert', style: { ...quiet, margin: 0 } }, t('error')),
      error && h(Button, { size: 'sm', variant: 'outline', type: 'button', onClick: load, style: { justifySelf: 'start' } }, t('retry')))
    const section = (title, help, ...children) => h('section', { style: stack(12) },
      h('div', { style: stack(4) }, h('h3', { style: { fontSize: 15, fontWeight: 600, margin: 0 } }, title), help && h('p', { style: { ...quiet, margin: 0, maxWidth: '65ch' } }, help)), ...children)
    const pick = (label, value, onChange, options) => h('label', { style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, fontSize: 13 } }, label,
      h('select', { style: field, value, onChange: e => onChange(e.target.value) }, options.map(([v, text]) => h('option', { key: v, value: v }, text))))
    return h('div', { style: stack(24) }, h(Reading),
      h('section', null, h(Roster, { t, explain: true })),
      section(t('neo'), cfg.officialNeo ? t('neoOfficial') : null,
        !cfg.officialNeo && h(ToggleRow, { wide: true, label: t('neo'), description: t('neoHelp'), checked: cfg.neo, onChange: v => save('neo', v) }),
        !cfg.officialNeo && cfg.neo && h(ToggleRow, { wide: true, label: t('ai'), description: t('aiHelp'), checked: cfg.ai, onChange: v => save('ai', v) })),
      section(t('preset'), null, h(Guidance, { t })),
      section(t('official'), t('officialHelp'), h(Official, { t })),
      section(t('look'), null,
        pick(t('width'), width, v => { width = v; ctx.storage.set('readingWidth', v); update({}) }, [['default', t('auto')], ...widths.map(v => [v, v + ' px'])]),
        pick(t('language'), language, v => { language = v; ctx.storage.set('language', v); update({}) }, [['auto', t('auto')], ['en', 'English'], ['zh', '简体中文'], ['zh-hant', '繁體中文']])),
      error && h('p', { role: 'alert', style: { ...quiet, margin: 0 } }, t('error')),
      h('p', { style: { ...quiet, margin: 0 } }, 'Hermes Toolbox ' + version + (cfg.version && cfg.version !== version ? `, backend ${cfg.version}` : '')))
  }

  // ---------------------------------------------------------------- next prompt
  function Suggestion() {
    const [{ proposal, cfg }, t] = useBox()
    const busy = useValue(host.state.busy), sid = useValue(host.state.focusedSessionId)
    const inserting = useRef(false)
    if (!cfg?.neo || cfg.officialNeo || !proposal || busy || proposal.sid !== sid) return null
    const text = proposal.hint || t(proposal.intent)
    async function accept() {
      if (inserting.current || proposal !== state.proposal) return
      inserting.current = true
      try { if (await host.composer.getDraft(sid) === '') await host.composer.insertText(sid, text, { mode: 'inline' }) } catch {}
      finally { inserting.current = false; if (proposal === state.proposal) update({ proposal: null }) }
    }
    const dismiss = () => { if (proposal === state.proposal) update({ proposal: null }) }
    const plain = { background: 'transparent', color: 'inherit', font: 'inherit', border: 0, cursor: 'pointer' }
    return h('div', { style: { display: 'flex', alignItems: 'center', gap: 4, minWidth: 0, minHeight: 28, ...quiet } },
      h('button', { type: 'button', onClick: accept, title: text, style: { ...plain, flex: 1, minWidth: 0, padding: '4px 0', textAlign: 'start', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' } }, text),
      h('button', { type: 'button', 'aria-label': t('dismiss'), title: t('dismiss'), onClick: dismiss, style: { ...plain, padding: '4px 8px' } }, '×'))
  }
  let timer, epoch = 0
  function turn(busy) {
    const mine = ++epoch
    clearTimeout(timer)
    loadTeam()
    if (busy) { update({ proposal: null }); return }
    const sid = host.state.focusedSessionId.get()
    if (!sid || !state.cfg?.neo || state.cfg.officialNeo) return
    timer = setTimeout(async () => {
      const live = () => mine === epoch && !disposed && !host.state.busy.get() && host.state.focusedSessionId.get() === sid
      try {
        if (!live() || await host.composer.getDraft(sid) !== '') return
        const r = await call('predict')
        if (live() && (r?.hint || (r?.intent && L[r.intent]))) update({ proposal: { ...r, sid } })
      } catch {}
    }, 400)
  }

  ctx.registerSettingsPage({ id: 'settings', title: 'Hermes Toolbox', render: Panel })
  ctx.register({ id: 'team', area: COMPOSER_AREAS.actions, render: Team })
  ctx.register({ id: 'reading', area: COMPOSER_AREAS.underside, render: Reading })
  ctx.register({ id: 'next', area: COMPOSER_AREAS.underside, render: Suggestion })
  const off = [host.state.gateway.listen(() => { load(); loadTeam() }), host.state.focusedSessionId.listen(() => { update({ proposal: null }); loadTeam() }), host.state.busy.listen(turn)]
  const saved = ctx.onEvent?.(`plugin.${id}.settings.changed`, () => loadTeam())
  if (typeof saved === 'function') off.push(saved)
  ctx.onDispose(() => { disposed = true; clearTimeout(timer); off.forEach(f => f()); listeners.clear() })
  load(); loadTeam()
}}
