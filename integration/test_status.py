"""Offline host contract. Run against the applied host, never a user profile."""
import asyncio
import json
from types import SimpleNamespace as NS
import time
import unittest
from unittest.mock import AsyncMock, patch

from gateway.session_controls import AuthorityConnection
from gateway.toolbox_status import snapshot, rotated
from agent.prepared_compaction import PreparedCompaction
from agent.subagents import background
from hermes_constants import hermes_home_key


class PreparedHandoff(unittest.TestCase):
    def setUp(self):
        from agent import prepared_compaction as pc, subscription_summary as sub
        self.store = {}
        self.key = pc.SAVED_SUMMARY_KEY
        self.rows = [dict(role='user', content='synthetic input ' * 200)]

        def engine():
            e = sub.AccountCompressor.__new__(sub.AccountCompressor)
            e._binding = NS(active=True, confirmed=True)
            e.api_key, e.provider, e.api_mode = 'fixture-A', sub.PROVIDER, 'codex_responses'
            e.base_url, e.model = sub.ENDPOINT, 'fixture-astra'
            e._session_id = 'synthetic-reopen'
            e.prepared_compaction = PreparedCompaction()
            e._active_compression_telemetry = {'attempt_id': 'new'}
            self.enterContext(patch.object(e, '_durable_write', side_effect=lambda op, desc, data:
                                           self.store.update(json.loads(json.dumps(data))) or True))
            self.enterContext(patch.object(e, '_durable_read', side_effect=lambda *args: (True, self.store.get(self.key))))
            return e

        self.source, self.target = engine(), engine()
        proof = self.source.prepared_origin_proof = NS(active=True, stamp=self.source._route_stamp())
        self.source.prepared_compaction._entry = pc.PreparedSummary(
            self.source._session_id, 0, 1, (pc._message_identity(self.rows[0]),),
            'checkpoint', 'body', origin_proof=proof, toolbox_proof=('old', 'gpt-6.1-terra', 'bound'))
        self.source._save_prepared_summary()
        self.assertNotIn('fixture-A', json.dumps(self.store))

    def take(self):
        return self.target._take_prepared_summary(self.rows, 0, fresh=False, provider_context=False)

    def test_same_route_reopens_and_commits_once(self):
        candidate = self.take()
        self.assertIsNotNone(candidate)
        self.assertTrue(candidate.restored)
        with patch.object(self.target, '_record_summary_success'):
            self.assertEqual(self.target._adopt_prepared_summary(candidate), 'checkpoint')
        self.assertTrue(self.target._active_compression_telemetry['prepared_summary'])
        self.assertEqual(self.target._toolbox_receipt, ('new', 'gpt-6.1-terra', 'bound'))
        self.assertIsNone(self.take())

    def test_changed_binding(self):
        self.target.api_key = 'fixture-B'
        self.assertIsNone(self.take())
        self.assertEqual(self.target._toolbox_miss, ('new', 'binding'))

    def test_other_agent_used_different_account_in_between(self):
        from copy import copy
        other = copy(self.target)
        other.api_key = 'fixture-B'
        other.prepared_origin_proof = None
        other.adopt_main_credential(other)
        self.assertIsNone(self.take())

    def test_missing_generation_proof(self):
        from agent import subscription_summary as sub
        with patch.object(sub, '_handoffs', {}):
            self.assertIsNone(self.take())
        self.assertEqual(self.target._toolbox_miss, ('new', 'binding'))

    def test_cannot_replay_saved_row(self):
        saved = self.store.copy()
        self.assertIsNotNone(self.take())
        self.store.update(saved)
        self.target.prepared_compaction = PreparedCompaction()
        self.assertIsNone(self.take())

    def test_unconfirmed_recipient(self):
        self.target._binding.confirmed = False
        self.assertIsNone(self.take())

    def test_changed_transcript(self):
        self.rows[0]['content'] = 'different history'
        self.assertIsNone(self.take())

    def test_altered_row(self):
        self.store[self.key]['body'] = 'substituted'
        self.assertIsNone(self.take())

    def test_revoked_after_take(self):
        from agent import context_compressor as cc
        candidate = self.take()
        self.assertIsNotNone(candidate)
        self.source._invalidate_binding()
        with self.assertRaises(cc.AuxiliaryExplicitCancellation):
            self.target._adopt_prepared_summary(candidate)


class PortableRoute(unittest.TestCase):
    def test_explicit_fast_group(self):
        import os
        import tempfile
        from pathlib import Path
        from hermes_cli import models
        url = 'http://127.0.0.1:4567/v1'
        cfg = {'base_url': url, 'models': ['group/example']}
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'XDG_CONFIG_HOME': root,
                'HERMES_TOOLBOX_FAST_GROUP': ''}), patch.object(models, '_get_provider_config_dict', return_value=cfg):
            path = Path(root) / 'magpie/providers.json'
            path.parent.mkdir()
            def check():
                return models.resolve_fast_mode_overrides('group/example', provider='custom', base_url=url, tier='fast')
            path.write_text(json.dumps({'groups': [{'id': 'example', 'members': ['codex/gpt-6.3-astra']}]}))
            self.assertIsNone(check())
            os.environ['HERMES_TOOLBOX_FAST_GROUP'] = 'group/example'
            self.assertEqual(check(), {'service_tier': 'priority'})
            path.write_text(json.dumps({'groups': [{'id': 'example', 'members': ['other/model']}]}))
            self.assertIsNone(check())


class Contract(unittest.TestCase):
    def setUp(self):
        self.a = NS(session_id='parent', model='gpt-6.3-astra', provider='openai-codex',
                    api_mode='codex_responses', base_url='https://chatgpt.com/backend-api/codex',
                    api_key='synthetic-private-value', _current_turn_id='one',
                    reasoning_config={'effort': 'persistent'}, context_compressor=NS(
                        prepared_compaction=PreparedCompaction(), _last_compression_telemetry=None))
        self.home = '/synthetic-profile'

    def read(self):
        result = snapshot(self.a, self.home)
        self.assertNotIn('synthetic-private-value', json.dumps(result))
        return result

    def test_wire(self):
        from tui_gateway.contracts.registry import CANONICAL_METHODS, canonical_param_problems, check_result
        contract = CANONICAL_METHODS['session.toolbox_status']
        self.assertFalse(canonical_param_problems(contract, {'session_id':'s'}))
        self.assertTrue(canonical_param_problems(contract, {'session_id':'s','foreign':True}))
        from tui_gateway.contracts.canonical import ToolboxStatus
        ToolboxStatus.model_validate(self.read())
        check_result(contract, self.read())

    def test_read_gate(self):
        authority = NS(resolve=AsyncMock(side_effect=PermissionError), agent=lambda ref: self.fail())
        with self.assertRaises(PermissionError):
            asyncio.run(AuthorityConnection.toolbox_status(NS(authority=authority, actor=object()), NS(session_id='s'),
                                                {'session_id':'s'}))

    def test_rotations(self):
        row = dict(parent_session_id='parent', _home=hermes_home_key(self.home), status='running',
                   delegation_id='secret-id', goal='synthetic-private-value')
        with patch.dict(background._records, {'id':row, 'foreign':dict(row,_home='other'),
                                              'unrelated':dict(row,parent_session_id='other')}, clear=True):
            before = self.read()['workers']
            self.assertEqual(len(before), 1)
            self.assertNotIn('secret-id', json.dumps(before))
            rotated(self.a, 'parent', 'child')
            self.a.session_id = 'child'
            self.assertEqual(self.read()['workers'], before)
            row['status'] = 'completed'
            self.assertEqual(self.read()['workers'], [])
            row['status'] = 'running'
            self.a.session_id = 'new-chat'
            self.assertEqual(self.read()['workers'], [])

    def test_committed_reuse_only(self):
        from agent.conversation_compression_telemetry import _emit_compression_attempt_telemetry as emit
        self.a._compression_attempt_id = 'sample'
        self.a.context_compressor._last_compression_telemetry = dict(attempt_id='sample', prepared_summary=True)
        for status, expected in [('refused', 0), ('committed', 1), ('committed', 1)]:
            emit(self.a, started_at=time.monotonic()-0.1, commit_status=status, split_status='none')
            self.assertEqual(self.read()['reuses'], expected)
            self.assertGreaterEqual(self.read()['compression_ms'], 99)

    def test_preparation(self):
        state = self.a.context_compressor.prepared_compaction
        self.assertEqual(self.read()['phase'], 'idle')
        state._pending = object()
        self.assertEqual(self.read()['phase'], 'running')
        state._pending = None
        state._entry = object()
        state.toolbox_reuses = 2
        state.toolbox_pass_ms = 51
        data = self.read()
        self.assertEqual((data['phase'], data['reuses'], data['pass_ms']), ('ready', 2, 51))

    def test_auto_commit_path(self):
        from agent.conversation_compression_telemetry import _emit_compression_attempt_telemetry as emit
        from hermes_constants import get_hermes_home
        self.home = get_hermes_home()
        self.a.session_id = 'auto-probe'
        self.a._compression_attempt_id = 'auto-1'
        c = self.a.context_compressor
        c._last_compression_telemetry = dict(attempt_id='auto-1',method='llm_summary')
        c._toolbox_receipt = ('auto-1','gpt-6-luna','bound')
        c._toolbox_miss = ('auto-1','none')
        for status,count in [('refused',0),('committed',1),('committed',1)]:
            emit(self.a,started_at=time.monotonic(),commit_status=status,split_status='none')
            self.assertEqual(self.read()['committed'],count)
        out = self.read()
        self.assertEqual((out['source'],out['account'],out['summary_model'],out['miss']),
                         ('auto','bound','gpt-6-luna','none'))

    def test_manual_commit_path(self):
        from gateway.session_mutation_compress import finish_compress_engine
        from hermes_constants import get_hermes_home
        self.home = get_hermes_home()
        c = self.a.context_compressor
        c._toolbox_receipt = ('manual-1','claude/claude-haiku-5-5','receipt')
        event = dict(attempt_id='manual-1',method='llm_summary',prepared_summary=True)
        pending = dict(engine_owner=NS(context_compressor=c,toolbox_event=event,owned=False))
        auth = NS(profile_id=self.home)
        done = dict(previous_target_session_id='before',target_session_id='after')
        with patch('agent.conversation_compression._notify_context_engine_compression_complete'):
            asyncio.run(finish_compress_engine(auth,pending,None))
            self.assertEqual(snapshot(None,self.home,'after')['committed'],0)
            asyncio.run(finish_compress_engine(auth,pending,done))
        out = snapshot(None,self.home,'after')
        self.assertEqual((out['source'],out['account'],out['hits']),('manual','receipt',1))

    def test_receipts(self):
        from gateway.toolbox_status import record_commit
        c = self.a.context_compressor
        c._toolbox_receipt = ('one', 'gpt-6.1-terra', 'bound')
        first = dict(attempt_id='one', method='llm_summary', prepared_summary=True)
        record_commit(c, first, self.home, 'parent', 'child', 'manual')
        record_commit(c, first, self.home, 'parent', 'child', 'manual')
        a = snapshot(None, self.home, 'child')
        self.assertEqual((a['committed'],a['hits'],a['summary_model'],a['account']), (1,1,'gpt-6.1-terra','bound'))
        authority = NS(resolve=AsyncMock(), agent=lambda ref: None, profile_id=self.home,
                       physical_target=lambda ref: 'child')
        actual = asyncio.run(AuthorityConnection.toolbox_status(NS(authority=authority, actor=object()),
                             NS(session_id='logical'), {}))
        self.assertEqual(actual, a)
        self.assertEqual(snapshot(None, '/other', 'child')['committed'],0)
        self.assertEqual(snapshot(None, self.home, 'unrelated')['committed'],0)
        second = dict(attempt_id='two', method='llm_summary', aux_model='synthetic-private-value')
        c._toolbox_miss = ('two','wait_timeout')
        record_commit(c, second, self.home, 'child', 'child', 'auto')
        b = snapshot(None, self.home, 'child')
        self.assertEqual((b['committed'],b['hits'],b['miss'],b['account'],b['summary_model']), (2,1,'wait','unknown',None))
        self.assertNotIn('synthetic-private-value',json.dumps(b))

    def test_untrusted_receipt(self):
        from gateway.toolbox_status import record_commit
        c = self.a.context_compressor
        c._toolbox_receipt = ('third', 'synthetic-private-value', 'bound')
        c._toolbox_miss = ('third', 'synthetic-private-value')
        record_commit(c,dict(attempt_id='third',method='llm_summary'),self.home,'safe','safe','manual')
        out=snapshot(None,self.home,'safe')
        self.assertIsNone(out['summary_model'])
        self.assertEqual(out['miss'],'unknown')
        self.assertNotIn('synthetic-private-value',json.dumps(out))

    def test_budget(self):
        try:
            from agent import codex_persistent_turn as pt, codex_service_tiers as tiers, model_metadata as md
        except ImportError:
            self.assertFalse(self.read()['levels'])
            return
        key = md._codex_oauth_token_fingerprint(self.a.api_key, self.a.base_url)
        with patch.dict(tiers._catalogs, {}, clear=True), patch.object(md, '_fetch_codex_oauth_context_lengths_with_source', side_effect=AssertionError):
            self.assertFalse(self.read()['levels'])
            tiers.remember_catalog(key, [{'slug':self.a.model, 'supported_reasoning_levels':['high','persistent']}])
            state = pt.PersistentTurnState(session_id='parent', turn_start=time.time()-30, turn_id=pt._turn_identity([],self.a))
            state.catalog = ('', {'budget_seconds':120, 'refresh_interval_seconds':60, 'deadline_template':'{{ deadline }}', 'instructions':'test'})
            pt._budget_update(state, state.catalog[1], time.time())
            setattr(self.a, pt.STATE_ATTR, state)
            self.assertIn('persistent', self.read()['levels'])
            self.assertIn(self.read()['remaining'], [89,90])
            state.renewal = time.time()-5
            pt._budget_update(state, state.catalog[1], time.time())
            self.assertIn(self.read()['remaining'], [114,115])
            self.a._current_turn_id = 'two'
            self.assertIsNone(self.read()['remaining'])
            self.a.api_key = 'other'
            self.assertFalse(self.read()['levels'])
            self.a.provider = 'custom'
            self.assertFalse(self.read()['levels'])


if __name__ == '__main__':
    unittest.main()
