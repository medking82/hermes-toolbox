"""Offline only. No pool, provider or network access."""
import hashlib
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from agent import toolbox_team as team
from importlib import import_module
from pathlib import Path
import sys
import depth_trial as trial


class Trial(unittest.TestCase):
    def setUp(self):
        self.parent=NS(session_id='demo',_current_turn_id='one',platform='desktop',model='gpt-6.3-astra',provider=team.CODEX)
        self.bound=(team.CODEX,self.parent.model,'fixture')
        self.parent._current_api_request_id='one:api:1'
        self.proof=NS(confirmed=True,active=True,confirmed_request='one:api:1')
        self.parent.context_compressor=NS(_binding=self.proof,api_key='fixture',_pending=None,requires_serving_proof=True)
        self.allowed=True
        self.identity=self.enterContext(patch.object(team,'identity',return_value=self.bound))
        self.enterContext(patch.object(team,'catalog',return_value={self.parent.model:False}))
        mock=patch.object(trial,'_send',return_value=NS(choices=[NS(message=NS(content='TEST'))]))
        self.send=mock.start()
        self.addCleanup(mock.stop)

    def arm(self):
        path=str(Path(__file__).resolve().parents[1]/'tests')
        with patch.object(sys,'path',[path,*sys.path]):
            plugin=import_module('test_toolbox').tb
        return trial.arm('demo','one',self.parent.model,lambda:self.allowed,plugin,
                         expected=hashlib.sha256(b'fixture').digest())

    def test_same_turn_rearm_and_wrong_fix(self):
        self.send.side_effect=[NS(choices=[NS(message=NS(content=x))]) for x in ['EDIT <= 5','TEST','DONE']*4]
        def run():
            result=self.arm()()
            self.assertTrue(all(r['verified'] and not r['correct'] for r in result))
            with self.assertRaises(PermissionError): self.arm()()
        self.invoke(run)
        self.assertEqual(self.send.call_count,12)

    def test_no_catalog_or_child(self):
        self.parent._parent_session_id='other'
        with self.assertRaises(PermissionError): self.invoke(self.arm)
        self.parent._parent_session_id=None
        with patch.object(team,'catalog',return_value={}):
            with self.assertRaises(PermissionError): self.invoke(lambda:self.arm()())
        self.send.assert_not_called()

    def test_revoke_during_catalog(self):
        def revoke(*args):
            self.allowed=False
            return {self.parent.model:False}
        with patch.object(team,'catalog',side_effect=revoke):
            with self.assertRaises(PermissionError): self.invoke(lambda:self.arm()())
        self.send.assert_not_called()

    def invoke(self,fn):
        return team.run_hooks(self.parent,fn)

    def test_no_live_parent(self):
        with self.assertRaises(PermissionError): self.arm()
        self.identity.assert_not_called()
        self.send.assert_not_called()

    def test_wrong_or_stale_proof(self):
        for field,value in [('confirmed_request','previous'),('active',False),('confirmed',False)]:
            with patch.object(self.proof,field,value):
                with self.assertRaises(PermissionError): self.invoke(lambda:self.arm()())
        self.send.assert_not_called()

    def test_real_compressor_receipt(self):
        import httpx
        from agent import subscription_summary as sub
        engine=sub.AccountCompressor.__new__(sub.AccountCompressor)
        engine._binding=NS(active=True)
        agent=self.parent
        engine.api_key=agent.api_key='fixture'
        engine.model=agent.model
        engine.provider=agent.provider
        engine.api_mode=agent.api_mode='codex_responses'
        engine.base_url=agent.base_url=sub.ENDPOINT
        agent.context_compressor=engine
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200))) as client, \
             patch.object(sub.codex_headers,'codex_account_headers',return_value={'ChatGPT-Account-ID':'test'}):
            for ident,account in [('old','test'),('wrong','other'),('one:api:1','test')]:
                engine.begin_main_request(agent,ident)
                engine.watch_client(NS(_client=client))
                client.post(sub.ENDPOINT+'/responses',headers={'authorization':'Bearer fixture','ChatGPT-Account-ID':account})
                engine.finish_main_request(agent,ident,'response')
                if ident!='one:api:1':
                    with self.assertRaises(PermissionError): self.invoke(self.arm)
                    self.send.assert_not_called()
            self.assertEqual(engine._binding.confirmed_request,'one:api:1')
            self.invoke(lambda:self.arm()())
            self.assertEqual(self.send.call_count,24)

    def test_bound_hook_does_not_forward_history_or_repeat(self):
        with patch.object(sys,'path',[str(Path(__file__).resolve().parents[1]/'tests'),*sys.path]):
            plugin=import_module('test_toolbox').tb
        hooks={}
        receipts=[]
        trial.register_once(NS(register_hook=hooks.__setitem__),plugin,'demo',self.parent.model,lambda:self.allowed,receipts.append)
        hook=hooks['pre_llm_call']
        event=dict(platform='desktop',session_id='demo',turn_id='one',model=self.parent.model,
                   user_message='PRIVATE_PROMPT',conversation_history=['PRIVATE_HISTORY'])
        team.run_hooks(self.parent,hook,**dict(event,session_id='another'))
        self.send.assert_not_called()
        self.assertIsNone(team.run_hooks(self.parent,hook,**event))
        self.send.assert_not_called()
        post=hooks['post_api_request']
        post(**event,api_request_id='one:api:1',provider=team.CODEX,response_model=self.parent.model)
        post(**event,api_request_id='one:api:1',provider=team.CODEX,response_model=self.parent.model)
        self.parent._current_turn_id='two'
        team.run_hooks(self.parent,hook,**dict(event,turn_id='two'))
        self.assertEqual(len(receipts),1)
        self.assertEqual(len(receipts[0]),4)
        self.assertEqual(self.send.call_count,24)
        self.assertNotIn('PRIVATE_',str(self.send.call_args_list))

    def test_unpatched_host_observed_request(self):
        with patch.object(sys,'path',[str(Path(__file__).resolve().parents[1]/'tests'),*sys.path]):
            plugin=import_module('test_toolbox').tb
        del self.proof.confirmed_request
        for case in ['missing','wrong','replaced','valid']:
            with self.subTest(case=case):
                hooks={}
                receipts=[]
                self.send.reset_mock()
                trial.register_once(NS(register_hook=hooks.__setitem__),plugin,'demo',self.parent.model,lambda:self.allowed,receipts.append)
                event=dict(session_id='demo',turn_id='one',platform='desktop',model=self.parent.model)
                team.run_hooks(self.parent,hooks['pre_llm_call'],**event)
                engine=self.parent.context_compressor
                engine._binding=self.proof
                engine._pending=observed=NS(request='one:api:1',binding=self.proof,model=self.parent.model,wire=None)
                event.update(provider=team.CODEX,api_request_id=observed.request)
                if case!='missing': hooks['pre_api_request'](**event)
                observed.wire=case!='wrong'
                engine._pending=None
                if case=='replaced': engine._binding=NS(active=True,confirmed=True)
                hooks['post_api_request'](**event,response_model=self.parent.model)
                self.assertEqual(self.send.call_count,24 if case=='valid' else 0)
                self.assertEqual(len(receipts),1)

    def test_account_switched_before_first_response(self):
        hooks={}
        receipts=[]
        with patch.object(sys,'path',[str(Path(__file__).resolve().parents[1]/'tests'),*sys.path]):
            plugin=import_module('test_toolbox').tb
        trial.register_once(NS(register_hook=hooks.__setitem__),plugin,'demo',self.parent.model,lambda:self.allowed,receipts.append)
        event=dict(session_id='demo',turn_id='one',platform='desktop',model=self.parent.model)
        team.run_hooks(self.parent,hooks['pre_llm_call'],**event)
        self.identity.return_value=(*self.bound[:2],'other')
        self.parent.context_compressor.api_key='other'
        hooks['post_api_request'](**event,api_request_id='one:api:1',provider=team.CODEX,response_model=self.parent.model)
        self.assertEqual(receipts,[{'status':'stopped'}])
        self.assertGreaterEqual(self.identity.call_count,2)
        self.send.assert_not_called()

    def test_limit_and_replay(self):
        def run():
            execute=self.arm()
            result=execute()
            self.assertEqual([r['requests'] for r in result],[6]*4)
            self.assertFalse(any(r['correct'] for r in result))
            with self.assertRaises(PermissionError): execute()
        self.invoke(run)
        self.assertEqual(self.send.call_count,24)
        for call in self.send.call_args_list:
            self.assertEqual(call.args[1],self.parent.model)
            self.assertNotIn('demo',str(call.args[2]))
            self.assertFalse(call.kwargs['binding'].active)

    def test_expired(self):
        execute=self.invoke(self.arm)
        with self.assertRaises(PermissionError): execute()
        self.send.assert_not_called()

    def test_switch_or_revoke(self):
        for change in ('key','consent','turn'):
            self.allowed=True
            self.identity.return_value=self.bound
            self.parent._current_turn_id='one'
            def run():
                execute=self.arm()
                if change=='key': self.identity.return_value=(*self.bound[:2],'other')
                elif change=='consent': self.allowed=False
                else: self.parent._current_turn_id='new'
                with self.assertRaises(PermissionError): execute()
            self.invoke(run)
        self.send.assert_not_called()

    def test_wire_revocation_and_no_fallback(self):
        def reject(*args,binding,**kwargs):
            self.allowed=False
            self.assertFalse(binding.active)
            raise RuntimeError('sensitive transport failure')
        self.send.side_effect=reject
        with self.assertRaisesRegex(RuntimeError,'^Trial stopped'):
            self.invoke(lambda:self.arm()())
        self.assertEqual(self.send.call_count,1)

    def test_hidden_acceptance(self):
        self.send.side_effect=[NS(choices=[NS(message=NS(content=x))]) for x in ['EDIT <= 4','TEST','DONE']*4]
        result=self.invoke(lambda:self.arm()())
        self.assertTrue(all(r['correct'] and r['verified'] for r in result))
        self.assertEqual(self.send.call_count,12)
        self.assertIn('counterexample',str(self.send.call_args_list[8].args[2]))
        self.assertNotIn('fixture',str(result))
