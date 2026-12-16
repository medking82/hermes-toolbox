"""Offline tests against the real request selection hook, never a provider."""
from copy import deepcopy
import importlib.util
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent.conversation_loop import _apply_context_engine_selection


def transcript():
    rows=[dict(role='system',content='Keep the original constraints.')]
    for i in range(6):
        key=f'call-{i}'
        rows.extend([dict(role='user',content='Keep request '+key),
                     dict(role='assistant',content='',tool_calls=[dict(id=key,type='function',function={'name':'read_file','arguments':'{}'})]),
                     dict(role='tool',tool_call_id=key,content='A'*6000),
                     dict(role='assistant',content='Reply '+key)])
    return rows


class Engine(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location('fixture_compact',Path(__file__).resolve().parents[1]/'compact.py')
        assert spec and spec.loader
        self.module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.engine=self.module.LocalContextEngine()
        self.engine.update_model('fixture',10000)

    def test_host_policy_is_opt_in_and_has_no_local_dispatch(self):
        self.assertEqual(self.engine.subscription_summary_policy, 'same-account-v1')
        rows = transcript()
        self.assertIs(self.engine.compress(rows, force=True), rows)

    def test_prepare_then_recheck(self):
        rows=transcript();original=deepcopy(rows)
        with patch('socket.socket.connect',side_effect=AssertionError('offline only')):
            self.engine.on_turn_complete(rows)
            agent=SimpleNamespace(session_id='fixture',context_compressor=self.engine)
            selected=_apply_context_engine_selection(agent,rows,rows,rows[-4],logger=logging.getLogger('test'))
        self.assertEqual(rows,original)
        self.assertLess(len(str(selected)),len(str(rows))-5000)
        self.assertEqual(rows[-6:],selected[-6:]);self.assertEqual(rows[:4],selected[:4])
        self.assertEqual([m.get('tool_call_id') for m in rows],[m.get('tool_call_id') for m in selected])
        self.assertEqual(selected,self.engine.select_context(rows,budget_tokens=10000))
        self.assertIsNone(self.engine.select_context(rows,budget_tokens=0))
        self.assertIsNone(self.engine.select_context(rows,budget_tokens=1000000))
        rows[7]['content']='changed'+rows[7]['content']
        self.assertEqual(self.engine.select_context(rows,budget_tokens=10000)[7],rows[7])
        self.assertNotIn('A'*100,repr(vars(self.engine)))
        self.assertEqual(self.engine.compress(rows,force=True),rows)
        self.engine.on_session_reset();self.assertEqual(self.engine.get_status()['prepared'],0)

    def test_unique_results_share_only_complete_lines(self):
        rows=transcript()
        for i,row in enumerate(rows):
            if row['role']=='tool':
                row['content']='identity '+str(i)+'\n'+('same build diagnostic\n'*220)+'exit '+str(i)
        self.engine.on_turn_complete(rows)
        output=self.engine.select_context(rows,budget_tokens=10000)
        self.assertIsNotNone(output)
        self.assertIn('identity 7',output[7]['content']);self.assertIn('exit 7',output[7]['content'])
        self.assertNotIn('same build diagnostic',output[7]['content'])
        self.assertEqual(output[3],rows[3]);self.assertEqual(output[-6:],rows[-6:])
        rows[7]['content']=rows[7]['content'].replace('same build diagnostic','unique diagnostic',1)
        changed=self.engine.select_context(rows,budget_tokens=10000)
        self.assertIn('unique diagnostic',changed[7]['content'])
        self.assertNotIn('same build diagnostic',repr(vars(self.engine)))

    def test_unique_logs_keep_exceptions_and_run_counts(self):
        rows=transcript()
        for i,row in enumerate(rows):
            if row['role']=='tool':
                row['content']=f'start {i}\n'+f'poll {i}\n'*600+'ERROR 19\n'+f'poll {i}\n'*401+f'exit {i}'
        original=deepcopy(rows)
        self.assertIsNone(self.engine.select_context(rows,budget_tokens=100000))
        out=self.engine.select_context(rows,budget_tokens=10000)
        self.assertIsNotNone(out)
        self.assertEqual(out[7]['content'],'start 7\npoll 7\n[Previous line repeated 599 more times.]\nERROR 19\npoll 7\n[Previous line repeated 400 more times.]\nexit 7')
        self.assertEqual(rows,original);self.assertEqual(out[-6:],rows[-6:])

    def test_prepared_log_offsets_are_revalidated(self):
        rows=transcript()
        for i,row in enumerate(rows):
            if row['role']=='tool':
                row['content']=f'start {i}\n'+f'unique poll {i}\n'*800+f'exit {i}'
        with patch.object(self.module,'groupby',side_effect=AssertionError('premature log scan')):
            self.engine.on_turn_complete(rows)
            self.assertIsNone(self.engine.select_context(rows,budget_tokens=1000000))
        self.assertEqual(self.engine.get_status()['prepared_logs'],0)
        cold=self.module.LocalContextEngine();cold.update_model('fixture',10000)
        expected=cold.select_context(rows,budget_tokens=10000)
        self.assertEqual(expected,self.engine.select_context(rows,budget_tokens=10000))
        self.assertNotIn('unique poll',repr(vars(self.engine)))
        self.engine.on_turn_complete(rows)
        with patch.object(self.module,'groupby',side_effect=AssertionError('repeated scan')):
            self.assertEqual(expected,self.engine.select_context(rows,budget_tokens=10000))
        rows[7]['content']=rows[7]['content'].replace('unique poll','UNIQUE FAIL',1)
        changed=self.engine.select_context(rows,budget_tokens=10000)
        self.assertIn('UNIQUE FAIL',changed[7]['content'])
        self.assertEqual(changed,cold.select_context(rows,budget_tokens=10000))
        self.engine.on_session_reset();self.assertEqual(self.engine.get_status()['prepared_logs'],0)

    def test_no_elision_without_equal_source(self):
        rows=transcript()
        for i,row in enumerate(rows):
            if row['role']=='tool':row['content']+=str(i)
        self.assertIsNone(self.engine.select_context(rows,budget_tokens=10000))
        self.engine.update_from_response({'prompt_tokens':8700,'completion_tokens':100,'total_tokens':8800})
        self.assertEqual(self.engine.last_prompt_tokens,8700)
        self.assertFalse(self.engine.should_compress())
        self.assertEqual(self.engine.clone_for_agent().get_status()['prepared'],0)


if __name__=='__main__':
    unittest.main()
