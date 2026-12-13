import { host, COMPOSER_AREAS, ToggleRow, useValue, useI18n } from '@hermes/plugin-sdk'
import { createElement as h, useEffect, useState, useRef } from 'react'

const id='hermes-toolbox'
const locales=['en','zh','zh-hant','ja','ko']
const names=['English','简体中文','繁體中文','日本語','한국어']
const labels={
  typing:['Input diagnostics','输入性能诊断','輸入效能診斷','入力診断','입력 진단'],
  test:['Local typing test','本地输入测试','本機輸入測試','ローカル入力テスト','로컬 입력 테스트'],
  frame:['Input to next frame','输入到下一帧','輸入到下一幀','次のフレームまで','다음 프레임까지'],
  scope:['Only this test field is measured. Text is not stored or sent.','只测下方测试框，不保存或发送文字。','只測下方測試框，不儲存或傳送文字。','この欄だけを計測。文字の保存・送信はしません。','아래 테스트 필드만 측정합니다. 문자를 저장하거나 전송하지 않습니다.'],
  auto:['System','跟随系统','跟隨系統','システム','시스템'],
  session:['This conversation only','仅当前对话','僅目前對話','この会話のみ','현재 대화만'],
  connect:['Open a local chat first.','请先打开本机对话。','請先開啟本機對話。','ローカルの会話を開いてください。','로컬 대화를 먼저 여세요.'],
  neo:['Neo · Next prompt','Neo · 下一句建议','Neo · 下一句建議','Neo · 次の質問','Neo · 다음 질문'],
  intro:['Local rules after the next reply. Click a suggestion to fill an empty draft. Nothing is sent.','下一次回复后使用本地规则。点击建议只填入空草稿，不会发送。','下一次回覆後使用本機規則。點擊建議只填入空草稿，不會送出。','次の返信からローカルで提案。クリックで空の下書きに挿入し、送信しません。','다음 답변부터 로컬 제안. 클릭하면 빈 초안에만 입력되며 전송되지 않습니다.'],
  ai:['AI suggestions','AI 预测','AI 預測','AI 提案','AI 제안'],
  consent:['Automatically sends a filtered reply excerpt to the Hermes auxiliary model. May incur charges. Never sends unsent drafts.','自动把过滤后的回复节选发给 Hermes 辅助模型，可能计费。不发送未提交的草稿。','自動將過濾後的回覆節錄傳給 Hermes 輔助模型，可能計費。不傳送未提交的草稿。','返信の抜粋を Hermes 補助モデルに自動送信します。課金の可能性あり。下書きは送りません。','필터링한 답변 일부를 Hermes 보조 모델에 자동 전송합니다. 비용이 발생할 수 있으며 초안은 전송하지 않습니다.'],
  budget:['Excerpt length','节选字符数','節錄字數','抜粋の文字数','발췌 길이'],
  reuse:['Reuse this turn’s AI suggestion for 5 min','本轮 AI 建议复用 5 分钟','本輪 AI 建議重用 5 分鐘','今回の AI 提案を5分間再利用','이번 AI 제안 5분간 재사용'],
  advisor:['Independent advisor','独立顾问','獨立顧問','独立した助言','독립 자문'],
  caution:['Only the two fields below go to the auxiliary model on click. Charges may apply. Omit secrets.','点击咨询时仅提交下面两项给辅助模型，可能计费。请勿填写敏感信息。','點擊諮詢時僅提交下方兩項給輔助模型，可能計費。請勿填入機密。','下の2項目だけを補助モデルに送ります。課金の可能性あり。機密は入力しないでください。','클릭하면 아래 두 항목만 보조 모델에 전송됩니다. 비용이 발생할 수 있습니다. 기밀은 제외하세요.'],
  question:['Neutral question','中立问题','中立問題','中立的な質問','중립적인 질문'],
  evidence:['Observations, without conclusions','观察证据，不附结论','觀察證據，不附結論','結論を含めない観測結果','결론을 제외한 관찰 결과'],
  ask:['Ask advisor','咨询顾问','諮詢顧問','相談する','자문 요청'],
  delegate:['Delegation guidance','委派指引','委派指引','委任ガイド','위임 지침'],
  guide:['Guide native delegation on independent tasks. Does not enable tools or override models.','提示主模型按任务独立性使用原生委派，不启用额外工具或覆盖模型。','提示主模型依任務獨立性使用原生委派，不啟用額外工具或覆寫模型。','独立した作業の標準委任を案内。ツールやモデルを変更しません。','독립 작업의 기본 위임을 안내합니다. 도구나 모델을 변경하지 않습니다.'],
  failure:['How can I reproduce the failure?','怎样复现这个问题？','怎樣重現這個問題？','どうすれば再現できますか？','어떻게 재현할 수 있나요?'],
  verify:['Which claim is still unverified?','还有哪一点没有验证？','還有哪一點沒有驗證？','未検証の点は何ですか？','검증하지 않은 부분은 무엇인가요?'],
  compare:['Which option best fits the original constraints?','哪个方案最符合原来的限制？','哪個方案最符合原來的限制？','元の条件に最も合う案はどれですか？','원래 조건에 가장 잘 맞는 방안은 무엇인가요?'],
  review:['Can you check the result against the original request?','请按原要求复核结果。','請按原要求複核結果。','元の要件どおりか確認してください。','원래 요구사항에 맞는지 확인해 주세요.'],
  error:['Unavailable. Check permissions and model settings.','暂不可用，请检查授权和模型设置。','暫不可用，請檢查授權和模型設定。','権限とモデル設定を確認してください。','권한과 모델 설정을 확인하세요.'],
  dismiss:['Dismiss','忽略','略過','閉じる','닫기'],
  sample:['Preview a local suggestion','预览本地建议','預覽本機建議','ローカル提案のプレビュー','로컬 제안 미리보기'],
  preview:['Preview','预览','預覽','プレビュー','미리보기'],
  draft:['Draft kept','已保留原草稿','已保留原草稿','下書きを保持','초안 유지'],
  waiting:['Waiting for a completed reply','等待完整回复','等待完整回覆','返信を待っています','답변 대기 중'],
  local:['Local','本地规则','本機規則','ローカル','로컬'],
  filtered:['Filtered','已过滤','已過濾','除外済み','필터링됨'],
  cached:['Cached','已复用','已重用','再利用','재사용'],
  used:['Already requested','本轮已请求','本輪已請求','リクエスト済み','이미 요청함']
}
const stack={display:'grid',gap:10,minWidth:0,overflowWrap:'anywhere'}
const muted={color:'var(--ui-text-secondary)',fontSize:12,lineHeight:1.6}
const control={background:'var(--ui-bg-primary)',color:'inherit',border:'1px solid var(--ui-stroke-secondary)',borderRadius:8,padding:'7px 10px',minWidth:0}
const call=(sid,method,params={})=>host.request(`plugin.${id}.${method}`,{session_id:sid,...params},20000)
const current=sid=>host.state.focusedSessionId.get()===sid && host.state.connectionId.get()==='local' && host.state.profile.get()==='default' && host.state.focusedSessionProfile.get()==='default'

export default {id,name:'Hermes Toolbox',version:'2.0.0-beta.1',register(ctx){
  const listeners=new Set()
  let state={},language=ctx.storage.get('language','auto'),seq=0,disposed=false
  function update(patch){state={...state,...patch};for(const fn of listeners)fn(state)}
  function useBox(){
    const [value,set]=useState(state)
    useEffect(()=>{listeners.add(set);set(state);return ()=>listeners.delete(set)},[])
    const {locale}=useI18n()
    const lang=language==='auto'?locale:language
    const idx=Math.max(0,locales.indexOf(lang))
    return [value,key=>labels[key]?.[idx] || key]
  }
  async function refresh(){
    const sid=host.state.focusedSessionId.get(), ticket=++seq
    update({sid,cfg:null,notice:null,proposal:null,error:false,saving:false})
    if (!sid || !current(sid) || host.state.gateway.get()!=='open')return
    try {
      const cfg=await call(sid,'settings')
      if(!disposed && ticket===seq && current(sid))update({cfg:cfg?.available?cfg:null,error:!cfg?.available})
    }catch{if(ticket===seq)update({error:true})}
  }
  async function save(name,value){
    const {sid}=state
    if(state.saving || !current(sid))return
    const ticket=++seq
    update({saving:true,error:false,proposal:null,notice:null})
    try{
      const cfg=await call(sid,'settings',{name,value})
      if(ticket===seq && current(sid))update({cfg:cfg?.available?cfg:null,saving:false,error:cfg?.[name]!==value})
    }catch{if(ticket===seq)update({saving:false,error:true,cfg:null})}
  }
  function Advisor({sid,t}){
    const [q,setQ]=useState(''),[facts,setFacts]=useState(''),[answer,setAnswer]=useState(''),[working,setWorking]=useState(false)
    const lock=useRef(false)
    async function ask(){
      if(lock.current || !current(sid) || !state.cfg?.advisor)return
      lock.current=true;setWorking(true);setAnswer('')
      try{const r=await call(sid,'advise',{question:q,evidence:facts});setAnswer(r?.answer||t('error'))}
      catch{setAnswer(t('error'))}finally{lock.current=false;setWorking(false)}
    }
    return h('div',{style:stack},h('small',{style:muted},t('caution')),
      ...[[q,setQ,'question'],[facts,setFacts,'evidence']].map(([value,set,key])=>h('textarea',{key,style:control,'aria-label':t(key),placeholder:t(key),maxLength:2048,disabled:working,value,onChange:e=>{set(e.target.value);setAnswer('')}})),
      h('button',{style:control,disabled:working||!q.trim()||!facts.trim(),onClick:ask},working?'…':t('ask')),
      answer && h('div',{role:'status',style:{whiteSpace:'pre-wrap'}},answer))
  }
  function Typing({t}){
    const [samples,set]=useState([]), frames=useRef(new Set())
    useEffect(()=>()=>{for(const token of frames.current)cancelAnimationFrame(token);frames.current.clear()},[])
    function input(event){
      const start=event.timeStamp
      const token=requestAnimationFrame(()=>{
        frames.current.delete(token)
        const delta=Math.max(0,Math.round(performance.now()-start))
        set(prev=>[...prev.slice(-119),delta])
      })
      frames.current.add(token)
    }
    const sorted=[...samples].sort((a,b)=>a-b)
    const percentile=p=>sorted[Math.ceil(p*sorted.length)-1]
    return h('div',{style:stack},h('input',{style:control,'aria-label':t('test'),placeholder:t('test'),autoComplete:'off',spellCheck:false,onInput:input}),
      h('small',{style:muted},t('frame')+' · '+sorted.length+(sorted.length?` · P50 ${percentile(.5)} ms · P95 ${percentile(.95)} ms`:'')))
  }
  function Panel(){
    const [diagnose,setDiagnose]=useState(false)
    const [box,t]=useBox(),{sid,cfg,saving,error,notice}=box
    const toggle=(key,desc)=>h(ToggleRow,{wide:true,label:t(key),description:desc?t(desc):undefined,checked:cfg[key],disabled:saving,onChange:v=>save(key,v)})
    return h('div',{style:stack},h('label',null,'Language · ',h('select',{'aria-label':'Language',style:control,value:language,onChange:e=>{language=e.target.value;ctx.storage.set('language',language);update({})}},
      h('option',{value:'auto'},t('auto')),locales.map((v,j)=>h('option',{key:v,value:v},names[j])))),
      !cfg ? h('button',{onClick:refresh,style:control},error?t('error'):t('connect')) : h('div',{style:stack},
        h('small',{style:muted},t('session')),toggle('neo','intro'),cfg.neo && h('div',{style:stack},
          toggle('ai','consent'),cfg.ai && h('div',{style:stack},h('label',null,t('budget'),' ',h('select',{style:control,disabled:saving,value:cfg.budget,onChange:e=>save('budget',Number(e.target.value))},[512,1024,2048].map(v=>h('option',{key:v,value:v},v)))),toggle('reuse')),
          h('button',{style:control,onClick:()=>update({proposal:{intent:'failure',sample:true},notice:{status:'preview'}})},t('sample')),
          h('small',{role:'status',style:muted},['Neo',notice?.status==='ai'?'AI':t(notice?.status==='unavailable'?'error':notice?.status||'waiting'),notice?.model,notice?.cached?t('cached'):null,notice?.ms!=null?notice.ms+' ms':null].filter(Boolean).join(' · '))),
        toggle('advisor'),cfg.advisor && h(Advisor,{sid,t,key:sid}),toggle('delegate','guide'),
        h(ToggleRow,{wide:true,label:t('typing'),description:t('scope'),checked:diagnose,onChange:setDiagnose}),
        diagnose && h(Typing,{t,key:sid})))
  }
  function Strip(){
    const [box,t]=useBox(),{sid,proposal,cfg}=box
    const busy=useValue(host.state.busy),focused=useValue(host.state.focusedSessionId)
    const inserting=useRef(false)
    if(!cfg?.neo || !proposal || busy || focused!==sid || !current(sid))return null
    const text=proposal.hint || t(proposal.intent)
    async function accept(){
      if(inserting.current || !current(sid) || proposal!==state.proposal)return
      inserting.current=true
      try{
        const draft=await host.composer.getDraft(sid)
        if(!current(sid)||host.state.busy.get()||proposal!==state.proposal)return
        if(draft!==''){update({notice:{status:'draft'},proposal:null});return}
        const inserted=await host.composer.insertText(sid,text,{mode:'inline'})
        if(proposal===state.proposal)update(inserted?{proposal:null}:{notice:{status:'error'},proposal:null})
      }catch{if(proposal===state.proposal)update({notice:{status:'error'},proposal:null})}
      finally{inserting.current=false}
    }
    return h('div',{style:{display:'flex',alignItems:'center',gap:6,minWidth:0,...muted}},
      h('span',null,proposal.sample?t('preview'):'Neo'),h('button',{onClick:accept,title:text,style:{textAlign:'start',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis',flex:1}},text),
      h('button',{'aria-label':t('dismiss'),onClick:()=>update({proposal:null}),style:{padding:'2px 8px'}},'×'))
  }
  let timer,epoch=0
  function turn(busy){
    const generation=++epoch
    clearTimeout(timer)
    if(busy){update({proposal:null,notice:null});return}
    const {sid,cfg}=state,ticket=seq
    if(!sid || !cfg?.neo || !current(sid))return
    timer=setTimeout(async()=>{
      const live=()=>generation===epoch && ticket===seq && current(sid) && !host.state.busy.get() && !disposed
      try{
        if(!live() || await host.composer.getDraft(sid)!=='' || !live())return
        const r=await call(sid,'predict')
        if(!live() || await host.composer.getDraft(sid)!=='' || !live())return
        const {status,ms,cached,model}=r
        update({notice:{status,ms,cached,model},proposal:r.hint||r.intent?r:null})
      }catch{if(live())update({notice:{status:'error'}})}
    },350)
  }
  ctx.registerSettingsPage({id:'settings',title:'Hermes Toolbox',render:Panel})
  ctx.register({id:'next',area:COMPOSER_AREAS.underside,render:Strip})
  const off=[host.state.focusedSessionId,host.state.gateway,host.state.connectionId,host.state.profile,host.state.focusedSessionProfile].map(a=>a.listen(refresh))
  off.push(host.state.busy.listen(turn))
  ctx.onDispose(()=>{disposed=true;seq++;clearTimeout(timer);off.forEach(f=>f());listeners.clear();state={}})
  refresh()
}}
