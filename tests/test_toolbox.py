"""Offline contracts for the single catalog package; no provider traffic."""
import importlib.util
import json
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('toolbox', ROOT/'__init__.py')
assert spec and spec.loader
tb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tb)


class Contract(unittest.TestCase):
    def setUp(self):
        self.rpc, self.hooks, self.tasks = {}, {}, {}
        self.send = Mock(return_value=SimpleNamespace(text='How can I reproduce this?',model='fixture'))
        self.data = {}
        ctx = SimpleNamespace(state=SimpleNamespace(get=self.data.get,set=self.data.__setitem__),
            register_rpc=self.rpc.__setitem__,register_hook=self.hooks.__setitem__,
            llm=SimpleNamespace(complete=self.send),
            register_auxiliary_task=lambda key,**opts:self.tasks.update({key:opts}))
        tb.register(ctx)

    def call(self, method='settings', sid='a', **kw):
        return self.rpc[method](kw,session_id=sid)

    def set(self, name, value, sid='a'):
        self.assertEqual(self.call(sid=sid,name=name,value=value)[name],value)

    def turn(self, text='Build failed.', sid='a', turn='one'):
        event=dict(session_id=sid,turn_id=turn,platform='desktop')
        self.hooks['pre_llm_call'](**event)
        self.hooks['post_llm_call'](**event,assistant_response=text)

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

    def test_sdk_only(self):
        js=(ROOT/'desktop/plugin.js').read_text()
        self.assertIn('COMPOSER_AREAS.underside',js)
        self.assertEqual([line.strip() for line in js.splitlines() if 'window.' in line],['const entries=window.navigation'])
        for denied in ['document.', 'window.hermesDesktop','entries.currentEntry.url','data-slot','MutationObserver','innerHTML','submit(', 'plugin.direct-team']:
            self.assertNotIn(denied,js)
        self.assertNotIn('from agent.',(ROOT/'__init__.py').read_text())

if __name__=='__main__':unittest.main()