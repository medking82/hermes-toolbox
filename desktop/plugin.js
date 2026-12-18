import * as sdk from '@hermes/plugin-sdk'
import { createElement as h, useEffect, useRef, useState } from 'react'
const { host, COMPOSER_AREAS, ToggleRow, useValue, useI18n, Button, Popover, PopoverTrigger, PopoverContent } = sdk

const id = 'hermes-toolbox'
const version = '5.2.0'
const locales = ['en', 'zh', 'zh-hant']
const L = {
  title: ['Toolbox', '工具箱', '工具箱'],
  preset: ['Guidance', '任务指引', '任務指引'],
  off: ['Off', '关闭', '關閉'], smart: ['Smart', '智能', '智慧'], deep: ['Deep', '深度', '深度'],
  offHelp: ['No extra guidance. The model works on its own.', '不加任何指引，模型自行处理。', '不加任何指引，模型自行處理。'],
  smartHelp: ['Adds a one-line hint for debugging, code changes, risky operations and large tasks. Chat gets nothing.',
    '调试、改代码、高风险操作、大任务时附一句做法提示；闲聊和普通问答不加。',
    '除錯、改程式、高風險操作、大任務時附一句做法提示；閒聊和一般問答不加。'],
  deepHelp: ['Smart, plus a request to verify the key assumption before concluding.',
    '在智能基础上，要求结论前核对关键假设、直接验证结果。',
    '在智慧基礎上，要求結論前核對關鍵假設、直接驗證結果。'],
  never: ['Guidance never limits tools, permissions or answer length.', '指引只给做法，不限制工具、权限或回答长度。', '指引只給做法，不限制工具、權限或回答長度。'],
  neo: ['Next-prompt suggestion', '下一句建议', '下一句建議'],
  neoHelp: ['After a reply, suggest a follow-up. Tab inserts it, Esc dismisses. Never sent automatically.',
    '回复结束后给出下一句建议，Tab 填入、Esc 忽略，不会自动发送。', '回覆結束後給出下一句建議，Tab 填入、Esc 略過，不會自動送出。'],
  ai: ['AI-written suggestions', 'AI 生成建议', 'AI 生成建議'],
  aiHelp: ['Uses the "Toolbox · Next prompt" auxiliary model; may cost quota. Off = local rules.',
    '使用辅助模型「Toolbox · Next prompt」，可能消耗额度；关闭时用本地规则。', '使用輔助模型「Toolbox · Next prompt」，可能消耗額度；關閉時用本機規則。'],
  last: ['Last turn', '上一轮', '上一輪'],
  none: ['no guidance added', '未加指引', '未加指引'],
  k_debug: ['debugging', '调试', '除錯'], k_code: ['code change', '改代码', '改程式'], k_risk: ['risky op', '高风险', '高風險'], k_large: ['large task', '大任务', '大任務'],
  n_retry: ['nudged after 2 failures', '连续失败已提醒换思路', '連續失敗已提醒換思路'],
  n_stuck: ['nudged after 4 failures', '多次失败已提醒总结', '多次失敗已提醒總結'],
  n_edit: ['reminded to test after edit', '已提醒改后验证', '已提醒改後驗證'],
  n_tested: ['tests run after edit', '改后已跑测试', '改後已跑測試'],
  failure: ['How do I reproduce this failure?', '怎么复现这个错误？', '怎麼重現這個錯誤？'],
  verify: ['Run the tests to verify it', '跑一下测试验证', '跑一下測試驗證'],
  restart: ['Restarted. Check it works now', '已重启，确认一下是否生效', '已重啟，確認一下是否生效'],
  commit: ['Commit the changes', '提交这些改动', '提交這些改動'],
  compare: ['Which option fits best? Go with it', '哪个方案最合适？直接按它做', '哪個方案最合適？直接按它做'],
  dismiss: ['Dismiss', '忽略', '略過'],
  look: ['Appearance', '外观', '外觀'], width: ['Reading width', '阅读宽度', '閱讀寬度'], auto: ['Auto', '自动', '自動'],
  wrap: ['Wrap long diff lines', '长 diff 行自动换行', '長 diff 行自動換行'],
  language: ['Language', '语言', '語言'],
  compression: ['Compression (integrated host)', '上下文压缩（集成宿主）', '上下文壓縮（整合宿主）'],
  hitRate: ['Prepared summary reuse', '预压缩复用', '預壓縮重用'], model: ['Summary model', '摘要模型', '摘要模型'],
  noData: ['No data from host', '宿主未提供数据', '宿主未提供資料'],
  error: ['Toolbox backend unavailable. Restart Hermes after updating.', 'Toolbox 后端不可用，更新后需重启 Hermes。', 'Toolbox 後端不可用，更新後需重啟 Hermes。'],
  retry: ['Retry', '重试', '重試'],
  official: ['Hermes features', 'Hermes 官方功能', 'Hermes 官方功能'],
  moa: ['Mixture of Agents', 'MoA 多模型', 'MoA 多模型'],
  moaOnce: ['Use MoA for this message', '本条用 MoA', '本則用 MoA'],
  moaHelp: ['Adds /moa to the draft: one turn on the default preset, then your model is restored. Extra reference calls cost quota.',
    '在草稿前加 /moa：本轮用默认预设，结束后切回原模型。参考模型会额外消耗额度。', '在草稿前加 /moa：本輪用預設組合，結束後切回原模型。參考模型會額外消耗額度。'],
  moaNone: ['No MoA preset configured (Settings → Model → Mixture of Agents).', '未配置 MoA 预设（设置 → 模型 → Mixture of Agents）。', '未設定 MoA 預設（設定 → 模型 → Mixture of Agents）。'],
  aggregator: ['aggregator', '聚合', '聚合'], refs: ['references', '参考', '參考'],
  delegation: ['Delegation', '委派', '委派'],
  backend: ['Mode', '模式', '模式'],
  backendHelp: ['Applies to new chats, so the current chat keeps its prompt cache.', '新会话生效，不打断当前会话的提示缓存。', '新對話生效，不打斷目前對話的提示快取。'],
  running: ['running subagents', '运行中子代理', '執行中子代理'], maxChildren: ['max parallel', '并发上限', '並行上限'],
  cacheTitle: ['Compression & cache', '压缩与缓存', '壓縮與快取'],
  engine: ['Engine', '引擎', '引擎'], sameAccount: ['same-account (host patch)', '同账号（宿主补丁）', '同帳號（宿主補丁）'],
  prepare: ['Prepared compaction', '预压缩', '預壓縮'], on: ['on', '开', '開'], offWord: ['off', '关', '關'],
  compModel: ['Compression model', '压缩模型', '壓縮模型'], ttl: ['Prompt cache TTL', '提示缓存 TTL', '提示快取 TTL'],
  collab: ['Subscription team (this chat)', '同订阅协作（本对话）', '同訂閱協作（本對話）'],
  teamMoa: ['MoA advisor', 'MoA 顾问', 'MoA 顧問'],
  teamMoaHelp: ['The main model can ask a stronger model of the same subscription (the tier above) for a second opinion.',
    '主模型可向同订阅上一级模型请教第二意见。', '主模型可向同訂閱上一級模型請教第二意見。'],
  teamDel: ['Smart delegation', '智能委派', '智慧委派'],
  teamDelHelp: ['The main model can hand independent subtasks to cheaper models of the same subscription.',
    '主模型可把独立子任务交给同订阅更便宜的模型。', '主模型可把獨立子任務交給同訂閱更便宜的模型。'],
  teamOff: ['Off = nothing is added to the chat. Uses subscription quota only when called; never another account or paid API.',
    '关闭时不往对话加任何内容。只在调用时消耗订阅额度，不换账号、不转付费 API。', '關閉時不往對話加任何內容。只在呼叫時消耗訂閱額度，不換帳號、不轉付費 API。'],
  teamNa: ['Current model is not a subscription route (direct Codex/Claude or Magpie codex/claude/Athena/Themis).',
    '当前模型不是订阅路由（直连 Codex/Claude，或 Magpie 的 codex/claude/Athena/Themis）。', '目前模型不是訂閱路由（直連 Codex/Claude，或 Magpie 的 codex/claude/Athena/Themis）。'],
  r_advise: ['advise', '顾问', '顧問'], r_research: ['research', '检索', '檢索'], r_implement: ['implement', '执行', '執行'],
  r_analyze: ['analyze', '分析', '分析'], r_review: ['review', '复核', '複核'], main: ['main', '主模型', '主模型'],
  recent: ['Recent calls', '最近调用', '最近呼叫'], failed: ['failed', '失败', '失敗'],
  summary: ['Compression model (this chat)', '压缩模型（本对话）', '壓縮模型（本對話）'],
  s_cheap: ['same subscription, cheap', '同订阅便宜模型', '同訂閱便宜模型'], s_loading: ['checking catalog… (next turn)', '正在读取目录…（下一轮生效）', '正在讀取目錄…（下一輪生效）'],
  s_official: ['official default', '官方默认', '官方預設'], s_unverified: ['not verified, official default', '无法核实，用官方默认', '無法核實，用官方預設'],
  staleEngine: ['context.engine still names hermes-toolbox. 5.1 has no engine, so Hermes falls back to its own compressor; set context.engine to compressor to silence the warning.',
    'context.engine 仍是 hermes-toolbox。5.1 不再提供引擎，Hermes 会回退到官方压缩器；建议改成 compressor。', 'context.engine 仍是 hermes-toolbox。5.1 不再提供引擎，Hermes 會回退到官方壓縮器；建議改成 compressor。'],
}
const box = { display: 'grid', gap: 10, minWidth: 0 }
const muted = { color: 'var(--ui-text-secondary)', fontSize: 12, lineHeight: 1.5 }
const control = { background: 'var(--ui-bg-primary)', color: 'inherit', border: '1px solid var(--ui-stroke-secondary)', borderRadius: 8, padding: '6px 10px' }
const call = (method, params = {}) => host.request(`plugin.${id}.${method}`, { session_id: host.state.focusedSessionId.get() || '', ...params }, method === 'predict' ? 20000 : 8000)

export default { id, name: 'Hermes Toolbox', version, register(ctx) {
  let state = { cfg: null, error: false, proposal: null }, disposed = false
  const listeners = new Set()
  let language = ctx.storage.get('language', 'auto')
  const widths = ['640', '768', '960']
  let width = widths.includes(ctx.storage.get('readingWidth', 'default')) ? ctx.storage.get('readingWidth') : 'default'
  let wrap = ctx.storage.get('wrapDiff', false) === true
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

  // ---------------------------------------------------------------- controls
  function Controls({ t }) {
    const [{ cfg, error }] = useBox()
    const [last, setLast] = useState(null)
    const busy = useValue(host.state.busy), sid = useValue(host.state.focusedSessionId)
    useEffect(() => { let live = true; if (sid) call('status').then(r => live && setLast(r)).catch(() => {}); return () => { live = false } }, [sid, busy])
    if (!cfg) return h('div', { style: box }, h('small', { style: muted }, t('error')), h('button', { style: control, onClick: load }, t('retry')))
    const seg = ['off', 'smart', 'deep']
    const status = last && [...(last.kinds || []).map(k => t('k_' + k)), ...(last.nudges || []).map(k => t('n_' + k))]
    return h('div', { style: box },
      h('strong', null, t('preset')),
      h('div', { role: 'group', style: { display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 5 } },
        seg.map(k => h('button', { key: k, type: 'button', 'aria-pressed': cfg.preset === k, onClick: () => save('preset', k),
          style: { ...control, fontWeight: cfg.preset === k ? 650 : 400, background: cfg.preset === k ? 'var(--ui-bg-secondary)' : 'transparent', borderColor: cfg.preset === k ? 'currentColor' : 'var(--ui-stroke-secondary)' } }, t(k)))),
      h('small', { style: muted }, t(cfg.preset + 'Help')),
      cfg.preset !== 'off' && h('small', { style: muted }, t('never')),
      h(ToggleRow, { wide: true, label: t('neo'), description: t('neoHelp'), checked: cfg.neo, onChange: v => save('neo', v) }),
      cfg.neo && h(ToggleRow, { wide: true, label: t('ai'), description: t('aiHelp'), checked: cfg.ai, onChange: v => save('ai', v) }),
      status && h('small', { role: 'status', style: muted }, t('last') + ' · ' + (status.length ? status.join(' · ') : t('none'))),
      error && h('small', { role: 'alert', style: muted }, t('error')))
  }
  function Collab({ t }) {
    const sid = useValue(host.state.focusedSessionId), busy = useValue(host.state.busy)
    const [data, setData] = useState(null)
    useEffect(() => { let on = true; setData(null)
      if (sid) call('team').then(r => on && setData(r?.available ? r : null)).catch(() => on && setData(null))
      return () => { on = false } }, [sid, busy])
    if (!sid || !data) return null
    const flip = async (name, value) => { const r = await call('team', { name, value }).catch(() => null); if (r?.available && !r.error) setData(r) }
    const route = data.route
    const roles = route?.eligible ? Object.entries(route.roles).map(([r, v]) => t('r_' + r) + ' ' + v.map(x => x === 'main' ? t('main') : x).join('/')).join(' · ') : null
    return h('div', { style: { ...box, gap: 6 } }, h('strong', null, t('collab')),
      route && !route.eligible && h('small', { style: muted }, t('teamNa')),
      h(ToggleRow, { wide: true, label: t('teamMoa'), description: t('teamMoaHelp'), checked: data.moa, onChange: v => flip('moa', v) }),
      h(ToggleRow, { wide: true, label: t('teamDel'), description: t('teamDelHelp'), checked: data.delegate, onChange: v => flip('delegate', v) }),
      roles && h('small', { style: muted }, roles),
      data.summary?.state && h('small', { style: muted }, t('summary') + ': ' + (data.summary.model ? data.summary.model + (data.summary.fast ? ' Fast' : '') + ' · ' : '') +
        t('s_' + (data.summary.state.startsWith('unverified') ? 'unverified' : data.summary.state))),
      h('small', { style: muted }, t('teamOff')),
      data.activity?.length > 0 && h('small', { style: muted }, t('recent') + ': ' + data.activity.slice(-4).map(a =>
        t('r_' + a.role) + (a.ok ? (a.model ? ' ' + a.model : '') : ' ' + t('failed')) + ' ' + a.ms + 'ms').join(' · ')))
  }
  function Official({ t, full = false }) {
    const sid = useValue(host.state.focusedSessionId), busy = useValue(host.state.busy)
    const [info, setInfo] = useState(null), [live, setLive] = useState(null), [note, setNote] = useState(null)
    useEffect(() => { let on = true
      call('official').then(r => on && setInfo(r?.available ? r : null)).catch(() => on && setInfo(null))
      host.request('delegation.status', {}, 4000).then(r => on && setLive(r)).catch(() => on && setLive(null))
      return () => { on = false } }, [sid, busy])
    if (!info) return null
    const preset = info.moa.presets.find(p => p.name === info.moa.default && p.enabled) || info.moa.presets.find(p => p.enabled)
    async function moaOnce() {
      if (!sid) return
      try {
        const draft = await host.composer.getDraft(sid)
        if (!/^\/moa\b/.test(draft || '')) await host.composer.insertText(sid, '/moa ', { mode: 'prefix' })
      } catch { setNote('error') }
    }
    async function choose(name) {
      const r = await call('delegation', { backend: name }).catch(() => null)
      if (r?.moa) setInfo(r); setNote(r?.error ? 'error' : null)
    }
    const c = info.compression, row = (k, v) => h('div', { key: k }, t(k) + ': ' + v)
    const menu = { ...control, background: 'var(--ui-bg-elevated)' }
    return h('div', { style: { ...box, gap: 12 } },
      h('div', { style: { ...box, gap: 4 } }, h('strong', null, t('moa')),
        preset ? h('small', { style: muted }, `${preset.name} · ${t('aggregator')} ${preset.aggregator || '—'} · ${t('refs')} ${preset.references.length}`) : h('small', { style: muted }, t('moaNone')),
        preset && sid && h('button', { type: 'button', style: control, disabled: busy, onClick: moaOnce }, t('moaOnce')),
        preset && h('small', { style: muted }, t('moaHelp'))),
      h('div', { style: { ...box, gap: 4 } }, h('strong', null, t('delegation')),
        h('label', null, t('backend') + ' ', h('select', { style: menu, value: info.delegation.backend, onChange: e => choose(e.target.value) },
          info.delegation.backends.map(b => h('option', { key: b.name, value: b.name, disabled: !b.available }, b.label || b.name)))),
        h('small', { style: muted }, t('backendHelp')),
        live && h('small', { style: muted }, `${t('running')} ${(live.active || []).length} · ${t('maxChildren')} ${live.max_concurrent_children ?? '—'}`)),
      full && h('div', { style: { ...box, gap: 4, ...muted } }, h('strong', { style: { color: 'inherit', fontSize: 14 } }, t('cacheTitle')),
        row('engine', c.engine),
        c.engine === 'hermes-toolbox' && h('small', { role: 'alert' }, t('staleEngine')),
        row('prepare', c.enabled && c.prepareAhead ? t('on') : t('offWord')),
        row('compModel', c.model || c.provider),
        row('ttl', info.cache.ttl),
        h(Compression, { t })),
      note && h('small', { role: 'alert', style: muted }, t('error')))
  }
  function Team() {
    const [, t] = useBox()
    const [open, setOpen] = useState(false)
    if (!useValue(host.state.focusedSessionId) && !state.cfg) return null
    return h(Popover, { open, onOpenChange: o => { setOpen(o); if (o) load() } },
      h(PopoverTrigger, { asChild: true }, h(Button, { size: 'sm', variant: 'ghost', type: 'button', 'aria-label': t('title'), title: t('title'),
        style: { width: 32, height: 32, padding: 0, borderRadius: 8, flexShrink: 0, background: open ? 'var(--ui-bg-secondary)' : undefined } },
        h('svg', { 'aria-hidden': true, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', style: { width: 18, height: 18 } },
          h('rect', { x: 2, y: 7, width: 20, height: 14, rx: 2.5 }), h('path', { d: 'M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M2 13h5m3 0h4m3 0h5M8.5 11.5v3m7-3v3' })))),
      h(PopoverContent, { side: 'top', style: { width: 'min(380px,90vw)', padding: 12, maxHeight: '70vh', overflowY: 'auto' } }, h(Collab, { t }),
        h('div', { style: { borderTop: '1px solid var(--ui-stroke-secondary)', marginTop: 12, paddingTop: 12 } }, h(Controls, { t })),
        h('div', { style: { borderTop: '1px solid var(--ui-stroke-secondary)', marginTop: 12, paddingTop: 12 } }, h(Official, { t }))))
  }
  function Compression({ t }) {
    const sid = useValue(host.state.focusedSessionId)
    const [data, setData] = useState(undefined)
    useEffect(() => { let live = true; setData(undefined)
      if (sid) host.request('session.toolbox_status', { session_id: sid }, 4000).then(d => live && setData(d?.protocol === 1 ? d : null)).catch(() => live && setData(null))
      return () => { live = false } }, [sid])
    if (data === undefined) return null
    if (!data) return h('small', { style: muted }, t('noData'))
    const rate = Number.isSafeInteger(data.committed) && data.committed > 0 ? `${(data.hits / data.committed * 100).toFixed(1)}% (${data.hits}/${data.committed})` : '—'
    return h('div', { style: { ...box, gap: 4, ...muted } }, h('div', null, t('hitRate') + ': ' + rate), h('div', null, t('model') + ': ' + (data.summary_model || '—')))
  }
  function Reading() {
    useBox()
    const size = widths.includes(width) ? `:root{--portal-column-conversation:${width}px!important;--composer-width:${width}px!important}` : ''
    const rules = wrap ? `[data-slot="file-diff-panel"] > span.border-l-2.whitespace-pre,[data-slot="file-diff-panel"] > pre.shiki > code > .line.border-l-2.whitespace-pre{min-width:0;white-space:pre-wrap;overflow-wrap:anywhere}` : ''
    return size || rules ? h('style', null, size + rules) : null
  }
  function Panel() {
    const [, t] = useBox()
    useEffect(() => { load() }, [])
    const menu = { ...control, background: 'var(--ui-bg-elevated)' }
    return h('div', { style: { ...box, gap: 16 } }, h(Reading), h(Collab, { t }), h(Controls, { t }),
      h('details', null, h('summary', { style: { cursor: 'pointer', fontWeight: 600 } }, t('look')),
        h('div', { style: { ...box, paddingTop: 8 } },
          h('label', null, t('width') + ' ', h('select', { style: menu, value: width, onChange: e => { width = e.target.value; ctx.storage.set('readingWidth', width); update({}) } },
            h('option', { value: 'default' }, t('auto')), widths.map(v => h('option', { key: v, value: v }, v + ' px')))),
          h(ToggleRow, { wide: true, label: t('wrap'), checked: wrap, onChange: v => { wrap = v; ctx.storage.set('wrapDiff', v); update({}) } }),
          h('label', null, t('language') + ' ', h('select', { style: menu, value: language, onChange: e => { language = e.target.value; ctx.storage.set('language', language); update({}) } },
            h('option', { value: 'auto' }, t('auto')), h('option', { value: 'en' }, 'English'), h('option', { value: 'zh' }, '简体中文'), h('option', { value: 'zh-hant' }, '繁體中文'))))),
      h('details', { open: true }, h('summary', { style: { cursor: 'pointer', fontWeight: 600 } }, t('official')), h('div', { style: { paddingTop: 8 } }, h(Official, { t, full: true }))),
      h('small', { style: muted }, 'Hermes Toolbox ' + version + (state.cfg?.version && state.cfg.version !== version ? ' · backend ' + state.cfg.version : '')))
  }

  // ---------------------------------------------------------------- next prompt
  function Ghost({ sid, text, accept, dismiss }) {
    const actions = useRef({ accept, dismiss }); actions.current = { accept, dismiss }
    useEffect(() => sdk.publishComposerGhost({ sessionId: sid, profile: 'default', text, accept: () => actions.current.accept(), dismiss: () => actions.current.dismiss() }), [sid, text])
    return null
  }
  function Suggestion() {
    const [{ proposal, cfg }, t] = useBox()
    const busy = useValue(host.state.busy), sid = useValue(host.state.focusedSessionId)
    const inserting = useRef(false)
    if (!cfg?.neo || !proposal || busy || proposal.sid !== sid) return null
    const text = proposal.hint || t(proposal.intent)
    async function accept() {
      if (inserting.current || proposal !== state.proposal) return
      inserting.current = true
      try { if (await host.composer.getDraft(sid) === '') await host.composer.insertText(sid, text, { mode: 'inline' }) } catch {}
      finally { inserting.current = false; if (proposal === state.proposal) update({ proposal: null }) }
    }
    const dismiss = () => { if (proposal === state.proposal) update({ proposal: null }) }
    const ghost = typeof sdk.publishComposerGhost === 'function' && text.length <= 500
    return h('div', { style: { display: 'flex', alignItems: 'center', gap: 6, minWidth: 0, height: 30, ...muted } },
      ghost && h(Ghost, { sid, text, accept, dismiss }),
      h('span', { style: { whiteSpace: 'nowrap' } }, proposal.hint ? 'AI' : '↳'),
      h('button', { type: 'button', onClick: accept, title: text, style: { flex: 1, textAlign: 'start', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', background: 'transparent', color: 'inherit' } }, text + (ghost ? '  · Tab' : '')),
      h('button', { type: 'button', 'aria-label': t('dismiss'), onClick: dismiss, style: { padding: '2px 8px', background: 'transparent', color: 'inherit' } }, '×'))
  }
  let timer, epoch = 0
  function turn(busy) {
    const mine = ++epoch
    clearTimeout(timer)
    if (busy) { update({ proposal: null }); return }
    const sid = host.state.focusedSessionId.get()
    if (!sid || !state.cfg?.neo) return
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
  const off = [host.state.gateway.listen(load), host.state.focusedSessionId.listen(() => update({ proposal: null })), host.state.busy.listen(turn)]
  ctx.onDispose(() => { disposed = true; clearTimeout(timer); off.forEach(f => f()); listeners.clear() })
  load()
}}
