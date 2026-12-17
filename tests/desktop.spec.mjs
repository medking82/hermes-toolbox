// Single-package Electron smoke test: isolated HOME, offline model, no other user plugins.
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { strict as assert } from 'node:assert'
const desktop = process.env.DESKTOP_ROOT
const from = file => import(pathToFileURL(path.join(desktop, file)).href)
const { test, expect } = await from('e2e/test.ts')
const { stopSandboxGatewayDaemons } = await from('e2e/run-tmp-reaper.ts')
const { seedUiPreferences, DISCOVERY_SPLASHES_SEEN } = await from('e2e/ui-preferences-seed.ts')
import { createRequire } from 'node:module'
import os from 'node:os'
const local = createRequire(path.join(desktop, 'package.json'))
const { _electron } = local('@playwright/test')
const source = import.meta.dirname
const proof=process.env.TEAM_PROOF
for(const fresh of [true,false]) test(fresh?'First send and draft isolation':'Toolbox: one installation, independent settings and SDK suggestion', async()=>{
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(),'hermes-e2e-team-')))
  const base = path.join(root,'.hermes')
  fs.mkdirSync(base)
  seedUiPreferences(base, DISCOVERY_SPLASHES_SEEN)
  const errors = []
  let app
  try {
    fs.writeFileSync(path.join(base, 'config.yaml'), `
model: {provider: custom, default: offline-test, base_url: 'http://127.0.0.1:1/v1'}
onboarding: {run: false}
stt: {enabled: false}
auxiliary: {title_generation: {enabled: false}}
plugins:
  enabled: [hermes-toolbox${fresh?', offline-stop':''}]
`)
    fs.cpSync(process.env.TOOLBOX_SOURCE || path.resolve(source,'..'),path.join(base,'plugins/hermes-toolbox'),{recursive:true})
    if(fresh){
      // Exercise the real middleware and pre-call hook, without provider retries.
      const stop=path.join(base,'plugins/offline-stop')
      fs.mkdirSync(stop)
      fs.writeFileSync(path.join(stop,'plugin.yaml'),'name: offline-stop\nversion: 1.0.0\ndescription: Offline test only\n')
      fs.writeFileSync(path.join(stop,'__init__.py'),`def register(ctx):
    ctx.register_hook('pre_llm_call',lambda **kw: {'action':'block','message':'Offline test completed'})
`)
    }
    if(!fresh){
      const probe=path.join(base,'desktop-plugins/theme-probe')
      fs.mkdirSync(probe,{recursive:true})
      fs.writeFileSync(path.join(probe,'plugin.js'),`import {useTheme,COMPOSER_AREAS} from '@hermes/plugin-sdk'
        function Probe(){globalThis.__testAppearance=useTheme();return null}
        export default {id:'theme-probe',name:'Theme probe',register(ctx){ctx.register({id:'probe',area:COMPOSER_AREAS.actions,render:Probe})}}`)
    }
    const env = {HOME:root, HERMES_HOME:base, HERMES_DESKTOP_USER_DATA_DIR:path.join(root,'data'),
      HERMES_DISABLE_LAZY_INSTALLS:'1',
      OPENAI_API_KEY:crypto.randomUUID(),
      HERMES_DESKTOP_PYTHON:process.env.HERMES_DESKTOP_PYTHON, HERMES_DESKTOP_IGNORE_EXISTING:'1', HERMES_DESKTOP_ISOLATED_BACKEND:'1',
      HERMES_DESKTOP_HERMES_ROOT:path.resolve(desktop,'../..'), HERMES_DESKTOP_APP_NAME:`HermesE2E-${Date.now()}`,
      HERMES_DESKTOP_SKIP_QUIT_CONFIRM:'1', HERMES_DESKTOP_SKIP_PROTOCOL_REGISTRATION:'1'}
    for (const k of ['DISPLAY','XAUTHORITY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','TMPDIR','PATH','LANG','USER','SHELL']) {
      if (process.env[k]) env[k] = process.env[k]
    }
    app = await _electron.launch({executablePath:local('electron'),cwd:desktop,env,
      args:[desktop,'--disable-gpu','--no-sandbox','--ozone-platform=headless']})
    const page = await app.firstWindow()
    page.setDefaultTimeout(7500)
    page.on('pageerror', e => errors.push(e.message.slice(0,160)))
    page.on('console', m => { if (m.type() === 'error' && /hermes-toolbox|toolbox/.test(m.text())) errors.push(m.text().slice(0,160)) })
    const ready = async () => page.waitForFunction(() => {
      const h = globalThis.__HERMES_PLUGIN_SDK__?.host
      return !!h?.getGateway() && h.state.gateway.get() === 'open'
    },null,{timeout:60000})
    const open = async (model, provider, restore) => {
      await ready()
      return page.evaluate(async ({model, provider, restore}) => {
        const {host} = globalThis.__HERMES_PLUGIN_SDK__
        const created = restore || await host.request('session.create',{source:'desktop',model,provider,cols:110})
        const sid = created.session_id
        const before = await host.request('plugin.hermes-toolbox.settings',{session_id:sid})
        await host.openSession(created.stored_session_id || sid,{awaitHydration:true,route:{connectionId:'local',profile:'default'}})
        return {session_id:sid,stored_session_id:created.stored_session_id,before}
      },{model,provider,restore})
    }
    try {
      await ready()
      await page.evaluate(()=>localStorage.setItem('hermes.desktop.pluginDecisions.v2',JSON.stringify({'hermes-toolbox':true})))
      await page.reload();await ready()
      if(fresh){
      const newChat=async()=>{
        await page.evaluate(()=>globalThis.__HERMES_PLUGIN_SDK__.host.newChat('default'))
        await page.waitForFunction(()=>{const s=globalThis.__HERMES_PLUGIN_SDK__.host.state;return !s.focusedSessionId.get()&&!s.focusedStoredSessionId.get()})
      }
      await newChat()
      const team=page.getByRole('button',{name:/^Toolbox$|^工具箱$|^ツールボックス$|^도구 상자$/}).first()
      await team.press('Enter')
      const trigger=page.locator('[data-toolbox-trigger]:visible').first()
      await expect(trigger).toHaveAttribute('aria-expanded','true')
      await expect(trigger).toHaveText('')
      await expect(trigger.locator('svg[aria-hidden="true"]')).toHaveCount(1)
      await expect(trigger).toHaveCSS('width','32px')
      await expect(trigger).toHaveCSS('height','32px')
      const popup=page.locator('[data-toolbox-controls]')
      const neoSwitch=popup.getByRole('switch',{name:/Neo|下一句建议/})
      await expect(neoSwitch).toBeChecked();await neoSwitch.click();await expect(neoSwitch).not.toBeChecked()
      await popup.locator('[data-depth="normal"]').click()
      await page.keyboard.press('Escape');await newChat();await team.click()
      await expect(neoSwitch).toBeChecked()
      await expect(popup.locator('[data-depth="auto"]')).toHaveAttribute('aria-pressed','true')
      const mode=popup.locator('[data-toolbox-mode]')
      await expect(mode).toHaveValue('smart')
      if(proof)await page.screenshot({path:path.join(proof,'recommended.png')})
      await popup.locator('[data-depth="rigorous"]').click()
      await mode.selectOption('smart');await expect(mode).toHaveValue('smart')
      await mode.selectOption('deep');await expect(mode).toHaveValue('deep')
      await expect(popup.getByRole('switch')).toHaveCount(1)
      if(proof)await popup.screenshot({path:path.join(proof,'modes.png')})
      if(proof) await page.screenshot({path:path.join(proof,'first.png')})
      await page.keyboard.press('Escape')
      expect(await page.evaluate(()=>globalThis.__HERMES_PLUGIN_SDK__.host.composer.insertText(null,'Offline test'))).toBe(true)
      await page.keyboard.press('Enter')
      await page.waitForFunction(()=>!!globalThis.__HERMES_PLUGIN_SDK__.host.state.focusedSessionId.get(),null,{timeout:15000})
      await expect(page.locator('body')).toContainText('Offline test completed',{timeout:15000})
      await expect.poll(()=>page.evaluate(()=>{const {host}=globalThis.__HERMES_PLUGIN_SDK__;return host.request('plugin.hermes-toolbox.settings',{session_id:host.state.focusedSessionId.get()})}),{timeout:30000}).toMatchObject({neo:true,delegate:true,auto:true,advisor:false,ai:false,depth:'rigorous'})
      await expect(page.locator('body')).not.toContainText('[toolbox:')
      await newChat()
      expect(await page.evaluate(()=>globalThis.__HERMES_PLUGIN_SDK__.host.composer.insertText(null,'Untouched preset'))).toBe(true)
      await page.keyboard.press('Enter')
      await page.waitForFunction(()=>!!globalThis.__HERMES_PLUGIN_SDK__.host.state.focusedSessionId.get())
      await expect.poll(()=>page.evaluate(()=>{const {host}=globalThis.__HERMES_PLUGIN_SDK__;return host.request('plugin.hermes-toolbox.settings',{session_id:host.state.focusedSessionId.get()})})).toMatchObject({mode:'smart',depth:'auto',neo:true,auto:true,advisor:false,ai:false,recent:false,dispatch:'off',council:'off'})
      await page.waitForFunction(()=>!globalThis.__HERMES_PLUGIN_SDK__.host.state.busy.get())
      await team.click()
      await expect(popup.locator('[data-depth="auto"]')).toHaveAttribute('aria-pressed','true')
      await expect(mode).toHaveValue('smart')
      await expect(popup.locator('[data-setting="neo"]').getByRole('switch')).toBeChecked()
      expect(await popup.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true)
      if(proof)await page.screenshot({path:path.join(proof,'after-first.png')})
      console.log('PASS new draft, reset, first-turn adoption')
      expect(errors).toEqual([]);return
      }
      const first=await open('offline-test','custom')
      expect(first.before).toMatchObject({neo:false,advisor:false,delegate:false,ai:false})
      let openedOnce=false
      const settings=async()=>{
        if(!openedOnce){
          await page.getByRole('button',{name:/^Toolbox$|^工具箱$|^ツールボックス$|^도구 상자$/}).first().click()
          const panel=page.locator('[data-toolbox-controls]')
          const switchPage=key=>panel.locator(`[data-page="${key}"]`).click()
          await expect(panel.locator('[data-page]')).toHaveCount(3)
          await expect(panel.locator('[data-depth="normal"]')).toBeVisible()
          await switchPage('partners')
          const depth=k=>panel.locator(`[data-depth="${k}"]`)
          await expect(depth('normal')).toHaveAttribute('aria-pressed','true')
          await expect(panel.locator('[data-direct="routing"]')).not.toBeVisible()
          for(const mode of ['deep','rigorous','auto']){
            await depth(mode).click()
            await expect(depth(mode)).toHaveAttribute('aria-pressed','true')
            await expect(depth(mode)).toBeEnabled()
          }
          await switchPage('quick');await switchPage('partners')
          await expect(depth('auto')).toHaveAttribute('aria-pressed','true')
          if(proof)await panel.screenshot({path:path.join(proof,'depth.png')})
          await panel.locator('[data-depth-options] > summary').click()
          await expect(panel.locator('[data-direct="routing"]')).toHaveValue('smart')
          await expect(panel.locator('[data-direct="council"]')).toHaveValue('off')
          await expect(panel.locator('[data-direct="dispatch"]')).toHaveValue('off')
          const choice=k=>panel.locator(`[data-direct="${k}"]`)
          await expect(panel.locator('[data-enabled-dot]')).toHaveCount(0)
          if(proof)await panel.screenshot({path:path.join(proof,'direct.png')})
          if(process.env.TOOLBOX_NATIVE_GHOST==='1'){
            for(const [key,value] of [['council','smart'],['dispatch','always'],['routing','custom']]){
              await choice(key).selectOption(value)
              await expect(choice(key)).toHaveValue(value)
              await expect(choice(key)).toBeEnabled()
              if(key==='dispatch'){
                await depth('rigorous').click()
                await expect(depth('rigorous')).toBeEnabled()
                await expect(choice('council')).toHaveValue('smart')
                await expect(choice('dispatch')).toHaveValue('always')
              }
              await expect(panel.locator('[data-enabled-dot]')).toHaveCount(key==='routing'?0:key==='dispatch'?2:1)
              await expect(page.locator('[data-enabled-dot="team"]')).toHaveCount(key==='routing'?0:1)
              if(proof&&key==='dispatch')await panel.screenshot({path:path.join(proof,'enabled.png')})
              if(key==='dispatch'){
                const dot=panel.locator('[data-enabled-dot="dispatch"]')
                await expect(dot).toHaveAttribute('data-toolbox-working','no')
                await page.emulateMedia({reducedMotion:'no-preference'})
                await dot.evaluate(el=>el.dataset.toolboxWorking='yes')
                await expect(dot).toHaveCSS('animation-name','toolboxBreathe34')
                await expect(dot).toHaveCSS('animation-duration','2.2s')
                await page.emulateMedia({reducedMotion:'reduce'})
                await expect(dot).toHaveCSS('animation-name','none')
                await dot.evaluate(el=>el.dataset.toolboxWorking='no')
                await page.emulateMedia({reducedMotion:null})
              }
            }
            await expect(choice('council')).toHaveValue('off')
            await expect(choice('dispatch')).toHaveValue('off')
            await expect(panel.locator('input[placeholder*="model ID"]')).toHaveCount(5)
            await choice('routing').selectOption('smart')
            await expect(choice('routing')).toHaveValue('smart')
          }else await expect(choice('council')).toBeDisabled()
          await expect(panel.locator('[data-setting="workerLimit"]')).toBeVisible()
          await switchPage('runtime')
          await expect(panel.locator('[data-toolbox-compression]')).toBeVisible()
          await switchPage('quick')
          await panel.locator('[data-edit]').click()
          await panel.locator('[data-pin="adaptive"]').click()
          await panel.locator('[data-edit]').click()
          await expect(panel.locator('[data-setting="adaptive"]')).toBeVisible()
          await panel.locator('[data-presets] summary').click()
          await panel.locator('[data-name]').fill('Offline')
          await panel.locator('[data-save]').click()
          await panel.locator('[data-copy]').click()
          await expect(panel.locator('[data-apply]')).toHaveCount(2)
          await panel.locator('[data-remove]').last().click()
          await panel.locator('[data-update]').click()
          await panel.locator('[data-toolbox-mode]').selectOption('deep')
          await expect(panel.locator('[data-toolbox-mode]')).toHaveValue('deep')
          await panel.locator('[data-apply]').click()
          await expect(panel.locator('[data-toolbox-mode]')).toHaveValue('custom')
          await panel.locator('[data-toolbox-mode]').selectOption('normal')
          await expect(panel.locator('[data-toolbox-mode]')).toHaveValue('normal')
          await panel.locator('[data-presets] summary').click()
          await page.keyboard.press('Escape')
          await page.getByRole('button',{name:/^Toolbox$|^工具箱$/}).first().click()
          await expect(panel.locator('[data-setting="adaptive"]')).toBeVisible()
          if(proof)await panel.screenshot({path:path.join(proof,'quick.png')})
          await page.locator('[data-toolbox-controls] button').filter({hasText:/More settings|更多设置|更多設定|その他の設定|추가 설정/}).click()
          openedOnce=true
        }else await page.evaluate(()=>{const sdk=globalThis.__HERMES_PLUGIN_SDK__;sdk.host.navigate(sdk.pluginSettingsHref('hermes-toolbox','settings'))})
        const groups=page.locator('[data-toolbox-group]')
        await expect(groups).toHaveCount(5)
        await expect(page.locator('[data-toolbox-group][open]')).toHaveCount(0)
        await page.locator('[data-toolbox-group="advanced"] > summary').click()
        await page.getByRole('combobox',{name:'Language'}).selectOption('zh')
        await page.locator('[data-toolbox-group="advanced"] > summary').click()
        if(proof)await page.locator('[data-toolbox-home]').locator('..').screenshot({path:path.join(proof,'home.png')})
        for(const group of await groups.all())await group.locator('summary').first().click()
      }
      await settings()
      const toggle=name=>page.getByRole('switch',{name,exact:true})
      const mode=page.locator('[data-toolbox-mode]')
      await mode.selectOption('smart');await expect(mode).toHaveValue('smart')
      await expect(page.locator('[data-toolbox-status]')).toContainText('未授权')
      await mode.selectOption('normal');await expect(mode).toHaveValue('normal')
      const width=page.getByRole('combobox',{name:'对话宽度'})
      const reading=()=>page.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--portal-column-conversation').trim())
      const original=await reading()
      await expect(width).toHaveValue('default')
      for(const size of ['640','768','960']){
        await width.selectOption(size);expect(await reading()).toBe(size+'px')
      }
      const wrap=toggle('差异自动换行')
      await expect(wrap).not.toBeChecked();await wrap.click()
      const wrapProbe=()=>page.evaluate(()=>{
        const panel=document.createElement('div'),row=document.createElement('span')
        panel.dataset.slot='file-diff-panel';row.className='border-l-2 whitespace-pre';panel.append(row);document.body.append(panel)
        const outside=row.cloneNode();document.body.append(outside)
        try{return [getComputedStyle(row).whiteSpace,getComputedStyle(outside).whiteSpace]}finally{panel.remove();outside.remove()}
      })
      expect(await wrapProbe()).toEqual(['pre-wrap','pre'])
      await wrap.click();expect(await wrapProbe()).toEqual(['pre','pre'])
      await width.selectOption('default');expect(await reading()).toBe(original)
      const quota=page.getByRole('button',{name:'查询本次会话额度'})
      await expect(quota).toBeVisible()
      const runtime=page.locator('[data-toolbox-runtime]')
      const memory=page.locator('[data-toolbox-group="memoryGroup"]')
      const compression=memory.locator('[data-toolbox-compression]')
      const integrated=process.env.TOOLBOX_NATIVE_GHOST==='1'
      await expect(compression).toHaveAttribute('data-source',integrated?'overlay':'stock')
      await expect(compression).toContainText('上下文用量')
      const report=memory.locator('[data-compression-report]')
      if(integrated){
        await expect(report).toContainText('暂无已完成的压缩')
        await expect(report).not.toContainText('0%')
      }else await expect(report).toHaveCount(0)
      await expect(compression).toContainText('压缩对话')
      await expect(compression).toContainText(integrated?/暂无预压缩状态|等待准备|摘要已准备|正在准备|稍后重试/:/不提供预压缩状态/)
      await expect(runtime).not.toHaveAttribute('open','')
      if(proof)await compression.screenshot({path:path.join(proof,'compression.png')})
      await memory.locator(':scope > summary').click()
      await expect(compression).toHaveCount(0)
      await memory.locator(':scope > summary').click()
      await expect(compression).toHaveAttribute('data-source',integrated?'overlay':'stock')
      await runtime.locator('summary').click()
      await expect(runtime).toHaveAttribute('data-source',process.env.TOOLBOX_NATIVE_GHOST==='1'?'overlay':'stock')
      await expect(runtime.getByRole('combobox')).toHaveCount(0)
      if(proof)await page.screenshot({path:path.join(proof,'runtime.png')})
      await runtime.locator('summary').click()
      // Disposable offline profile: no provider windows or usable account.
      await quota.click();await expect(page.getByText('暂无可显示的额度窗口',{exact:true})).toBeVisible({timeout:27000})
      await expect(quota).toBeDisabled({timeout:1000})
      await toggle('仅允许已核实的同账号调用').click()
      await expect(toggle('仅允许已核实的同账号调用')).toBeChecked()
      await expect(toggle('手动咨询其他 AI')).toHaveCount(0)
      await toggle('仅允许已核实的同账号调用').click()
      await expect(toggle('识别复杂任务并提示分工')).not.toBeChecked()
      await toggle('识别复杂任务并提示分工').click()
      await expect(toggle('识别复杂任务并提示分工')).toBeChecked()
      await expect(page.getByText('委派未观察到',{exact:true})).toBeVisible()
      await toggle('输入性能诊断').click()
      const probe=page.getByRole('textbox',{name:'本地输入测试'})
      await probe.fill('输入测试')
      await expect(page.getByText(/输入到下一帧 · 1/)).toBeVisible()
      await toggle('输入性能诊断').click()
      await expect(probe).toHaveCount(0)
      await toggle('下一句建议').click()
      await expect(toggle('AI 预测')).not.toBeChecked()
      await toggle('AI 预测').click()
      await expect(toggle('最近四轮对话')).not.toBeChecked()
      await toggle('最近四轮对话').click()
      await expect(toggle('最近四轮对话')).toBeChecked()
      await expect(page.locator('select:visible').filter({has:page.locator('option[value="2048"]')})).toHaveCount(1)
      const previous=await page.evaluate(()=>globalThis.__testAppearance.mode)
      for(const mode of ['dark','light']){
        await page.evaluate(m=>globalThis.__testAppearance.setMode(m),mode)
        await page.waitForFunction(m=>getComputedStyle(document.documentElement).colorScheme===m,mode,{timeout:5000})
        const menus=await page.locator('select:visible').evaluateAll((nodes,m)=>nodes.flatMap(node=>[node,...node.options]).map(el=>{
          const css=getComputedStyle(el),ctx=document.createElement('canvas').getContext('2d',{willReadFrequently:true})
          const lum=color=>{
            ctx.clearRect(0,0,1,1);ctx.fillStyle=color;ctx.fillRect(0,0,1,1)
            const rgba=ctx.getImageData(0,0,1,1).data
            if(rgba[3]!==255)return NaN
            return rgba.slice(0,3).reduce((s,v,i)=>s+[.2126,.7152,.0722][i]*(v<=10?v/3294.6:((v/255+.055)/1.055)**2.4),.05)
          }
          const a=lum(css.backgroundColor),b=lum(css.color)
          return css.colorScheme===m && (m==='light'?a/b:b/a)>=4.5
        }),mode)
        expect(menus.length).toBeGreaterThan(5)
        expect(menus.every(Boolean)).toBe(true)
        if(proof)await page.screenshot({path:path.join(proof,`menus-${mode}.png`)})
      }
      await page.evaluate(m=>globalThis.__testAppearance.setMode(m),previous)
      await toggle('AI 预测').click()
      await expect(toggle('AI 预测')).not.toBeChecked()
      await expect(toggle('最近四轮对话')).toHaveCount(0)
      await toggle('AI 预测').click()
      await expect(toggle('最近四轮对话')).not.toBeChecked()
      await toggle('AI 预测').click()
      await toggle('手动咨询其他 AI').click()
      await expect(page.getByRole('button',{name:'咨询顾问'})).toBeDisabled()
      await expect(toggle('复用相同问题的答案')).not.toBeChecked()
      await toggle('复用相同问题的答案').click()
      await expect(toggle('复用相同问题的答案')).toBeChecked()
      const pair=page.getByRole('button',{name:'分别咨询 A 和 B'})
      await expect(pair).toBeDisabled()
      const fields=page.getByRole('textbox',{name:/中立问题|观察证据/})
      await fields.first().fill('Which test?');await fields.nth(1).fill('Linux passed')
      await expect(pair).toBeEnabled()
      await fields.first().clear();await fields.nth(1).clear()
      await expect(pair).toBeDisabled()
      const route=page.getByRole('combobox',{name:'顾问模型配置'})
      await toggle('双顾问分工：A 调查，B 复核').click()
      await expect(toggle('双顾问分工：A 调查，B 复核')).toBeChecked()
      const cap=page.getByRole('combobox',{name:'每轮委派名额'})
      await cap.selectOption('2');await expect(cap).toHaveValue('2')
      await toggle('生成本地交接摘要').click();await expect(toggle('生成本地交接摘要')).toBeChecked()
      await toggle('灰字预览框').click();await expect(toggle('灰字预览框')).toBeChecked()
      await expect(route).toHaveValue('default')
      await expect(toggle('遇到风险自动咨询')).not.toBeChecked()
      await route.selectOption('alternate');await expect(route).toHaveValue('alternate')
      await toggle('遇到风险自动咨询').click();await expect(toggle('遇到风险自动咨询')).toBeChecked()
      for(const name of ['自动双顾问 MoA','连续错误检查','复用检查项','自适应委派上限','检查并行写入范围']){
        await expect(toggle(name)).not.toBeChecked();await toggle(name).click();await expect(toggle(name)).toBeChecked()
      }
      await route.selectOption('default');await expect(toggle('遇到风险自动咨询')).not.toBeChecked()
      await expect(toggle('连续错误检查')).toHaveCount(0)
      await expect(toggle('提示 AI 分工处理')).not.toBeChecked()
      for (const locale of ['en','zh-hant','ja','ko','zh']) {
        await page.getByRole('combobox',{name:'Language'}).selectOption(locale)
        const icon=page.locator('[data-toolbox-trigger]').first()
        const label={en:'Toolbox',zh:'工具箱','zh-hant':'工具箱',ja:'ツールボックス',ko:'도구 상자'}[locale]
        await expect(icon).toHaveAttribute('aria-label',label)
        await expect(icon).toHaveAttribute('title',label)
        await expect(icon).toHaveText('')
        await expect(icon).toHaveCSS('width','32px')
        await expect(page.getByRole('switch',{name:/Neo|下一句建议/})).toBeChecked()
      }
      await page.getByRole('combobox',{name:'Language'}).selectOption('en')
      await expect(toggle('Neo · Next prompt')).toBeChecked()
      await page.getByText('Suggestion activity',{exact:true}).click()
      await expect(page.getByText('Inserted 0 · Dismissed 0 · Paused categories 0',{exact:true})).toBeVisible()
      await expect(page.getByRole('button',{name:'Reset feedback and resume'})).toBeDisabled()
      const initialSize=await page.evaluate(()=>({width:innerWidth,height:innerHeight}))
      await page.setViewportSize({width:760,height:1200})
      await page.getByRole('combobox',{name:'Language'}).scrollIntoViewIfNeeded()
      if(proof)await page.screenshot({path:path.join(proof,'toolbox.png')})
      await page.getByRole('button',{name:'Preview a local suggestion'}).click()
      await page.evaluate(()=>history.back())
      await page.setViewportSize({width:740,height:470})
      const suggestion=page.getByRole('button',{name:'How can I reproduce the failure?'})
      await expect(suggestion).toBeVisible()
      await expect(page.getByText('Preview',{exact:true})).toBeVisible()
      if(proof)await page.screenshot({path:path.join(proof,'strip.png')})
      await page.locator('[contenteditable="true"]:visible').last().click()
      const clearance=()=>page.evaluate(()=>Math.max(0,...Array.from(document.querySelectorAll('[style*="--chat-overlay-clearance"]'),e=>parseInt(e.style.getPropertyValue('--chat-overlay-clearance'))||0)))
      const dock=page.locator('[data-neo-dock]')
      const rect=async()=>Math.round((await dock.boundingBox()).y)
      const top=await rect()
      const before=await clearance()
      await page.keyboard.type('Offline')
      await expect(suggestion).toHaveCount(0)
      const during=await clearance()
      expect(await rect()).toBe(top)
      await page.keyboard.press('ControlOrMeta+a');await page.keyboard.press('Backspace')
      await expect(suggestion).toBeVisible()
      expect(await rect()).toBe(top)
      console.log('Neo transcript clearance',before,during,await clearance())
      expect([before,during,await clearance()]).toEqual([0,0,0])
      const native=process.env.TOOLBOX_NATIVE_GHOST==='1'
      const ghost=native?page.locator('[data-slot="composer-rich-input"][data-ghost]:visible').last():page.getByRole('textbox',{name:'Neo · Tab / Esc'})
      await expect(ghost).toHaveAttribute(native?'data-placeholder':'placeholder','How can I reproduce the failure?')
      if(native){
        await expect(page.getByRole('textbox',{name:'Neo · Tab / Esc'})).toHaveCount(0)
        expect(await ghost.evaluate(e=>getComputedStyle(e,'::before').content)).toContain('How can I reproduce the failure?')
        await expect(page.locator('.portal-composer-field:has([data-ghost]) .portal-composer-placeholder:visible')).toHaveCount(0)
        if(proof)await page.screenshot({path:path.join(proof,'native.png')})
      }
      await ghost.focus();await ghost.press('Escape');await expect(ghost).toHaveCount(0)
      await settings();await page.getByRole('button',{name:'预览本地建议'}).click()
      await page.getByRole('combobox',{name:'Language'}).selectOption('en')
      await page.evaluate(()=>history.back());await expect(ghost).toBeVisible();await ghost.press('Tab')
      const draft=()=>page.evaluate(()=>globalThis.__HERMES_PLUGIN_SDK__.host.composer.getDraft())
      await expect.poll(draft).toBe('How can I reproduce the failure?')
      await page.setViewportSize(initialSize)
      await settings()
      await page.getByText('建议使用记录',{exact:true}).click()
      await expect(page.getByText('填入草稿 0 · 已忽略 0 · 暂停类别 0',{exact:true})).toBeVisible()
      await page.getByRole('button',{name:'预览本地建议'}).click()
      const zh=page.getByRole('button',{name:'怎样复现这个问题？'})
      await page.evaluate(()=>history.back())
      await page.locator('[contenteditable="true"]:visible').last().waitFor()
      await expect(zh).toHaveCount(0)
      expect(await draft()).toBe('How can I reproduce the failure?')
      const second=await open('offline-test','custom')
      expect(second.before).toMatchObject({neo:false,advisor:false,delegate:false,ai:false})
      const again=await open(null,null,first)
      await page.waitForFunction(sid=>globalThis.__HERMES_PLUGIN_SDK__.host.state.focusedSessionId.get()===sid,first.session_id,{timeout:12000})
      expect(again.before).toMatchObject({neo:true,advisor:true,delegate:false,ai:false})
      await settings()
      await toggle('下一句建议').click()
      await expect(toggle('AI 预测')).toHaveCount(0)
      await expect(toggle('手动咨询其他 AI')).toBeChecked()
      await page.getByText('系统检查',{exact:true}).click({timeout:3000})
      const doctor=page.locator('[data-toolbox-doctor]')
      await expect(doctor).toContainText('前后端版本一致')
      await expect(doctor).toContainText('输入活动接口可用')
      const expectedHost=process.env.TOOLBOX_EXPECT_HERMES || '1.0.5'
      assert.ok(['1.0.4','1.0.5','1.0.6'].includes(expectedHost))
      await expect(doctor).toContainText(new RegExp(`Hermes v?${expectedHost.replaceAll('.','\\.')}(?![.0-9])`))
      await doctor.getByRole('button',{name:'重新检查'}).click()
      await expect(doctor).toContainText('前后端版本一致')
      if(proof)await page.screenshot({path:path.join(proof,'doctor.png')})
      console.log('PASS one package, five languages, isolated switches, preview, empty-only insert and session change')
      await page.getByRole('combobox',{name:'Language'}).selectOption('en')
      await page.evaluate(()=>history.back())
      expect(errors).toEqual([])
    } catch(e) {
      if (proof) await page.screenshot({path:path.join(proof,'team-failure.png')}).catch(()=>{})
      console.log('isolated Desktop',errors,(await page.locator('body').innerText()).slice(-320),await page.evaluate(()=>{const h=globalThis.__HERMES_PLUGIN_SDK__?.host;return h && [h.state.gateway.get(), h.state.model.get(),!!h.state.focusedSessionId.get(),h.state.focusedSessionOwner.get()]}))
      throw e
    }
  } finally {
    if (app) await app.close().catch(()=>{})
    stopSandboxGatewayDaemons(root,base)
    // A sandbox helper may still be finishing a cache write after Electron exits.
    // Retry the whole tree on macOS, not just the failed child directory.
    const deadline=Date.now()+20000
    for(;;){
      try{await fs.promises.rm(root,{recursive:true,force:true});break}
      catch(error){
        if(error.code!=='ENOTEMPTY'||Date.now()>=deadline)throw error
        await new Promise(resolve=>setTimeout(resolve,500))
      }
    }
  }
})