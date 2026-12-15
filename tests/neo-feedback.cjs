// Exercise the actual Desktop feedback helpers without a provider or chat history.
const assert=require('node:assert/strict'),fs=require('node:fs')
const src=fs.readFileSync(__dirname+'/../desktop/plugin.js','utf8')
const state={sid:'a'}
const start=src.indexOf('  const dismissed='),end=src.indexOf('  async function refresh()')
assert.ok(start>0 && end>start)
const {feedback,summary,reset,origin,paused}=Function('state','current',src.slice(start,end)+';return {feedback,summary,reset,origin,paused}')(state,s=>s===state.sid)
const ai={category:'failure',hint:'Check the logs',status:'ai'},local={intent:'failure',status:'local'}
for(const [p,expected] of [[ai,'ai'],[local,'local'],[{...local,status:'filtered'},'fallbackLocal'],[{...local,status:'unavailable'},'fallbackLocal'],[{sample:true},'preview'],[{status:'quiet'},null]])assert.equal(origin(p),expected)
function event(p,insert=false){state.proposal=p;feedback('a',p,insert)}
event({...local,sample:true});assert.equal(summary('a').ignored,0)
event(local);event(local,true);event(local);assert.equal(paused('a',local),false)
event(local);assert.equal(paused('a',local),true);assert.equal(paused('a',ai),false)
event(ai);event(ai);assert.equal(paused('a',ai),true)
assert.deepEqual(summary('a'),{inserted:1,ignored:5,paused:2})
assert.deepEqual(summary('b'),{inserted:0,ignored:0,paused:0})
state.sid='b';feedback('a',ai,true);assert.equal(summary('a').inserted,1)
reset('b');assert.equal(paused('a',local),true);reset('a');assert.equal(paused('a',local),false)
console.log('PASS sources, preview exclusion, insert, dismiss, isolation, reset')
