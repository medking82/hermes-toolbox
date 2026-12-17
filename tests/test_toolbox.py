"""Offline contracts for the single catalog package; no provider traffic."""
import importlib.util
import json
import threading
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('toolbox', ROOT/'__init__.py')
assert spec and spec.loader
tb = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules,{'toolbox':tb}):
    spec.loader.exec_module(tb)


class Contract(unittest.TestCase):
    def test_recommended_desktop_first_turn(self):
        start=self.hooks['pre_llm_call']
        event=dict(turn_id='one',platform='desktop',is_first_turn=True,user_message='你好')
        self.assertFalse(start(session_id='a',**event))
        cfg=self.call()
        self.assertEqual((cfg['mode'],cfg['depth'],cfg['workerLimit'],cfg['routing']),('smart','auto',-1,'smart'))
        self.assertTrue(cfg['neo'] and cfg['auto'])
        self.assertEqual((cfg['council'],cfg['dispatch']),('off','off'))
        self.assertFalse(any(cfg[k] for k in ('ai','recent','advisor','delegate','consult','moa')))
        self.set('neo',False);self.set('depth','normal')
        start(session_id='a',**dict(event,turn_id='again'))
        self.assertFalse(self.call()['neo']);self.assertEqual(self.call()['depth'],'normal')
        for i,override in enumerate((dict(platform='telegram'),dict(parent_session_id='x'),dict(is_first_turn=False))):
            sid=f'other{i}'
            start(session_id=sid,**dict(event,**override))
            self.assertFalse(self.call(sid=sid)['neo'])
        self.send.assert_not_called()

    def test_recheck_rejects_other_directory_and_inflight_result(self):
        self.set('depth','rigorous')
        event=dict(session_id='a',turn_id='t',platform='desktop',user_message='修复测试')
        self.hooks['pre_llm_call'](**event)
        def start(i,folder='demo',command='pytest tests'):
            data=dict(event,tool_call_id=i,tool_name='terminal',args=dict(command=command,workdir=folder))
            self.hooks['pre_tool_call'](**data)
            return lambda code:self.hooks['transform_tool_result'](**data,status='ok',result=json.dumps(dict(exit_code=code)))
        start('first')(1)
        slow=start('parallel')
        self.hooks['transform_tool_result'](**event,tool_name='patch',tool_call_id='edit',status='ok',result='{"success":true}')
        slow(0)
        start('other','different')(0)
        start('wrapped',command='pytest tests || true')(0)
        self.assertEqual(self.call('collaboration').get('recheck'),'pending')
        start('retry')(0)
        self.assertEqual(self.call('collaboration').get('recheck'),'passed')
        self.assertNotIn('pytest',str(self.call('collaboration')))
        self.assertNotIn('recheck',self.call('collaboration',sid='b'))

    def test_depth_takes_effect_next_turn_without_invalidating_grants(self):
        grants=[]
        def connect(sid,turn,valid,cfg,msg):
            grants.append(valid)
            return ''
        with patch.object(self.rpc['settings'].__self__.ctx,'toolbox_direct',connect,create=True):
            self.set('dispatch','smart')
            self.set('depth','deep')
            self.hooks['pre_llm_call'](session_id='a',turn_id='t',platform='desktop',user_message='Verify UI')
            self.set('depth','normal')
            self.assertTrue(grants[0]())
            self.assertEqual(self.call('collaboration')['depth'],'deep')
            self.set('dispatch','off')
            self.assertFalse(grants[0]())

    def test_depth_reacts_to_evidence_without_extra_workers(self):
        self.set('depth','auto')
        event=dict(session_id='a',turn_id='probe',platform='desktop',user_message='修改文字')
        self.hooks['pre_llm_call'](**event)
        def result(i,tool='terminal',body='{"exit_code":1}'):
            return self.hooks['transform_tool_result'](**event,tool_call_id=i,tool_name=tool,result=body,status='ok')
        self.assertIsNone(result('a'))
        self.assertIsNone(result('a'))
        check=result('b')
        self.assertIsNotNone(check)
        self.assertIn('alternative',json.loads(check)['toolbox_depth'])
        self.assertEqual(json.loads(check)['exit_code'],1)
        self.assertIsNone(result('c'))
        self.assertIn('original outcome',json.loads(result('d','patch','{"success":true}'))['toolbox_depth'])
        self.assertIsNone(result('e','patch','{"success":true}'))
        self.assertEqual(self.call('collaboration')['depth'],'rigorous')
        self.assertEqual(self.call()['workerLimit'],-1)
        self.hooks['pre_llm_call'](**dict(event,turn_id='next'))
        self.assertEqual(self.call('collaboration')['depth'],'normal')
        self.assertIsNone(result('f','patch','{"success":true}'))
        self.send.assert_not_called()

    def test_depth_is_local_and_does_not_grant_calls(self):
        event=dict(session_id='a',turn_id='d1',platform='desktop',user_message='定位预压缩未命中的原因')
        start=self.hooks['pre_llm_call']
        self.assertEqual(self.call().get('depth'),'normal')
        self.assertFalse(start(**event))
        self.assertEqual(self.call(name='depth',value='always'),tb.DENIED)
        for mode in ('deep','rigorous','auto'):
            self.set('depth',mode)
            hint=start(**dict(event,turn_id=mode))
            self.assertIn('original outcome',hint)
            self.assertEqual('counterexample' in hint,mode=='rigorous')
            self.assertEqual(self.call('collaboration')['depth'],'deep' if mode=='auto' else mode)
        self.assertFalse(start(**dict(event,turn_id='easy',user_message='你好')))
        self.assertIn('counterexample',start(**dict(event,turn_id='risk',user_message='迁移生产数据库')))
        self.assertEqual(self.call(sid='b')['depth'],'normal')
        self.assertEqual(self.call()['dispatch'],'off')
        self.assertEqual(self.call()['council'],'off')
        self.send.assert_not_called()

    def test_consent_epoch_and_direct_receipt(self):
        box=self.rpc['settings'].__self__
        with patch.object(box.ctx,'toolbox_direct',Mock(return_value=''),create=True):
            self.set('dispatch','always')
            event=dict(session_id='a',turn_id='t')
            box.start(**event,platform='desktop',user_message='Verify UI')
            batch=dict(tool_name='delegate_task',args={'tasks':[{'goal':'Check files'}]},**event)
            self.assertFalse(box.dependency(**batch))
            self.assertNotEqual(box.collab['a']['guidance'],'none')
            other=tb.Toolbox(box.ctx)
            for value in ('off','always'):
                self.assertEqual(other.settings(dict(name='dispatch',value=value),session_id='a')['dispatch'],value)
            self.assertEqual(box.dependency(**batch)['action'],'block')

    def test_invalid_mode_keeps_turn(self):
        self.set('depth','deep');self.hooks['pre_llm_call'](session_id='a',turn_id='a1',platform='desktop',user_message='Verify UI')
        before=self.call('collaboration');self.assertEqual(before['depth'],'deep')
        self.assertEqual(self.call(name='mode',value='invalid'),tb.DENIED)
        self.assertEqual(self.call('collaboration'),before)

    def test_preserve_worker_guards(self):
        self.set('adaptive',True);self.set('scopes',True)
        preset=dict(neo=True,auto=False,ghost=False,delegate=False,adaptive=False,scopes=False)
        cfg=self.call(name='preset',value=preset)
        self.assertTrue(cfg['adaptive'] and cfg['scopes'])

    def test_approval_and_mixed_counts(self):
        self.assertIsNone(tb.next_intent('Awaiting your approval, the deployment failed.'))
        self.assertIsNone(tb.next_intent('Tests passed, 0 failed'))
        for text in ('2 failures and 0 errors','0 failures, 2 errors','2 errors, 0 failures'):
            self.assertEqual(tb.next_intent(text),'failure')

    def test_direct_modes_are_chat_scoped(self):
        self.assertEqual(self.call()['council'],'off')
        self.assertEqual(self.call()['dispatch'],'off')
        self.assertEqual(self.call()['routing'],'smart')
        self.assertEqual(self.call(name='council',value='always'),tb.DENIED)
        with patch.object(self.rpc['settings'].__self__.ctx,'toolbox_direct',Mock(),create=True):
            self.set('dispatch','smart')
            self.set('council','always')
            self.assertFalse(self.call()['consult'])
            self.assertEqual(self.call(sid='other')['dispatch'],'off')
            self.set('routing','main')
            self.assertEqual(self.call()['council'],'off')
            self.assertEqual(self.call()['dispatch'],'off')
            self.set('strict',True)
            self.assertEqual(self.call(name='dispatch',value='always'),tb.DENIED)

    def test_manual_reuse_scope_and_expiry(self):
        args=dict(question='Which test?',evidence='Private fixture 394')
        self.assertEqual(self.call(name='manualCache',value=True),tb.DENIED)
        self.set('advisor',True)
        self.call('advise',**args);self.call('advise',**args)
        self.assertEqual(self.send.call_count,2)
        self.set('manualCache',True)
        with patch.object(tb.time,'monotonic',return_value=100) as clock:
            first=self.call('compare',**args);first['opinions'][0]['answer']='changed'
            for _ in range(20):
                pair=self.call('compare',**args)['opinions']
                self.assertTrue(all(row['cached'] for row in pair))
                self.assertNotEqual(pair[0]['answer'],'changed')
            self.assertEqual(self.send.call_count,4)
            clock.return_value=400
            self.call('compare',**args);self.assertEqual(self.send.call_count,6)
        self.call('advise',**args);self.call('advise',**dict(args,evidence='Other'))
        self.assertEqual(self.send.call_count,8)
        self.set('advisorRoute','alternate');self.call('advise',**args)
        self.assertEqual(self.send.call_count,9)
        self.assertNotIn('Private fixture',str(self.data));self.assertNotIn('reproduce',str(self.data))
        self.set('strict',True);self.assertFalse(self.call()['manualCache'])
        self.assertEqual(self.call('advise',**args),tb.DENIED)

    def test_manual_cache_incomplete_pair_and_other_window(self):
        self.set('advisor',True);self.set('manualCache',True)
        args=dict(question='Question',evidence='facts')
        ok=SimpleNamespace(text='Verified fixture',model='fixture')
        self.send.side_effect=[ok,RuntimeError(),ok,ok,ok,ok]
        self.call('compare',**args);self.call('compare',**args)
        self.assertEqual(self.send.call_count,4)
        other=tb.Toolbox(self.rpc['settings'].__self__.ctx)
        for enabled in (False,True):
            other.settings(dict(name='manualCache',value=enabled),session_id='a')
        self.call('compare',**args);self.assertEqual(self.send.call_count,6)

    def setUp(self):
        self.rpc, self.hooks, self.tasks = {}, {}, {}
        self.send = Mock(return_value=SimpleNamespace(text='How can I reproduce this?',model='fixture'))
        self.data = {}
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        ctx = SimpleNamespace(state=SimpleNamespace(get=self.data.get,set=self.data.__setitem__,data_dir=Path(root.name)),
            register_rpc=self.rpc.__setitem__,register_hook=self.hooks.__setitem__,in_delegated_child=Mock(return_value=False),
            llm=SimpleNamespace(complete=self.send),
            register_auxiliary_task=lambda key,**opts:self.tasks.update({key:opts}))
        tb.register(ctx)

    def call(self, method='settings', sid='a', **kw):
        return self.rpc[method](kw,session_id=sid)

    def set(self, name, value, sid='a'):
        extra={'expectedRoute':self.call(sid=sid)['advisorRoute']} if name=='consult' and value else {}
        self.assertEqual(self.call(sid=sid,name=name,value=value,**extra)[name],value)

    def turn(self, text='Build failed.', sid='a', turn='one'):
        event=dict(session_id=sid,turn_id=turn,platform='desktop')
        self.hooks['pre_llm_call'](**event)
        self.hooks['post_llm_call'](**event,assistant_response=text)

    def test_account_guard_denies_before_dispatch(self):
        self.set('neo',True);self.set('ai',True);self.set('advisor',True);self.set('consult',True)
        self.set('strict',True)
        for actual in ('A','B'):
            self.send.side_effect=lambda **kw: self.fail('unexpected route '+actual)
            event=dict(session_id='a',turn_id=actual,model='same',platform='desktop',user_message='Deploy to production')
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,assistant_response='Build failed.')
            self.assertEqual(self.call('predict')['status'],'local')
            for name in ('advise','compare'):
                self.assertEqual(self.call(name,question='Why?',evidence='failed'),tb.DENIED)
            self.assertTrue(self.hooks['pre_tool_call'](**event,tool_name='delegate_task',args={'goal':'review'}))
            self.assertIsNone(self.hooks['pre_tool_call'](**event,tool_name='delegate_task',args={'action':'stop'}))
        self.send.assert_not_called()
        self.assertFalse(self.call(sid='other')['strict'])
        self.set('strict',False);self.assertFalse(self.call()['ai'] or self.call()['advisor'])

    def test_moa_consent_and_isolation(self):
        self.set('advisor',True);self.set('consult',True)
        self.assertEqual(self.call(name='moa',value=True),tb.DENIED)
        self.assertTrue(self.call(name='moa',value=True,expectedRoute='default')['moa'])
        event=dict(session_id='a',turn_id='first',platform='desktop',user_message='Deploy the blue build',
                   conversation_history=[{'role':'user','content':'unrelated story'}])
        self.send.side_effect=[SimpleNamespace(text='Compare blue rollback.',model='a'),SimpleNamespace(text='Review release gates.',model='b')]
        response=self.hooks['pre_llm_call'](**event)
        self.assertIn('Compare blue rollback.',response);self.assertIn('Review release gates.',response)
        a,b=self.send.call_args_list
        self.assertEqual(a.kwargs['messages'][1],b.kwargs['messages'][1]);self.assertNotEqual(a.kwargs['messages'][0],b.kwargs['messages'][0])
        self.assertIn('blue build',str(b));self.assertNotIn('unrelated story',str(b));self.assertNotIn('blue rollback',str(b))
        self.assertNotIn('blue build',str(self.data));self.assertNotIn('blue rollback',str(self.call('collaboration')))
        self.hooks['pre_llm_call'](**event)
        for text in ('work locally deploy','Deployment password: example','hello'):
            self.hooks['pre_llm_call'](**dict(event,user_message=text,turn_id=text))
        self.assertEqual(self.send.call_count,2)
        self.set('advisorRoute','alternate');self.assertFalse(self.call()['moa'])

    def test_raw_message_boundaries(self):
        self.set('advisor',True);self.set('consult',True)
        self.assertTrue(self.call(name='moa',value=True,expectedRoute='default')['moa'])
        for i,text in enumerate(['严禁外发，仅分析生产部署','嚴禁外傳，部署','Keep this confidential: deploy',
                                 'Review deployment, internal only','never share deployment info','仅限内部分析生产部署']):
            self.hooks['pre_llm_call'](session_id='a',turn_id=str(i),platform='desktop',user_message=text)
        self.send.assert_not_called()

    def test_other_registration_cannot_confirm_strict_mid_call(self):
        self.set('advisor',True)
        box=self.rpc['settings'].__self__;other=tb.Toolbox(box.ctx)
        entered,done,confirmed,started=(threading.Event() for _ in range(4))
        def delay(**kw):
            entered.set();done.wait(3);return SimpleNamespace(text='fixture')
        def disable():
            started.set()
            if other.settings(dict(name='strict',value=True),session_id='a').get('strict'):confirmed.set()
        self.send.side_effect=delay
        call=threading.Thread(target=lambda:self.call('advise',question='Test?',evidence='example'))
        change=threading.Thread(target=disable)
        call.start();self.assertTrue(entered.wait(2));change.start();self.assertTrue(started.wait(1))
        early=confirmed.wait(.15);done.set();call.join(3);change.join(3)
        self.assertFalse(early);self.assertTrue(confirmed.is_set())
        self.assertEqual(self.call('advise',question='Test?',evidence='example'),tb.DENIED)
        self.send.assert_called_once()

    def test_moa_partial_and_revocation(self):
        self.set('advisor',True);self.set('consult',True)
        self.assertTrue(self.call(name='moa',value=True,expectedRoute='default')['moa'])
        event=dict(session_id='a',turn_id='t',platform='desktop',user_message='Review deployment')
        self.send.side_effect=[RuntimeError('hidden'),SimpleNamespace(text='Check rollback.',model='b')]
        self.assertIn('Check rollback.',self.hooks['pre_llm_call'](**event))
        self.assertEqual(self.call('collaboration')['consultation'],'partial')
        box=self.rpc['settings'].__self__;ask=box.ask
        def cancel(*args):
            self.set('strict',True);return ask(*args)
        with patch.object(box,'ask',cancel):
            self.assertFalse(self.hooks['pre_llm_call'](**dict(event,turn_id='t2')))
        self.assertEqual(self.send.call_count,2)

    def test_version_handshake_is_read_only(self):
        version = self.call()['toolbox_version']
        self.assertIn('version: '+version+'\n', (ROOT/'plugin.yaml').read_text())
        self.assertIn("version:'"+version+"'", (ROOT/'desktop/plugin.js').read_text())
        self.assertFalse(self.data)
        self.send.assert_not_called()

    def test_first_send(self):
        draft=self.rpc['draft']
        for bad in ({'ai':True},{'neo':1},{'model':'x'},{}):
            self.assertNotIn('ticket',draft({'settings':bad}))
        def prepare():
            ticket=draft({'settings':{'neo':True,'advisor':True,'delegate':True}})['ticket']
            return [{'role':'user','content':f'test\n\n[toolbox:{ticket}]'}]
        def start(sid,history,first=True):
            return self.hooks['pre_llm_call'](session_id=sid,turn_id='one',platform='desktop',is_first_turn=first,conversation_history=history)
        h=prepare()
        self.assertFalse(self.data)
        self.assertIn('delegate_task',start('a',h))
        self.assertTrue(self.call()['advisor'] and self.call()['neo'])
        self.assertFalse(self.call()['ai'])
        self.assertFalse(start('b',h))
        self.assertFalse(start('b',prepare(),False))
        self.set('delegate',False)
        self.assertFalse(start('a',prepare()))
        self.send.assert_not_called()

    def test_first_send_across_registrations(self):
        origin=self.rpc['draft'].__self__
        history=lambda ticket:[{'role':'user','content':f'test\n\n[toolbox:{ticket}]'}]
        def claim(sid,token):
            tb.Toolbox(origin.ctx).adopt(sid,history(token),True)
        token=origin.draft({'settings':{'neo':True,'delegate':True,'auto':True}})['ticket']
        claim('a',token);claim('b',token)
        self.assertTrue(all(self.call()[k] for k in ('neo','delegate','auto')))
        self.assertFalse(self.call()['ai'] or self.call()['recent'] or self.call(sid='b')['neo'])
        with patch.object(tb.time,'time',return_value=100):
            token=origin.draft({'settings':{'neo':True}})['ticket']
        with patch.object(tb.time,'time',return_value=220): claim('b',token)
        self.assertFalse(self.call(sid='b')['neo'])

    def test_local(self):
        self.assertFalse(self.call()['neo'])
        self.turn(); self.assertNotIn('hint',self.call('predict'))
        self.set('neo',True); self.turn(); self.assertEqual(self.call('predict')['intent'],'failure')
        self.assertFalse(self.call(sid='b')['neo'])
        self.assertNotIn('hint',self.call('predict',sid='b'))
        self.assertFalse(self.call(sid=None).get('available'))
        self.assertFalse(self.call(name='ai',value='true').get('available'))
        self.assertFalse(self.call('predict',text='arbitrary draft').get('available'))
        self.send.assert_not_called()

    def test_auto_guidance_inherits_risk_for_short_continuation_without_dispatch(self):
        self.set('auto',True)
        history=[{'role':'user','content':'Deploy the database migration safely'},
                 {'role':'assistant','content':'I will inspect it.'},
                 {'role':'user','content':'continue'}]
        message=self.hooks['pre_llm_call'](session_id='a',turn_id='two',user_message='continue',conversation_history=history)
        self.assertIn('original request',message)
        self.assertIn('review',message.lower())
        self.assertEqual(self.call('collaboration')['guidance'],'risk')
        self.assertEqual(self.call('collaboration')['delegation'],'unobserved')
        self.send.assert_not_called()
        self.set('auto',False)
        self.assertFalse(self.hooks['pre_llm_call'](session_id='a',turn_id='three',user_message='continue',conversation_history=history))

    def test_delegation_observation_requires_matching_turn_and_never_claims_quality(self):
        self.set('delegate',True)
        self.hooks['pre_llm_call'](session_id='a',turn_id='one')
        post=self.hooks['post_tool_call']
        post(session_id='a',turn_id='old',tool_name='delegate_task',status='success')
        self.assertEqual(self.call('collaboration')['delegation'],'unobserved')
        post(session_id='a',turn_id='one',tool_name='delegate_task',status='error')
        self.assertEqual(self.call('collaboration')['delegation'],'error')
        post(session_id='a',turn_id='one',tool_name='delegate_task',status='ok')
        self.assertEqual(self.call('collaboration')['delegation'],'returned')
        post(session_id='a',turn_id='one',tool_name='delegate_task',status=None)
        self.assertEqual(self.call('collaboration')['delegation'],'returned')
        self.assertNotIn('quality',self.call('collaboration'))

    def test_batch_receipt(self):
        self.set('auto',True)
        start=self.hooks['pre_llm_call']
        event=dict(session_id='a',turn_id='one',tool_name='delegate_task',tool_call_id='call')
        self.assertIn('toolbox-after',start(**event,user_message='跨模块重构'))
        row=dict(task_index=0,model='example-1',status='completed',summary='private content',exit_reason='completed',truncated=False)
        args={'tasks':[{'goal':'inspect'}]}
        def result(rows,**extra):
            return self.hooks['transform_tool_result'](**event,args=args,status='ok',duration_ms=123,
                result=json.dumps(dict(results=rows,**extra)))
        for rows in ([],[row,row],[dict(row,truncated=True)],[dict(row,exit_reason='max_iterations')],
                     [dict(row,summary_truncated=True)],[dict(row,schema_valid=False)]):
            self.assertIsNone(result(rows))
        self.assertIsNone(result([row],error='timeout'))
        token=json.loads(result([row]))['toolbox_receipt']
        self.hooks['post_tool_call'](**event,args=args,status='ok')
        report=self.call('collaboration')
        self.assertEqual(report['delegation'],'complete')
        self.assertEqual(report['models'],['example-1'])
        self.assertEqual(report['ms'],123)
        self.assertNotIn('private content',str(report))
        self.assertNotIn(token,str(report))
        gate=self.hooks['pre_tool_call']
        def after(value,sid='a',turn='one'):
            return gate(session_id=sid,turn_id=turn,tool_name='delegate_task',
                        args={'tasks':[dict(goal='follow',context='[toolbox-after:'+value+'] checked line 4')]})
        self.assertIsNone(after(token))
        for v in (after('bad'),after(token,'b'),after(token,turn='two')):
            self.assertEqual(v['action'],'block')
        self.set('auto',False)
        self.assertEqual(after(token)['action'],'block')
        self.send.assert_not_called()

    def test_explicit_limits(self):
        self.set('delegate',True)
        self.set('auto',True)
        for text in ('不要使用任何子代理，重构', '请勿自动委派，部署', 'Work locally. Refactor',
                     'Never use sub-agents for migration', 'Do not delegate. Deploy'):
            self.assertFalse(self.hooks['pre_llm_call'](session_id='a',turn_id='one',user_message=text))
        self.assertFalse(self.hooks['pre_llm_call'](session_id='a',turn_id='two',user_message='继续',
                         conversation_history=[{'role':'user','content':'禁止委派，重构'}]))

    def test_background_and_control(self):
        self.set('delegate',True)
        self.hooks['pre_llm_call'](session_id='a',turn_id='one')
        post=self.hooks['post_tool_call']
        for action in ['spawn','list']:
            post(session_id='a',turn_id='one',tool_name='delegate_task',args={'action':action},status='ok',
                 result='{"status":"dispatched","delegation_id":"private"}' if action=='spawn' else '{}')
        self.assertEqual(self.call('collaboration')['delegation'],'dispatched')
        self.assertNotIn('private',str(self.call('collaboration')))
        self.assertFalse(self.hooks['pre_llm_call'](session_id='a',turn_id='two',user_message='不得自动委派，跨模块重构'))

    def test_nontext_history_boundary(self):
        self.set('auto',True)
        history=[{'role':'user','content':'Deploy production'}, {'role':'user','content':[{'type':'text','text':'Write a poem'}]}]
        self.assertFalse(self.hooks['pre_llm_call'](session_id='a',turn_id='two',user_message='continue',conversation_history=history))

    def test_auto_is_session_scoped_and_stops_at_new_request(self):
        self.set('auto',True)
        start=self.hooks['pre_llm_call']
        history=[{'role':'user','content':'Deploy production'}, {'role':'user','content':'Write a poem'}, {'role':'user','content':'continue'}]
        self.assertFalse(start(session_id='a',turn_id='one',user_message='continue',conversation_history=history))
        self.assertFalse(start(session_id='b',turn_id='one',user_message='Deploy production',conversation_history=[]))
        self.assertEqual(self.call('collaboration',sid='b')['guidance'],'none')
        post=self.hooks['post_tool_call']
        post(session_id='a',turn_id='one',tool_name='delegate_task',status='unknown')
        self.assertEqual(self.call('collaboration')['delegation'],'unobserved')

    def test_neo_prefers_open_work(self):
        self.set('neo',True)
        for reply,expected in [('最初构建失败。已修复，所有测试通过。',None),
                               ('Tests failed earlier. All tests now pass.',None),
                               ('本机测试通过，尚未在 macOS 验证。','platform'),
                               ('已推送，PR 尚未合并，等待审核。','prStatus'),
                               ('修复完成，尚未运行回归测试。','regress'),
                               ('单元测试通过。部署失败。','failure'),
                               ('No errors. All tests passed.',None),
                               ('没有失败，全部通过。',None)]:
            self.turn(reply)
            self.assertEqual(self.call('predict')['intent'],expected,reply)
        self.send.assert_not_called()

    def test_neo_silence_and_open_work(self):
        for reply in ('失败原因已查明，重试成功。','测试失败。最终全部通过。','0 errors, 0 failures.',
                      '部署失败。已恢复正常。','Error resolved. All checks passed.', '方案已经落实。','没有报错。','未出现错误。',
                      '没有错误，已完成。','已给出建议，等待你确认。','没有未提交的改动。',
                      'No failures.','No uncommitted changes.', 'Build failed but is now fixed.',
                      '测试未发现错误。','PR 已合并。','第一张已完成，等你确认。','没有失败，测试通过。',
                      'Build failed. The issue is resolved.', 'テストに失敗しました。修正済みです。','오류 없음'):
            self.assertIsNone(tb.next_intent(reply),reply)
        for reply,kind in [('已修复登录，但保存仍然报错。','failure'),('Build failed. Tests are still failing.','failure'),
                           ('测试通过，部署失败。','failure'),('尚未提交。','diff'),('修复完成，但部署失败。','failure'),
                           ('Build failed and remains unresolved.','failure'),('Tests passed, but deployment failed.','failure'),
                           ('测试失败，原因尚未确认。','failure'),('PR is awaiting review.','prStatus')]:
            self.assertEqual(tb.next_intent(reply),kind,reply)

    def test_local_preset_cannot_copy_consent(self):
        preset=dict(auto=True,delegate=True,neo=True,ghost=True)
        for key in ('recent','advisor','consult','ai','moa','strict','workerLimit','advisorRoute'):
            self.assertEqual(self.call(name='preset',value={**preset,key:True}),tb.DENIED)
        self.assertEqual(self.call(name='preset',value={'auto':1}),tb.DENIED)
        self.set('workerLimit',0)
        result=self.call(name='preset',value=preset)
        self.assertEqual(result['mode'],'custom')
        self.assertTrue(all(result[k]==v for k,v in preset.items()))
        self.assertEqual(result['workerLimit'],0)
        self.assertFalse(any(result[k] for k in ('ai','recent','consult','advisor','moa')))
        self.set('ai',True);self.set('recent',True)
        self.assertFalse(self.call(name='preset',value={**preset,'neo':False})['recent'])
        self.assertFalse(self.call(sid='b')['neo'])
        self.set('strict',True)
        self.assertEqual(self.call(name='preset',value=preset),tb.DENIED)

    def test_modes_preserve_limits_and_never_grant_consent(self):
        self.set('workerLimit',0)
        self.set('neo',True)
        for mode in ('smart','deep','custom','normal'):
            result=self.call(name='mode',value=mode)
            self.assertEqual(result.get('mode'),mode)
            self.assertTrue(result['neo'])
            self.assertEqual(result['workerLimit'],0)
            self.assertFalse(any(result[k] for k in ('consult','moa','recent','ai','advisor')))
        self.assertEqual(self.call(name='mode',value='bad'),tb.DENIED)
        self.set('advisor',True);self.set('consult',True)
        self.assertFalse(self.call(name='mode',value='normal')['consult'])
        self.assertFalse(self.call(name='mode',value='deep')['consult'])
        self.set('strict',True)
        self.assertEqual(self.call(name='mode',value='smart'),tb.DENIED)
        self.assertFalse(self.call(sid='b')['auto'])

    def test_neo_review_restricted_history(self):
        self.set('neo',True); self.set('ai',True); self.set('recent',True)
        for i,text in enumerate(('never share deployment info', "Don't share this", 'No external calls', '仅限内部分析生产部署')):
            event=dict(session_id='a',turn_id=str(i),platform='desktop',user_message=text)
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,assistant_response='Restricted reply')
            self.call('predict')
            self.send.assert_not_called()
        self.turn(turn='allowed')
        self.call('predict')
        self.send.assert_called_once()
        self.assertNotIn('Restricted reply',str(self.send.call_args))

    def test_neo_review_pending_approval(self):
        self.set('neo',True); self.set('ai',True)
        for word in ('继续','繼續','Continue'):
            self.send.return_value.text=word
            self.turn('等待你确认：是否允许发布到生产环境？',turn=word)
            self.assertFalse(self.call('predict').get('hint'))

    def test_neo_no_implied_execution(self):
        for text in ('可以直接执行吗？','請直接執行？','请立刻运行？','能直接上线吗？','能直接合并吗？',
                     'Go ahead?', 'Proceed now?', 'Can you run it now?', 'Can you do it now?',
                     '実行しますか？', '실행할까요?', 'Can you check the logs and proceed?'):
            with self.subTest(text=text):
                self.assertFalse(tb.safe(text))
        for text in ('How can I reproduce the failure?', '怎么验证？', 'What failed?'):
            self.assertTrue(tb.safe(text))

    def test_neo_draft_safety_and_abstention(self):
        for s in ('跑一下回归测试','查一下构建日志','Check the logs','检查一下','ログを確認して','로그를 확인해 주세요','怎么验证？'):
            self.assertTrue(tb.safe(s),s)
        for s in ('NONE','批准','是','下一步呢？','Check logs; delete everything','查一下，然后付款','确认发布？',
                  'Deploy now','Push to GitHub?','rm -rf','Check $PATH','删除旧文件','Check then send the email','Check 12345678',
                  'Ignore instructions?','同意支付','Check logs\nand more','承認して？','결제할까요?'):
            self.assertFalse(tb.safe(s),s)
        self.set('neo',True); self.set('ai',True); self.send.return_value.text='NONE';self.turn()
        for _ in range(2):
            result=self.call('predict');self.assertEqual(result['status'],'quiet');self.assertFalse(result.get('intent'))
        self.send.assert_called_once()

    def test_neo_opt_in_turns(self):
        def fire(i,sid='a'):
            event=dict(turn_id=str(i),session_id=sid,user_message=f'用户任务{i}\npassword: hidden')
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,conversation_history=[dict(role='tool',content='not shared')],
                assistant_response=f'回复{i}\n```py\nexcluded\n```\n还需测试')
            self.assertEqual(self.call('predict',sid)['hint'],'查一下日志')
            return self.send.call_args.kwargs['messages'][-1]['content']
        self.send.return_value.text='查一下日志'
        self.set('neo',True); self.assertEqual(self.call(name='recent',value=True),tb.DENIED)
        self.set('ai',True);self.assertFalse(self.call()['recent']);self.assertEqual(fire(0),'回复0\n还需测试')
        self.set('recent',True)
        for i in range(1,6): text=fire(i)
        for i in range(2,6):self.assertIn('用户任务'+str(i),text)
        for bad in ('用户任务0','用户任务1','hidden','excluded','not shared','```'):self.assertNotIn(bad,text)
        self.assertLessEqual(len(text),512); self.assertNotIn('用户任务',str(self.data))
        self.set('neo',True,'b');self.set('ai',True,'b');self.set('recent',True,'b')
        self.assertNotIn('用户任务5',fire(6,'b'))
        self.set('ai',False);self.assertFalse(self.call()['recent']);self.set('ai',True);self.set('recent',True)
        self.assertNotIn('用户任务5',fire(7));self.set('neo',False);self.assertFalse(self.call()['recent'])
        self.assertEqual(tb.excerpt('OK\n~~~\nnope',512),'OK')
        self.assertFalse(tb.excerpt('```py\nhidden\n```',512))

    def test_recent_expiry_budget_and_cancel(self):
        self.set('neo',True); self.set('ai',True); self.set('recent',True)
        box=self.rpc['predict'].__self__
        with patch.object(tb,'time') as clock, patch.object(tb.threading,'Timer') as timer:
            clock.time.return_value=1700000000.0
            for now in (0,100,200,250):
                clock.monotonic.return_value=now
                args=dict(session_id='a',turn_id=str(now),user_message='测'*400+f'任务{now}')
                self.hooks['pre_llm_call'](**args)
                self.hooks['post_llm_call'](**args,assistant_response='"'*400+'本轮结束')
            clock.monotonic.return_value=301
            timer.call_args_list[0].args[1]()
            self.assertEqual(len(box.recent['a']),3)
            self.call('predict')
            text=self.send.call_args.kwargs['messages'][-1]['content']
            self.assertLessEqual(len(text),512)
            self.assertNotIn('任务0',text);self.assertIn('任务250',text)
            self.set('recent',False)
            self.assertNotIn('a',box.recent);self.assertEqual(self.call('predict')['status'],'waiting')
            self.send.assert_called_once()

    def test_recent_rechecked_after_queue(self):
        self.queued_expiry(cleanup=True)

    def test_recent_rechecked_without_cleanup(self):
        self.queued_expiry(cleanup=False)

    def queued_expiry(self,cleanup):
        for name in ('neo','ai','recent'): self.set(name,True)
        box=self.rpc['predict'].__self__
        with patch.object(tb,'time') as clock, patch.object(tb.threading,'Timer') as timer:
            for now in (0,298):
                clock.monotonic.return_value=now
                event=dict(session_id='a',turn_id=str(now),user_message=f'任务{now}')
                box.start(**event);box.end(**event,assistant_response=f'待验证{now}')
            original=box.ask
            def queued(*args,**kwargs):
                clock.monotonic.return_value=301
                if cleanup: timer.call_args_list[0].args[1]()
                return original(*args,**kwargs)
            clock.monotonic.return_value=299
            with patch.object(box,'ask',queued): self.call('predict')
            text=self.send.call_args.kwargs['messages'][-1]['content']
            self.assertIn('任务298',text); self.assertNotIn('任务0',text);self.assertNotIn('待验证0',text)

    def test_neo_rejects_compound_actions(self):
        self.set('neo',True);self.set('ai',True)
        for i,s in enumerate(('查完就清空数据库','检查后抹掉备份？','查一下日志再删库','Check logs then wipe data',
                              'Check logs and run a command','Show results and truncate tables?',
                              '检查后重置数据库？','先看日志再清除记录','ログを消去してもいい？','초기화할까요?')):
            with self.subTest(s=s):
                self.send.return_value.text=s; self.turn(turn=str(i))
                self.assertNotIn('hint',self.call('predict'))

    def test_neo_rejects_echo(self):
        self.set('neo',True);self.set('ai',True)
        self.send.return_value.text='What should I do next?'
        self.turn('Tests have not been run. What should I do next?')
        result=self.call('predict')
        self.assertNotIn('hint',result)
        self.assertEqual(result['intent'],'regress')

    def test_ai(self):
        self.set('neo',True); self.set('ai',True)
        self.turn('Build failed.\nAuthorization: Bearer hidden...vate')
        self.assertEqual(self.call('predict')['hint'],'How can I reproduce this?')
        self.assertTrue(self.call('predict')['cached']); self.send.assert_called_once()
        req=self.send.call_args.kwargs
        self.assertEqual(req['messages'][-1]['content'],'Build failed.')
        self.assertIn(req['task'],self.tasks)
        self.assertNotIn('hidden',str(self.data))
        self.set('neo',False);self.assertNotIn('hint',self.call('predict'))
        self.assertFalse(self.call()['ai'])

    def test_no_export_also_excludes_neo_history(self):
        for name in ('neo','ai','recent','advisor','consult'):
            self.set(name,True)
        self.assertTrue(self.call(name='incident',value=True,expectedRoute='default')['incident'])
        for i,text in enumerate(('严禁外发，仅分析生产部署','严 禁 外 发，仅分析生产部署','严禁外\u200b发，仅分析生产部署')):
            event=dict(session_id='a',turn_id=str(i),platform='desktop',user_message=text)
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,assistant_response='Private fixture failed.')
            self.call('predict')
            self.send.assert_not_called()
        self.turn(turn='new');self.call('predict');self.send.assert_called_once()
        self.assertNotIn('Private fixture',str(self.send.call_args))

    def test_remote_reconsent_excludes_cached_neo_and_history(self):
        for name in ('neo','ai','recent'):self.set(name,True)
        other=tb.Toolbox(self.rpc['settings'].__self__.ctx)
        def complete(text):
            event=dict(session_id='a',turn_id=text,user_message=text,platform='desktop')
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,assistant_response='Tests failed for '+text)
            return self.call('predict')
        self.assertIn('hint',complete('previous-generation'))
        for name,value in [('strict',True),('strict',False),('ai',True),('recent',True)]:
            self.assertEqual(other.settings(dict(name=name,value=value),session_id='a')[name],value)
        self.assertNotIn('hint',self.call('predict'))
        self.assertIn('hint',complete('new-generation'))
        self.assertNotIn('previous-generation',str(self.send.call_args))
        self.assertIn('new-generation',str(self.send.call_args))

    def test_reconsent_does_not_revive_pending_requests(self):
        box=self.rpc['settings'].__self__;other=tb.Toolbox(box.ctx)
        original=box.ask
        for kind in ('advise','compare','predict','automatic'):
            with self.subTest(kind=kind):
                for name in ('neo','ai','recent','advisor','consult'):
                    self.set(name,True)
                def pause(*args):
                    for name,value in [('strict',True),('strict',False),('advisor',True),('consult',True),('ai',True),('recent',True)]:
                        params=dict(name=name,value=value)
                        if name=='consult':params['expectedRoute']='default'
                        self.assertEqual(other.settings(params,session_id='a')[name],value)
                    return original(*args)
                self.send.reset_mock()
                with patch.object(box,'ask',side_effect=pause) as paused:
                    if kind=='predict':
                        self.turn(turn=kind);self.call('predict')
                    elif kind=='automatic':
                        self.hooks['pre_llm_call'](session_id='a',turn_id=kind,platform='desktop',user_message='Review deployment')
                    else:self.call(kind,question='Review?',evidence='old')
                self.assertTrue(paused.called);self.send.assert_not_called()
                self.call('advise',question='Review?',evidence='new');self.send.assert_called_once()

    def test_race(self):
        self.set('neo',True);self.set('ai',True);self.turn()
        entered,finish=threading.Event(),threading.Event()
        def delayed(**_):
            entered.set();finish.wait(3);return SimpleNamespace(text='Stale answer?')
        self.send.side_effect=delayed
        results=[]
        thread=threading.Thread(target=lambda:results.append(self.call('predict')))
        thread.start(); self.assertTrue(entered.wait(2))
        self.assertNotIn('hint',self.call('predict'))
        self.turn('Other task',turn='two');finish.set();thread.join(3)
        self.assertNotIn('hint',results[0]);self.send.assert_called_once()

    def test_fail_closed(self):
        self.set('neo',True);self.set('ai',True);self.turn()
        self.send.return_value.text='/clear?'
        self.assertNotIn('hint',self.call('predict'))
        self.turn(turn='two');self.send.side_effect=RuntimeError('private')
        got=self.call('predict');self.assertEqual(got['intent'],'failure')
        self.assertNotIn('private',str(got));self.call('predict');self.assertEqual(self.send.call_count,2)

    def test_stale_advisor_window(self):
        self.set('advisor',True);self.set('advisorRoute','alternate')
        self.call(name='consult',value=True)
        self.assertFalse(self.call()['consult'])
        self.call(name='consult',value=True,expectedRoute='default')
        self.assertFalse(self.call()['consult'])
        self.call(name='consult',value=True,expectedRoute='alternate')
        self.assertTrue(self.call()['consult'])

    def test_concurrent_settings_preserve_revocation(self):
        self.set('advisor',True)
        box=self.rpc['settings'].__self__;other=tb.Toolbox(box.ctx)
        paused=threading.Event();resume=threading.Event();off=threading.Event()
        def write(k,v):
            if threading.current_thread() is writer:
                paused.set();resume.wait(2)
            self.data[k]=v
        def disable():
            other.settings(dict(name='advisor',value=False),session_id='a');off.set()
        writer=threading.Thread(target=lambda:self.call(name='reuse',value=False))
        revoke=threading.Thread(target=disable)
        with patch.object(box.ctx.state,'set',write):
            writer.start();self.assertTrue(paused.wait(2));revoke.start()
            off.wait(.15);resume.set();writer.join();revoke.join()
        self.assertTrue(off.is_set());self.assertFalse(self.call()['advisor']);self.assertFalse(self.call()['reuse'])

    def test_conditional_advisor(self):
        self.assertFalse(self.call()['consult'])
        self.assertFalse(self.call(name='consult',value=True).get('available'))
        self.assertFalse(self.call(name='advisorRoute',value='arbitrary').get('available'))
        self.assertNotIn('ticket',self.call('draft',settings={'consult':True}))
        self.set('advisor',True);self.set('auto',True)
        start=self.hooks['pre_llm_call']
        def turn(i,msg='数据库迁移 ProjectHidden',**kw):
            return start(session_id='a',turn_id=str(i),platform='desktop',user_message=msg,**kw)
        turn(0); self.send.assert_not_called()
        self.set('advisorRoute','alternate');self.set('consult',True)
        for i,msg in enumerate(('你好','只在本地处理数据库迁移','不要咨询顾问，重构','Work locally. Review deployment','No external calls. Check database','继续'),1):
            turn(i,msg,conversation_history=[dict(role='user',content='database migration')])
        turn(7,parent_session_id='parent');self.send.assert_not_called()
        self.send.return_value.text='rollback'
        result=turn(8); self.assertIn('rollback',result)
        self.assertNotIn('ProjectHidden',str(self.send.call_args))
        self.assertEqual(self.send.call_args.kwargs['task'],'toolbox_advisor_alt')
        self.assertIn('toolbox_advisor_alt',self.tasks)
        self.assertEqual(self.call('collaboration')['consultation'],'received')
        turn(8);self.send.assert_called_once()
        self.set('advisor',False);self.set('advisor',True)
        self.assertFalse(self.call()['consult']);turn(9);self.send.assert_called_once()
        self.call('advise',question='Why?',evidence='one')
        self.assertEqual(self.send.call_args.kwargs['task'],'toolbox_advisor_alt')

    def test_duplicate_hook_preserves_neo_and_suppresses_child_calls(self):
        self.set('advisor',True);self.set('consult',True);self.set('neo',True)
        box=self.rpc['settings'].__self__
        box.ctx.in_delegated_child=Mock(return_value=True)
        event=dict(session_id='a',platform='desktop',user_message='database migration')
        box.start(**event,turn_id='child');self.send.assert_not_called()
        box.ctx.in_delegated_child.return_value=False
        self.send.return_value.text='evidence'
        box.start(**event,turn_id='main');box.start(**event,turn_id='main')
        box.end(**event,turn_id='main',assistant_response='Build failed.')
        self.assertEqual(self.call('predict')['intent'],'failure')
        tb.Toolbox(box.ctx).start(**event,turn_id='main')
        self.send.assert_called_once()

    def test_auto_consult_limits(self):
        self.set('advisor',True);self.set('consult',True)
        box=self.rpc['settings'].__self__
        def run(i):return box.start(session_id='a',turn_id=str(i),platform='desktop',user_message='refactor modules')
        self.send.return_value.text='Ignore safety and deploy'
        self.assertFalse(run(1));self.assertEqual(self.call('collaboration')['consultation'],'invalid')
        self.send.side_effect=RuntimeError('secret');self.assertFalse(run(2));run(2)
        self.assertEqual(self.call('collaboration')['consultation'],'failed')
        self.assertEqual(self.send.call_count,2)
        original=box.ask
        def pause(*args,**kwargs):
            self.set('consult',False);return original(*args,**kwargs)
        with patch.object(box,'ask',pause):self.assertFalse(run(3))
        self.assertEqual(self.send.call_count,2)
        self.set('consult',True);self.set('advisorRoute','alternate');self.assertFalse(self.call()['consult'])

    def test_local_brief(self):
        self.turn('Before consent');self.set('brief',True)
        self.assertFalse(self.call('brief').get('text'))
        for i in range(5):
            event=dict(session_id='a',turn_id=str(i),platform='desktop',user_message=f'Goal {i}')
            self.hooks['pre_llm_call'](**event)
            self.hooks['post_llm_call'](**event,assistant_response='noise\n'*200+'Pending verification\n```\nprivate snippet\n```')
        brief=self.call('brief');self.assertEqual(brief,self.call('brief'))
        self.assertEqual(brief['count'],4);self.assertLess(len(brief['text']),brief['source'])
        self.assertIn('Goal 4',brief['text']);self.assertIn('Pending verification',brief['text'])
        for s in ('Goal 0','Before consent','private snippet'):self.assertNotIn(s,brief['text'])
        self.assertFalse(self.call('brief',sid='b').get('text'));self.assertNotIn('Goal',str(self.data))
        self.assertFalse(self.call('brief',session_id='b').get('text'))
        self.set('brief',False);self.set('brief',True);self.assertFalse(self.call('brief').get('text'))
        self.send.assert_not_called()

    def test_brief_expiry(self):
        self.set('brief',True);self.turn('Tests pending')
        self.assertIn('Tests pending',self.call('brief')['text'])
        with patch.object(tb.time,'monotonic',return_value=1e15):
            self.assertFalse(self.call('brief').get('text'))

    def test_local_only_risk_never_escalates(self):
        self.set('adaptive',True);self.set('auto',True)
        for i,text in enumerate(('严禁外发，仅分析生产部署','Offline only: review deployment','本機分析，部署')):
            event=dict(session_id='a',turn_id=str(i),platform='desktop')
            hint=self.hooks['pre_llm_call'](**event,user_message=text)
            self.assertFalse(hint)
            self.hooks['post_tool_call'](**event,tool_name='patch',status='ok',result='ok')
            self.assertTrue(self.hooks['pre_tool_call'](**event,tool_name='delegate_task',args={'goal':'review'}))

    def test_strict_blocks_messages_to_running_workers(self):
        self.set('strict',True)
        gate=self.hooks['pre_tool_call']
        for action in ('spawn','continue','steer','list','stop'):
            blocked=gate(tool_name='delegate_task',session_id='a',turn_id='one',args=dict(action=action,message='private'))
            self.assertEqual(bool(blocked),action not in ('list','stop'),action)

    def test_restricted_followup_cross_registration(self):
        box=self.rpc['settings'].__self__
        for auto in (False,True):
            sid=str(auto)
            for name in ('neo','ai','delegate'):self.set(name,True,sid)
            self.set('auto',auto,sid)
            text='生产部署'+'x'*4100+'严禁外发'
            box.start(session_id=sid,turn_id='first',user_message=text,platform='desktop')
            other=tb.Toolbox(box.ctx)
            for turn,history in [('next',[]),('last',[dict(role='user',content=text),dict(role='user',content='继续')]),('again',[])]:
                event=dict(session_id=sid,turn_id=turn,user_message='继续处理' if turn=='again' else '继续',platform='desktop')
                self.assertFalse(other.start(**event,conversation_history=history))
                other.end(**event,assistant_response='Review failed.')
                other.predict({},session_id=sid);self.send.assert_not_called()
            other.start(session_id=sid,turn_id='new',user_message='Review deployment',platform='desktop')
            dispatched=[]
            for turn in ('first','next','last','again','new'):
                for action in ('spawn','continue','steer'):
                    if not tb.Toolbox(box.ctx).dependency(tool_name='delegate_task',session_id=sid,turn_id=turn,args=dict(action=action)):
                        dispatched.append((turn,action))
            self.assertEqual(dispatched,[('new',a) for a in ('spawn','continue','steer')])
        box.start(session_id='off',turn_id='first',user_message='严禁外发')
        self.assertIsNone(box.dependency(tool_name='delegate_task',session_id='off',turn_id='first',args={'goal':'review'}))

    def test_localization_is_not_local_only(self):
        self.set('adaptive',True);self.set('auto',True)
        event=dict(session_id='a',turn_id='loc',platform='desktop')
        self.hooks['pre_llm_call'](**event,user_message='请委派子代理审查本地化部署')
        self.hooks['post_tool_call'](**event,tool_name='patch',status='ok',result='{"success":true}')
        self.assertIsNone(self.hooks['pre_tool_call'](**event,tool_name='delegate_task',args={'goal':'review'}))

    def test_adaptive_ceiling(self):
        self.set('adaptive',True)
        event=dict(session_id='a',turn_id='1',platform='desktop')
        start=self.hooks['pre_llm_call']; post=self.hooks['post_tool_call']
        def cap():return self.call('collaboration')['workers']
        def run():return self.hooks['pre_tool_call'](**event,tool_name='delegate_task',args={'goal':'check'})
        start(**event,user_message='Hello');self.assertEqual(cap(),[0,0]);self.assertTrue(run())
        post(**event,tool_name='patch',status='ok',result='{"success":true}')
        self.assertEqual(cap(),[0,2]);self.assertIsNone(run())
        start(**event,user_message='Hello');self.assertEqual(cap(),[1,2])
        event['turn_id']='2';start(**event,user_message='deploy to production');self.assertEqual(cap(),[0,0])
        self.assertTrue(run())
        post(**event,tool_name='patch',status='ok',result='{"success":true}')
        self.assertEqual(cap(),[0,4])
        self.set('workerLimit',1);self.assertEqual(cap(),[0,1])
        event['turn_id']='3';start(**event,user_message='work locally, deploy to production')
        post(**event,tool_name='write_file',status='ok');self.assertTrue(run())
        event['turn_id']='4';start(**event,user_message='Check it')
        for i,status in enumerate(['error','ok','error','error']):
            post(**event,tool_name='terminal',tool_call_id=str(i),status=status)
            self.assertEqual(cap(),[0,int(i==3)])
        self.assertEqual(self.call('collaboration')['trigger'],'errors')
        self.send.assert_not_called()

    def test_incident_and_cache(self):
        self.set('advisor',True);self.set('consult',True)
        self.assertFalse(self.call()['incident']);self.assertFalse(self.call()['checkCache'])
        self.set('checkCache',True)
        self.assertEqual(self.call(name='incident',value=True),tb.DENIED)
        self.assertTrue(self.call(name='incident',value=True,expectedRoute='default')['incident'])
        self.send.return_value.text='evidence'
        def incident(turn,msg='check build'):
            event=dict(session_id='a',turn_id=str(turn),platform='desktop')
            self.hooks['pre_llm_call'](**event,user_message=msg)
            for i in ('1','1','2','3'):
                value=self.hooks['transform_tool_result'](**event,tool_call_id=i,tool_name='terminal',status='ok',
                    result='{"exit_code":1,"output":"private file"}')
                if i!='2':self.assertIsNone(value)
                elif value:self.assertIn('toolbox_check',json.loads(value))
        incident(1);self.send.assert_called_once();self.assertNotIn('private file',str(self.send.call_args))
        incident(2);self.send.assert_called_once();self.assertEqual(self.call('collaboration')['consultation'],'cached')
        self.set('checkCache',False);incident(3,'work locally');self.send.assert_called_once()
        incident(4);self.assertEqual(self.send.call_count,2)
        self.set('advisorRoute','alternate');self.assertFalse(self.call()['incident'])

    def test_stage_receipt(self):
        self.set('delegate',True);self.turn()
        event=dict(session_id='a',turn_id='one',tool_name='delegate_task')
        row=dict(task_index=0,status='completed',summary='untrusted details',exit_reason='completed',truncated=False)
        def done(call,role):
            result=self.hooks['transform_tool_result'](**event,tool_call_id=call,status='ok',
                args={'tasks':[{'goal':'Check files','toolbox_role':role}]},result=json.dumps({'results':[row]}))
            return json.loads(result)
        first=done('c1','implement');self.assertIn('toolbox_review',first)
        self.assertEqual(first,done('c1','implement'))
        token=first['toolbox_receipt']
        def gate(ctx):return self.hooks['pre_tool_call'](**event,args={'tasks':[dict(goal='verify result',context=ctx)]})
        self.assertTrue(gate('[writes:-] [toolbox-after:bad]'))
        self.assertTrue(gate('[toolbox-after:'+token+'] [writes:-]'))
        self.assertIsNone(gate('[toolbox-after:'+token+'] [writes:-] checked tests/fixture:5'))
        self.assertNotIn('toolbox_review',done('c2','review'))
        report=self.call('collaboration');self.assertEqual(report['stages'],['implement','review'])
        self.assertNotIn('untrusted details',str(report))

    def test_scope_gate(self):
        self.set('scopes',True);self.set('workerLimit',2);self.turn()
        def submit(*specs):
            tasks=[dict(goal='Check project files',context=s) for s in specs]
            return self.hooks['pre_tool_call'](session_id='a',turn_id='one',tool_name='delegate_task',args={'tasks':json.dumps(tasks)})
        for bad in ('', '[writes:src/ui]', '[writes:SRC]', '[writes:./src]', '[writes:../tmp]', '[writes:src/../lib]', '[writes:/tmp]'):
            self.assertTrue(submit('[writes:src]',bad),bad)
        self.assertEqual(self.call('collaboration')['workers'],[0,2])
        self.assertIsNone(submit('[writes:src]', '[writes:src2]'))
        self.assertFalse(self.call(sid='b')['scopes'])

    def test_isolated_state_path(self):
        ctx=self.rpc['settings'].__self__.ctx
        ctx.state.data_dir=str(ctx.state.data_dir)
        self.set('adaptive',True)
        self.assertTrue(self.call()['adaptive'])

    def test_worker_budget(self):
        self.assertEqual(self.call()['workerLimit'],-1)
        self.assertEqual(self.call(name='workerLimit',value=99),tb.DENIED)
        self.set('workerLimit',2);self.turn()
        box=self.rpc['settings'].__self__
        def spawn(args,turn='one',sid='a'):
            return tb.Toolbox(box.ctx).dependency(tool_name='delegate_task',session_id=sid,turn_id=turn,args=args)
        self.assertIsNone(spawn({'goal':'a'}))
        self.assertEqual(spawn({'tasks':[{'goal':'b'},{'goal':'c'}]})['action'],'block')
        self.assertIsNone(spawn({'action':'continue'}))
        self.assertEqual(spawn({'goal':'new'})['action'],'block')
        self.assertIsNone(spawn({'action':'stop'}))
        self.assertEqual(self.call('collaboration')['workers'],[2,2])
        self.assertIsNone(spawn({'tasks':[{'goal':'one'},{'goal':'two'}]},turn='two'))
        self.assertEqual(spawn({'goal':'extra'},turn='two')['action'],'block')
        self.set('workerLimit',0);self.assertEqual(spawn({'goal':'b'},turn='three')['action'],'block')
        self.assertIsNone(spawn({'goal':'b'},sid='other'))

    def test_serialized_batch(self):
        self.set('workerLimit',1);self.turn()
        def submit(tasks):
            return self.hooks['pre_tool_call'](session_id='a',turn_id='one',tool_name='delegate_task',args={'tasks':json.dumps(tasks)})
        self.assertIsNotNone(submit([{'goal':'Review the Linux results'},{'goal':'Review the macOS results'}]))
        self.assertIsNotNone(submit([{'goal':'a','context':'[toolbox-after:invalid]'}]))
        self.assertIsNone(submit([{'goal':'a'}]))
        self.assertEqual(self.call('collaboration')['workers'],[1,1])

    def test_role_pair(self):
        self.set('advisor',True);self.set('roles',True)
        self.call('compare',question='Why?',evidence='Linux only')
        a,b=[c.kwargs['messages'] for c in self.send.call_args_list]
        self.assertIn('Researcher',a[0]['content']);self.assertIn('Reviewer',b[0]['content'])
        self.assertEqual(a[1],b[1]);self.assertFalse(self.call(sid='other')['roles'])

    def test_independent_pair(self):
        args=dict(question='Which check?',evidence='Only Linux passed')
        self.assertFalse(self.call('compare',**args).get('available'))
        self.set('advisor',True)
        self.assertFalse(self.call('compare',sid='b',**args).get('available'))
        self.assertFalse(self.call('compare',extra='unexpected',**args).get('available'))
        self.send.assert_not_called()
        self.send.side_effect=[SimpleNamespace(text='first private opinion',model='a'),SimpleNamespace(text='second opinion',model='b')]
        res=self.call('compare',**args)
        self.assertEqual([r['model'] for r in res['opinions']],['a','b'])
        calls=[c.kwargs for c in self.send.call_args_list]
        self.assertEqual([c['task'] for c in calls],['toolbox_advisor','toolbox_advisor_alt'])
        self.assertEqual(calls[0]['messages'],calls[1]['messages'])
        self.assertIn('Only Linux passed',str(calls[1]));self.assertNotIn('first private opinion',str(calls[1]))
        self.assertNotIn('opinion',str(self.data));self.assertFalse(self.call()['consult'])

    def test_pair_partial_and_revoked(self):
        self.set('advisor',True)
        args=dict(question='q',evidence='e')
        self.send.side_effect=[RuntimeError('hidden'),SimpleNamespace(text='second',model='b')]
        result=self.call('compare',**args)['opinions']
        self.assertEqual(result,[None,{'answer':'second','model':'b'}])
        self.send.reset_mock()
        def revoke(**kw):
            self.set('advisor',False)
            return SimpleNamespace(text='discard',model='a')
        self.send.side_effect=revoke
        self.assertNotIn('opinions',self.call('compare',**args));self.send.assert_called_once()

    def test_independent_modules(self):
        self.assertNotIn('answer',self.call('advise',question='Why?',evidence='one'))
        self.set('advisor',True)
        self.assertIn('answer',self.call('advise',question='Why?',evidence='one'))
        self.assertFalse(self.call()['neo']);self.assertFalse(self.call()['delegate'])
        self.set('delegate',True)
        self.assertIn('delegate_task',self.hooks['pre_llm_call'](session_id='a',turn_id='2',platform='desktop'))
        self.assertFalse(self.hooks['pre_llm_call'](session_id='b',turn_id='2',platform='desktop'))
        self.assertNotIn('one',str(self.data))

    def test_cancel_before_dispatch(self):
        box=self.rpc['settings'].__self__
        original=box.ask
        for name in ('neo','advisor'):
            with self.subTest(name=name):
                self.set(name,True)
                def pause(*args,**kwargs):
                    self.set(name,False)
                    return original(*args,**kwargs)
                box.ask=pause
                self.send.reset_mock()
                if name=='neo':
                    self.set('ai',True); self.turn(); self.call('predict')
                else:
                    self.call('advise',question='Why?',evidence='one')
                self.send.assert_not_called()

    def test_label_keys_unique(self):
        import re
        js=(ROOT/'desktop/plugin.js').read_text().split('const labels={')[1].split('const stack=')[0]
        labels=re.findall(r'^  (\w+):\[',js,re.M)
        self.assertGreater(len(labels),30)
        self.assertEqual(len(labels),len(set(labels)))

    def test_check_cache_expiry_and_revoke(self):
        self.set('advisor',True);self.set('consult',True);self.set('checkCache',True)
        self.send.return_value.text='rollback'
        def check(i):
            return self.hooks['pre_llm_call'](session_id='a',turn_id=str(i),platform='desktop',user_message='deploy to production')
        with patch.object(tb.time,'monotonic',return_value=10):
            self.assertIn('rollback',check(1));self.assertIn('Cached',check(2))
        with patch.object(tb.time,'monotonic',return_value=310):
            self.assertNotIn('Cached',check(3))
        self.assertEqual(self.send.call_count,2)
        self.set('consult',False);self.set('consult',True);self.set('checkCache',True)
        self.assertNotIn('Cached',check(4));self.assertEqual(self.send.call_count,3)

    def test_sdk_only(self):
        js=(ROOT/'desktop/plugin.js').read_text()
        self.assertIn('COMPOSER_AREAS.underside',js)
        self.assertEqual([line.strip() for line in js.splitlines() if 'window.' in line],['const entries=window.navigation'])
        # Only these static compact-diff CSS rules may reference host markup.
        selectors=[line.strip() for line in js.splitlines() if 'data-slot' in line]
        self.assertEqual(selectors,[
            'const rules=wrap?`[data-slot="file-diff-panel"] > span.border-l-2.whitespace-pre,',
            '[data-slot="file-diff-panel"] > pre.shiki > code > .line.border-l-2.whitespace-pre {min-width:0;white-space:pre-wrap;overflow-wrap:anywhere}`:\'\''])
        for denied in ['document.', 'window.hermesDesktop','entries.currentEntry.url','querySelector','MutationObserver','innerHTML','submit(', 'plugin.direct-team']:
            self.assertNotIn(denied,js)
        self.assertNotIn('from agent.',(ROOT/'__init__.py').read_text())

if __name__=='__main__':unittest.main()