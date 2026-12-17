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
