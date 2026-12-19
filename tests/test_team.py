"""Offline contracts for same-subscription collaboration (team.py); no provider traffic."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hermes_toolbox_t', ROOT / '__init__.py', submodule_search_locations=[str(ROOT)])
pkg = importlib.util.module_from_spec(spec)
sys.modules['hermes_toolbox_t'] = pkg
spec.loader.exec_module(pkg)
team = sys.modules['hermes_toolbox_t.team']

CODEX_CAT = {'gpt-6.3-astra': True, 'gpt-6.2-sol': True, 'gpt-6.1-terra': True, 'gpt-6.0-terra': True,
             'gpt-6.1-terra-1m': True, 'gpt-6-luna': False}
CLAUDE_CAT = {'claude-mythos-5-2': False, 'claude-fable-5-2': False, 'claude-opus-5-5': False,
              'claude-sonnet-5-5': False, 'claude-sonnet-5-0': False, 'claude-haiku-5-5': False}
MAGPIE_CAT = {'codex/gpt-6.3-astra': False, 'codex/gpt-6.2-sol': False, 'codex/gpt-6.1-terra': False,
              'claude/claude-opus-5-5': False, 'claude/claude-sonnet-5-5': False, 'claude/claude-haiku-5-5': False,
              'claude/claude-mythos-5-2': False}


class State(dict):
    def set(self, k, v):
        self[k] = json.loads(json.dumps(v))


class Routing(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(team.classify('openai-codex', 'gpt-6.2-sol'), ('openai-codex', 'sol'))
        self.assertEqual(team.classify('anthropic', 'claude-opus-5-5'), ('anthropic', 'opus'))
        self.assertEqual(team.classify('magpie', 'claude/claude-sonnet-5-5'), ('anthropic', 'sonnet'))
        self.assertEqual(team.classify('custom', 'group/athena'), ('openai-codex', None))
        for bad in (('nous', 'upstage/solar'), ('magpie', 'deepseek/deepseek-v4-pro'), ('openai-codex', 'gpt-6-beta')):
            self.assertIsNone(team.classify(*bad), bad)

    def test_tier_above(self):
        pick = team.pick
        self.assertEqual(pick('openai-codex', 'gpt-6.1-terra', 'advise', CODEX_CAT), 'gpt-6.2-sol')
        self.assertEqual(pick('openai-codex', 'gpt-6.2-sol', 'advise', CODEX_CAT), 'gpt-6.3-astra')
        self.assertEqual(pick('openai-codex', 'gpt-6.3-astra', 'advise', CODEX_CAT), 'gpt-6.3-astra', 'Astra asks Astra')
        self.assertEqual(pick('anthropic', 'claude-sonnet-5-5', 'advise', CLAUDE_CAT), 'claude-opus-5-5')
        self.assertEqual(pick('anthropic', 'claude-opus-5-5', 'advise', CLAUDE_CAT), 'claude-mythos-5-2')
        self.assertEqual(pick('anthropic', 'claude-mythos-5-2', 'advise', CLAUDE_CAT), 'claude-fable-5-2', 'peer first')
        no_mythos = {k: v for k, v in CLAUDE_CAT.items() if 'mythos' not in k}
        self.assertEqual(pick('anthropic', 'claude-opus-5-5', 'advise', no_mythos), 'claude-fable-5-2')
        with self.assertRaises(team.Unavailable):  # no tier skipping
            pick('anthropic', 'claude-haiku-5-5', 'advise', {'claude-haiku-5-5': False, 'claude-opus-5-5': False})

    def test_worker_roles_newest_same_subscription(self):
        pick = team.pick
        self.assertEqual(pick('openai-codex', 'gpt-6.3-astra', 'research', CODEX_CAT), 'gpt-6.1-terra', 'newest, no -1m variant')
        self.assertEqual(pick('openai-codex', 'gpt-6.3-astra', 'analyze', CODEX_CAT), 'gpt-6.2-sol')
        self.assertEqual(pick('anthropic', 'claude-opus-5-5', 'research', CLAUDE_CAT), 'claude-haiku-5-5')
        self.assertEqual(pick('anthropic', 'claude-opus-5-5', 'implement', CLAUDE_CAT), 'claude-sonnet-5-5')
        self.assertEqual(pick('openai-codex', 'gpt-6.2-sol', 'review', CODEX_CAT), 'gpt-6.2-sol', 'review = main')
        with self.assertRaises(team.Unavailable):
            pick('openai-codex', 'gpt-7-sol', 'review', CODEX_CAT)

    def test_magpie_keeps_prefix_and_family(self):
        pick = team.pick
        self.assertEqual(pick('magpie', 'claude/claude-opus-5-5', 'research', MAGPIE_CAT), 'claude/claude-haiku-5-5')
        self.assertEqual(pick('magpie', 'codex/gpt-6.2-sol', 'research', MAGPIE_CAT), 'codex/gpt-6.1-terra')
        self.assertEqual(pick('magpie', 'group/athena', 'advise', MAGPIE_CAT), 'codex/gpt-6.3-astra')
        self.assertEqual(pick('magpie', 'group/themis', 'advise', MAGPIE_CAT), 'claude/claude-mythos-5-2')
        self.assertEqual(pick('magpie', 'group/themis', 'research', MAGPIE_CAT), 'claude/claude-haiku-5-5')


def agent(**kw):
    base = dict(session_id='s1', provider='openai-codex', model='gpt-6.2-sol', _delegate_depth=0,
                _persist_disabled=False, valid_tool_names={'subscription_team', 'delegate_task'})
    base.update(kw)
    return SimpleNamespace(**base)


class Surface(unittest.TestCase):
    def setUp(self):
        self.ctx = SimpleNamespace(state=State())
        self.team = team.Team(self.ctx)
        self.live = agent()
        patches = [patch.object(team, 'live_parent', lambda sid: self.live if sid == 's1' else None),
                   patch.object(team, 'session_agent', lambda sid: self.live if sid == 's1' else None),
                   patch.object(team, 'conversation_key', lambda a=None, sid='': 'conv1' if a is not None else sid)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def control(self, **kw):
        return self.team.control(kw, session_id='s1')

    def test_switches_default_off_and_no_hint(self):
        r = self.control()
        self.assertEqual((r['moa'], r['delegate']), (False, False))
        self.assertTrue(r['route']['eligible'])
        self.assertEqual(r['route']['roles']['research'], {'families': ['terra'], 'model': None})
        self.assertEqual(self.team.hint('s1'), '', 'switches off -> nothing injected')

    def test_profile_default_applies_until_the_chat_sets_its_own(self):
        r = self.control(name='moa', value=True, scope='profile')
        self.assertEqual((r['defaults'], r['moa'], r['delegate']), ({'moa': True, 'delegate': False, 'jev': False}, True, False))
        self.assertIn('role=advise', self.team.hint('s1'), 'a chat with no record follows the profile default')
        self.control(name='moa', value=False)
        self.assertFalse(self.control()['moa'], 'the chat\'s own switch wins')
        self.assertTrue(self.control()['defaults']['moa'])
        self.assertEqual(self.team.flags(''), {'moa': False, 'delegate': False, 'jev': False}, 'no conversation, no team')
        self.assertEqual(self.control(name='moa', value=True, scope='all')['error'], 'invalid')

    def test_tool_surface_follows_the_profile_default(self):
        def registered(state):
            seen = {}
            ctx = SimpleNamespace(state=state, register_rpc=lambda *a, **k: None,
                                  register_tool=lambda **k: seen.update(k),
                                  register_hook=lambda *a, **k: None)
            team.register(ctx)
            return seen['toolset'], tuple(seen['default_platforms'])
        self.assertEqual(registered(State()), ('desktop_ui', ('desktop',)))
        self.assertEqual(registered(State({team.DEFAULT_KEY: {'delegate': True}})), ('subscription_team', ()))

    def test_hint_follows_switches(self):
        self.control(name='moa', value=True)
        hint = self.team.hint('s1')
        self.assertIn('role=advise', hint)
        self.assertNotIn('implement for bounded edits', hint)
        self.control(name='delegate', value=True)
        self.assertIn('implement for bounded edits', self.team.hint('s1'))
        for banned in ('grants no tools', 'Continue locally', 'Keep the answer concise'):
            self.assertNotIn(banned, self.team.hint('s1'))
        self.assertEqual(self.control(name='moa', value='yes')['error'], 'invalid')
        self.live = agent(provider='nous', model='upstage/solar')
        self.assertEqual(self.team.hint('s1'), '', 'non-subscription route gets no hint')

    def test_hint_said_once_until_switches_change_or_compaction(self):
        self.control(name='moa', value=True)
        first = self.team.hint('s1', [{'role': 'user', 'content': 'hi'}])
        self.assertIn('role=advise', first)
        seen = [{'role': 'user', 'content': 'hi', 'api_content': 'hi\n\n' + first}, {'role': 'assistant', 'content': 'ok'},
                {'role': 'user', 'content': 'next'}]
        self.assertEqual(self.team.hint('s1', seen), '', 'already in the transcript')
        parts = [{'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}, {'type': 'text', 'text': first}]}]
        self.assertEqual(self.team.hint('s1', parts), '', 'multimodal rows count too')
        self.assertEqual(self.team.hint('s1', [{'role': 'user', 'content': 'summary of earlier work'}]), first,
                         'compaction dropped it: say it again')
        self.control(name='delegate', value=True)
        both = self.team.hint('s1', seen)
        self.assertIn('implement for bounded edits', both, 'switch change is announced')
        seen.append({'role': 'user', 'content': 'x', 'api_content': 'x\n\n' + both})
        self.assertEqual(self.team.hint('s1', seen), '')
        self.control(name='moa', value=False); self.control(name='delegate', value=False)
        self.assertEqual(self.team.hint('s1', seen), team.HINT_OFF)
        seen.append({'role': 'user', 'content': 'y', 'api_content': 'y\n\n' + team.HINT_OFF})
        self.assertEqual(self.team.hint('s1', seen), '', 'off is said once')
        self.assertEqual(self.team.hint('s1', [{'role': 'user', 'content': 'fresh chat'}]), '', 'never on: nothing')

    def test_invoke_gating_and_success(self):
        call = lambda role, tasks: json.loads(self.team.invoke({'role': role, 'tasks': tasks}, session_id='s1'))
        self.assertIn('not enabled', call('advise', [{'goal': 'q'}])['error'])
        self.control(name='moa', value=True)
        self.assertIn('exactly one task', call('advise', [{'goal': 'a'}, {'goal': 'b'}])['error'])
        self.assertIn('not enabled', call('research', [{'goal': 'x'}])['error'], 'delegation switch is separate')
        with patch.object(team, 'run', lambda a, role, tasks: json.dumps({'advisor': 'gpt-6.3-astra', 'guidance': 'g'})):
            self.assertEqual(call('advise', [{'goal': 'why?'}])['advisor'], 'gpt-6.3-astra')
        with patch.object(team, 'run', side_effect=team.Unavailable('Codex allowance unavailable or unknown')):
            err = call('advise', [{'goal': 'why?'}])['error']
        self.assertIn('allowance', err)
        activity = self.control()['activity']
        self.assertEqual([(a['role'], a['ok']) for a in activity], [('advise', True), ('advise', False)])
        self.assertEqual(activity[0]['model'], 'gpt-6.3-astra')

    def test_run_validates_and_binds_route(self):
        rt = dict(provider='openai-codex', model='gpt-6.2-sol', api_key='k', base_url=team.ENDPOINTS['openai-codex'],
                  api_mode='codex_responses')
        seen = {}
        with patch.object(team, 'runtime', lambda a: dict(rt)), \
             patch.object(team, 'catalog', lambda r, **kw: CODEX_CAT), \
             patch.object(team, 'validate_route', lambda role, exp: seen.setdefault('route', (role, exp))), \
             patch.object(team, 'delegate', lambda a, r, model, role, tasks, fast: json.dumps({'model': model, 'fast': fast})), \
             patch('agent.subagents.tuning.task_service_tier', lambda w, c, a: {'request_overrides': {'tier': w}}):
            out = json.loads(team.run(self.live, 'research', [{'goal': 'find tests'}]))
        self.assertEqual(out, {'model': 'gpt-6.1-terra', 'fast': {'tier': 'fast'}})
        self.assertEqual(seen['route'], ('research', {'provider': 'openai-codex', 'model': 'gpt-6.1-terra',
                                                      'fallback_providers': [], 'service_tier': 'fast'}))


class Compression(unittest.TestCase):
    def test_summary_model_same_subscription_cheapest(self):
        self.assertEqual(team.summary_model('openai-codex', 'gpt-6.3-astra', CODEX_CAT), 'gpt-6.1-terra')
        self.assertEqual(team.summary_model('anthropic', 'claude-opus-5-5', CLAUDE_CAT), 'claude-haiku-5-5')
        self.assertEqual(team.summary_model('magpie', 'claude/claude-opus-5-5', MAGPIE_CAT), 'claude/claude-haiku-5-5')
        self.assertEqual(team.summary_model('custom', 'group/athena', MAGPIE_CAT), 'codex/gpt-6.1-terra')
        self.assertIsNone(team.summary_model('nous', 'upstage/solar', CODEX_CAT))
        self.assertIsNone(team.summary_model('anthropic', 'claude-opus-5-5', {'claude-opus-5-5': False}), 'no haiku -> official')

    def setUp(self):
        from agent.context_compressor import ContextCompressor
        self.cc = ContextCompressor.__new__(ContextCompressor)
        self.cc.summary_model = ''
        self.live = agent(provider='openai-codex', model='gpt-6.3-astra', context_compressor=self.cc)
        self.team = team.Team(SimpleNamespace(state=State()))
        rt = dict(provider='openai-codex', model='gpt-6.3-astra', api_key='k', base_url='u', api_mode='codex_responses')
        for p in (patch.object(team, 'live_parent', lambda sid: self.live), patch.object(team, 'runtime', lambda a: dict(rt)),
                  patch.object(team, 'catalog', lambda r, **kw: CODEX_CAT),
                  patch('hermes_cli.config.load_config_readonly', lambda: self.cfg)):
            p.start()
            self.addCleanup(p.stop)
        self.cfg = {}

    def turn(self):
        self.team.turn_started('s1')
        for t in list(__import__('threading').enumerate()):
            if t.name == 'toolbox-catalog':
                t.join(2)

    def test_sets_summary_model_after_background_catalog(self):
        self.turn()
        self.assertEqual(self.team.summaries['s1']['state'], 'loading')
        self.assertEqual(self.cc.summary_model, '', 'first turn never blocks on the catalog')
        self.turn()
        self.assertEqual(self.cc.summary_model, 'gpt-6.1-terra')
        self.assertEqual(self.team.summaries['s1']['model'], 'gpt-6.1-terra')

    def test_first_turn_applies_when_catalog_arrives_and_resolves_roles(self):
        class Live:  # weakref-able, like the real agent
            pass
        live = Live(); live.__dict__.update(vars(self.live)); self.live = live
        with patch.object(team, 'session_agent', lambda sid: live), \
             patch.object(team, 'conversation_key', lambda a=None, sid='': 'c'):
            self.turn()
            self.assertEqual(self.cc.summary_model, 'gpt-6.1-terra', 'no second turn needed')
            route = self.team.control({}, session_id='s1')['route']
        self.assertTrue(route['resolved'])
        self.assertEqual({k: v['model'] for k, v in route['roles'].items()},
                         {'advise': 'gpt-6.3-astra', 'research': 'gpt-6.1-terra', 'implement': 'gpt-6.1-terra',
                          'analyze': 'gpt-6.2-sol', 'review': 'gpt-6.3-astra'})

    def test_respects_user_model_and_official_fallback(self):
        self.cfg = {'auxiliary': {'compression': {'model': 'my-model'}}}
        self.turn(); self.turn()
        self.assertEqual(self.cc.summary_model, '')
        self.cfg = {}
        self.cc._summary_model_fallen_back = True
        self.turn()
        self.assertEqual(self.cc.summary_model, '', 'official main-model fallback latch wins')
        self.cc._summary_model_fallen_back = False
        self.cc.summary_model = 'user-picked'
        self.turn()
        self.assertEqual(self.cc.summary_model, 'user-picked', 'never overwrite a model Toolbox did not set')


class FastTier(unittest.TestCase):
    def make(self, **overrides):
        from agent.context_compressor import ContextCompressor
        cc = ContextCompressor.__new__(ContextCompressor)
        cc.summary_model = ''
        cc.provider = 'openai-codex'
        cc.model = 'gpt-6.3-astra'
        cc.base_url = team.ENDPOINTS['openai-codex']
        cc.api_key = 'k-token-1'
        cc.api_mode = 'codex_responses'
        cc._summary_model_fallen_back = False
        cc._last_aux_model_failure_model = None
        for k, v in overrides.items():
            setattr(cc, k, v)
        return cc

    def make_jwt(self, account_id):
        import base64
        hdr = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b'=').decode()
        body = base64.urlsafe_b64encode(
            json.dumps({'https://api.openai.com/auth': {'chatgpt_account_id': account_id}}).encode()
        ).rstrip(b'=').decode()
        return f'{hdr}.{body}.sig'

    def test_class_level_seam_covers_detached_hygiene_and_respects_guards(self):
        import copy, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            t = team.Team(SimpleNamespace(state=State()))
            t.cache_path = Path(tmp) / team.CATALOG_CACHE_FILE
            t.home_key = tmp
            rt = dict(provider='openai-codex', model='gpt-6.3-astra', api_key='k',
                      base_url=team.ENDPOINTS['openai-codex'], api_mode='codex_responses')
            aux_state = {'cfg': {}}
            with patch.object(team, '_home_key', lambda: tmp), \
                 patch.object(team, '_hermes_home_path', lambda: Path(tmp)), \
                 patch.object(team, 'runtime_from_compressor', lambda cc: dict(rt)), \
                 patch.object(team, 'account_identity', lambda p, u, k: ('acct-1', True)), \
                 patch.object(team, '_aux_compression_cfg', lambda: aux_state['cfg']), \
                 patch.object(team, 'catalog_models_only', lambda r, **kw: dict(CODEX_CAT)):
                self.assertTrue(team.install_compression_seam(t))
                try:
                    # Detached hygiene ContextCompressor (pre_llm_call never ran!)
                    cc = self.make()
                    kw = {'task': 'compression'}
                    cc._apply_summary_route(kw)
                    self.assertEqual(kw['model'], 'gpt-6.1-terra')
                    self.assertEqual(kw['extra_body'], {
                        'service_tier': 'priority',
                        'reasoning': {'enabled': False},
                    })
                    # copy.copy() prepared worker with official fallback latch stays untouched
                    worker = copy.copy(cc)
                    worker.summary_model = ''
                    worker._summary_model_fallen_back = True
                    kw_w = {'task': 'compression'}
                    worker._apply_summary_route(kw_w)
                    self.assertNotIn('extra_body', kw_w)
                    self.assertNotEqual(kw_w.get('model'), 'gpt-6.1-terra')
                    # Pinned stall fallback stays untouched
                    kw_p = {'task': 'compression'}
                    cc._apply_summary_route(kw_p, {'provider': 'x', 'model': 'y'})
                    self.assertEqual(kw_p['model'], 'y')
                    self.assertNotIn('extra_body', kw_p)
                    # route_authoritative task stays untouched
                    kw_a = {'task': 'compression:route_authoritative'}
                    cc2 = self.make()
                    cc2._apply_summary_route(kw_a)
                    self.assertNotEqual(kw_a.get('model'), 'gpt-6.1-terra')
                    # User explicit provider / base_url / model stays untouched
                    for bad_aux in ({'provider': 'openrouter'}, {'base_url': 'https://example.com/v1'}, {'model': 'm1'}):
                        aux_state['cfg'] = bad_aux
                        cc3 = self.make()
                        kw_u = {'task': 'compression'}
                        cc3._apply_summary_route(kw_u)
                        self.assertNotEqual(kw_u.get('model'), 'gpt-6.1-terra', bad_aux)
                        self.assertNotIn('extra_body', kw_u, bad_aux)
                    # Explicit reasoning_effort preserves user reasoning (no override)
                    aux_state['cfg'] = {'provider': 'auto', 'reasoning_effort': 'high'}
                    cc4 = self.make()
                    kw_r = {'task': 'compression'}
                    cc4._apply_summary_route(kw_r)
                    self.assertEqual(kw_r['model'], 'gpt-6.1-terra')
                    self.assertEqual(kw_r['extra_body'], {'service_tier': 'priority'})
                finally:
                    team.uninstall_compression_seam(tmp)

    def test_multi_profile_isolation(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp_on, tempfile.TemporaryDirectory() as tmp_off:
            t = team.Team(SimpleNamespace(state=State()))
            t.cache_path = Path(tmp_on) / team.CATALOG_CACHE_FILE
            t.home_key = tmp_on
            with patch.object(team, '_home_key', lambda: tmp_on), \
                 patch.object(team, '_hermes_home_path', lambda: Path(tmp_on)):
                self.assertTrue(team.install_compression_seam(t))
            try:
                # Another profile without Toolbox registered is a pure pass-through
                with patch.object(team, '_home_key', lambda: tmp_off):
                    cc = self.make()
                    kw = {'task': 'compression'}
                    cc._apply_summary_route(kw)
                    self.assertNotIn('model', kw)
                    self.assertNotIn('extra_body', kw)
            finally:
                team.uninstall_compression_seam(tmp_on)

    def test_token_refresh_hits_disk_catalog_cache_without_tokens(self):
        import os, stat, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            jwt1 = self.make_jwt('acct-stable-99')
            jwt2 = self.make_jwt('acct-stable-99') + 'x'
            calls = []
            def fake_models_only(rt, **kw):
                calls.append(rt['api_key'])
                return {'gpt-6.3-astra': True, 'gpt-6.1-terra': True}
            with patch.object(team, '_home_key', lambda: tmp), \
                 patch.object(team, '_hermes_home_path', lambda: Path(tmp)), \
                 patch.object(team, 'catalog_models_only', fake_models_only):
                t1 = team.Team(SimpleNamespace(state=State()))
                rt1 = dict(provider='openai-codex', model='gpt-6.3-astra', api_key=jwt1,
                           base_url=team.ENDPOINTS['openai-codex'], api_mode='codex_responses')
                m1 = t1.resolve_compression_catalog(rt1, sync_timeout=1.0)
                self.assertEqual(m1, {'gpt-6.3-astra': True, 'gpt-6.1-terra': True})
                self.assertEqual(len(calls), 1)
                # Disk cache exists, mode 0600, contains NO token
                cache_file = Path(tmp) / team.CATALOG_CACHE_FILE
                self.assertTrue(cache_file.exists())
                self.assertEqual(stat.S_IMODE(os.stat(cache_file).st_mode), 0o600)
                raw = cache_file.read_text(encoding='utf-8')
                self.assertNotIn(jwt1, raw)
                # New Team instance (restart) + rotated token (jwt2, same account_id) -> immediate disk hit
                t2 = team.Team(SimpleNamespace(state=State()))
                rt2 = dict(rt1, api_key=jwt2)
                m2 = t2.resolve_compression_catalog(rt2, sync_timeout=1.0)
                self.assertEqual(m2, {'gpt-6.3-astra': True, 'gpt-6.1-terra': True})
                self.assertEqual(len(calls), 1, 'no re-fetch on token refresh or restart')

    def test_quarantine_strips_tier_then_blocks_model_loop(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            t = team.Team(SimpleNamespace(state=State()))
            t.cache_path = Path(tmp) / team.CATALOG_CACHE_FILE
            t.home_key = tmp
            rt = dict(provider='openai-codex', model='gpt-6.3-astra', api_key='k',
                      base_url=team.ENDPOINTS['openai-codex'], api_mode='codex_responses')
            with patch.object(team, 'runtime_from_compressor', lambda cc: dict(rt)), \
                 patch.object(team, 'account_identity', lambda p, u, k: ('acct-q', False)), \
                 patch.object(team, '_aux_compression_cfg', lambda: {}), \
                 patch.object(team, 'catalog_models_only', lambda r, **kw: dict(CODEX_CAT)):
                # 1. First failure on injected model WITH service_tier -> strips tier first
                cc = self.make(summary_model='gpt-6.1-terra', _toolbox_summary='gpt-6.1-terra',
                               _summary_model_fallen_back=True,
                               _last_aux_model_failure_model='gpt-6.1-terra')
                t._last_had_tier[('acct-q', 'gpt-6.1-terra')] = True
                self.assertIsNone(t.prepare_compression(cc, {'task': 'compression'}))
                # After latch cleared, retries Terra WITHOUT service_tier
                cc_retry = self.make()
                res = t.prepare_compression(cc_retry, {'task': 'compression'})
                self.assertIsNotNone(res)
                self.assertEqual(res[0], 'gpt-6.1-terra')
                self.assertNotIn('service_tier', res[1] or {})
                # 2. Second failure -> full 30m quarantine prevents loop
                cc_retry._summary_model_fallen_back = True
                cc_retry._last_aux_model_failure_model = 'gpt-6.1-terra'
                self.assertIsNone(t.prepare_compression(cc_retry, {'task': 'compression'}))
                cc_after = self.make()
                self.assertIsNone(t.prepare_compression(cc_after, {'task': 'compression'}))

    def test_runtime_observer_probe_statuses_and_wrong_route_disables(self):
        t = team.Team(SimpleNamespace(state=State()))
        def expect():
            t.record_dispatch_expectation(
                provider='openai-codex', base_url=team.ENDPOINTS['openai-codex'],
                main_model='gpt-6.3-astra', expected_model='gpt-6.1-terra',
                account_id='acct-1', extra_body={'service_tier': 'priority', 'reasoning': {'enabled': False}},
            )
        expect()
        t.on_pre_auxiliary_call(aux_task='compression', model='gpt-6.1-terra',
                                provider='openai-codex', base_url=team.ENDPOINTS['openai-codex'])
        self.assertEqual(t.health['lastStatus'], 'ok')
        t.on_post_auxiliary_call(aux_task='compression', model='gpt-6.1-terra',
                                 provider='openai-codex', api_duration=42.5)
        self.assertEqual(t.health['lastStatus'], 'slow')
        expect()
        t.on_pre_auxiliary_call(aux_task='compression', model='gpt-6.3-astra',
                                provider='openai-codex', base_url=team.ENDPOINTS['openai-codex'])
        self.assertEqual(t.health['lastStatus'], 'bypassed')
        self.assertEqual(t.health['mismatchCount'], 1)
        expect()
        t.on_pre_auxiliary_call(aux_task='compression', model='gpt-6.1-terra',
                                provider='openrouter', base_url='https://openrouter.ai/api/v1')
        self.assertTrue(t.health['disabled'])
        self.assertEqual(t.health['seam'], 'wrong-route')

    def test_concurrent_overlapping_compressions_and_wire_fields(self):
        t = team.Team(SimpleNamespace(state=State()))
        # Two overlapping requests on the same Team instance
        t.record_dispatch_expectation(
            provider='openai-codex', base_url=team.ENDPOINTS['openai-codex'],
            main_model='gpt-6.3-astra', expected_model='gpt-6.1-terra',
            account_id='acct-1', extra_body={'service_tier': 'priority', 'reasoning': {'enabled': False}},
        )
        t.on_pre_auxiliary_call(
            aux_task='compression', model='gpt-6.1-terra',
            provider='openai-codex', base_url=team.ENDPOINTS['openai-codex'],
            api_request_id='req-1',
            request={'body': {'service_tier': 'priority', 'reasoning': {'effort': 'none'}}},
        )
        t.record_dispatch_expectation(
            provider='anthropic', base_url=team.ENDPOINTS['anthropic'],
            main_model='claude-opus-5-5', expected_model='claude-haiku-5-5',
            account_id='acct-2', extra_body=None,
        )
        t.on_pre_auxiliary_call(
            aux_task='compression', model='claude-haiku-5-5',
            provider='anthropic', base_url=team.ENDPOINTS['anthropic'],
            api_request_id='req-2',
            request={'body': {}},
        )
        self.assertFalse(t.health['disabled'], 'overlapping routes must not falsely trigger wrong-route')
        with self.assertLogs(team.log.name, level='WARNING') as cm:
            t.on_post_auxiliary_call(
                aux_task='compression', model='gpt-6.1-terra',
                provider='openai-codex', api_duration=45.2, api_request_id='req-1',
            )
        self.assertTrue(any('wire_tier=priority' in m and "wire_reasoning={'effort': 'none'}" in m for m in cm.output))
        t.on_post_auxiliary_call(
            aux_task='compression', model='claude-haiku-5-5',
            provider='anthropic', api_duration=3.1, api_request_id='req-2',
        )
        self.assertEqual(t.health['lastStatus'], 'ok')
        self.assertEqual(len(t._inflight_compressions), 0)

    def test_cold_catalog_miss_deduplicates_concurrent_fetches(self):
        import tempfile, threading
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            gate = threading.Event()
            def slow_models_only(rt, **kw):
                calls.append(1)
                gate.wait(1.0)
                return {'gpt-6.3-astra': True, 'gpt-6.1-terra': True}
            with patch.object(team, '_home_key', lambda: tmp), \
                 patch.object(team, '_hermes_home_path', lambda: Path(tmp)), \
                 patch.object(team, 'catalog_models_only', slow_models_only):
                t = team.Team(SimpleNamespace(state=State()))
                rt = dict(provider='openai-codex', model='gpt-6.3-astra', api_key='k',
                          base_url=team.ENDPOINTS['openai-codex'], api_mode='codex_responses')
                results = []
                def worker():
                    results.append(t.resolve_compression_catalog(rt, sync_timeout=2.0))
                t1 = threading.Thread(target=worker)
                t2 = threading.Thread(target=worker)
                t1.start(); t2.start()
                threading.Event().wait(0.05)
                gate.set()
                t1.join(2.0); t2.join(2.0)
                self.assertEqual(len(calls), 1, 'concurrent cold misses must share one fetch')
                self.assertEqual(results, [{'gpt-6.3-astra': True, 'gpt-6.1-terra': True}] * 2)

    def test_seam_fail_open_exception_sets_health_status(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            t = team.Team(SimpleNamespace(state=State()))
            t.cache_path = Path(tmp) / team.CATALOG_CACHE_FILE
            t.home_key = tmp
            with patch.object(team, '_home_key', lambda: tmp), \
                 patch.object(team, '_hermes_home_path', lambda: Path(tmp)):
                self.assertTrue(team.install_compression_seam(t))
                try:
                    with patch.object(t, 'prepare_compression', side_effect=RuntimeError('boom')):
                        cc = self.make()
                        kw = {'task': 'compression'}
                        cc._apply_summary_route(kw)
                    self.assertEqual(t.health['lastStatus'], 'seam-error')
                    self.assertEqual(t.health['lastError'], 'RuntimeError')
                finally:
                    team.uninstall_compression_seam(tmp)

    def test_compression_extra_body_by_provider(self):
        self.assertEqual(
            team.compression_extra_body('openai-codex', 'gpt-6.1-terra', True),
            {'service_tier': 'priority', 'reasoning': {'enabled': False}},
        )
        self.assertEqual(
            team.compression_extra_body('openai-codex', 'gpt-6-luna', False),
            {'reasoning': {'enabled': False}},
        )
        self.assertIsNone(team.compression_extra_body('anthropic', 'claude-haiku-5-5', False))
        self.assertIsNone(team.compression_extra_body('magpie', 'agy-cli/gemini-helium', False))


class PanelRoute(unittest.TestCase):
    def test_route_from_session_info_when_agent_not_resident(self):
        t = team.Team(SimpleNamespace(state=State()))
        with patch.object(team, 'session_agent', lambda sid: None), \
             patch.object(team, 'session_route', lambda sid: ('anthropic', 'claude-opus-5-5')):
            r = t.control({}, session_id='s1')
        self.assertEqual({k: v['families'] for k, v in r['route']['roles'].items()},
                         {'advise': ['mythos', 'fable'], 'research': ['haiku'],
                          'implement': ['sonnet'], 'analyze': ['sonnet'], 'review': ['main']})
        self.assertFalse(r['route']['resolved'])
        t.routes['s2'] = ('openai-codex', 'gpt-6.2-sol')
        with patch.object(team, 'session_agent', lambda sid: None), patch.object(team, 'session_route', lambda sid: None):
            r = t.control({}, session_id='s2')
        self.assertEqual(r['route']['roles']['advise']['families'], ['astra'])
        self.assertEqual(r['route']['roles']['analyze']['families'], ['sol'])


AGY_MAGPIE_CAT = {
    'agy-cli/gemini-4-carbon': False,
    'agy-cli/gemini-4-neon': False,
    'agy-cli/gemini-4-hydrogen': False,
    'agy-cli/gemini-helium': False,
}


class AgyFamily(unittest.TestCase):
    def test_classify_magpie_only_and_rejects_hydrogen(self):
        self.assertEqual(team.classify('magpie', 'agy-cli/gemini-4-neon'), ('agy-cli', 'neon'))
        self.assertEqual(team.classify('magpie', 'agy-cli/gemini-helium'), ('agy-cli', 'helium'))
        self.assertIsNone(team.classify('magpie', 'agy-cli/gemini-4-hydrogen'))
        self.assertIsNone(team.classify('agy-cli', 'gemini-4-neon'))

    def test_roles_and_summary_model(self):
        main = 'agy-cli/gemini-4-neon'
        self.assertEqual(team.pick('magpie', main, 'advise', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-carbon')
        self.assertEqual(team.pick('magpie', 'agy-cli/gemini-4-carbon', 'advise', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-carbon')
        self.assertEqual(team.pick('magpie', 'agy-cli/gemini-helium', 'advise', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-neon')
        self.assertEqual(team.pick('magpie', main, 'research', AGY_MAGPIE_CAT), 'agy-cli/gemini-helium')
        self.assertEqual(team.pick('magpie', main, 'implement', AGY_MAGPIE_CAT), 'agy-cli/gemini-helium')
        self.assertEqual(team.pick('magpie', main, 'analyze', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-neon')
        self.assertEqual(team.pick('magpie', main, 'review', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-neon')
        self.assertEqual(team.summary_model('magpie', main, AGY_MAGPIE_CAT), 'agy-cli/gemini-helium')

    def test_partial_toggle_preserves_default_inheritance(self):
        st = State({team.DEFAULT_KEY: {'moa': True, 'delegate': True}})
        t = team.Team(SimpleNamespace(state=st))
        with patch.object(team, 'session_agent', lambda sid: None), patch.object(team, 'session_route', lambda sid: None):
            t.control({'name': 'moa', 'value': False}, session_id='s-inherit')
            saved = st[team.Team.state_id('s-inherit')]
            self.assertEqual(saved, {'moa': False})
            # Changing profile default for delegate still propagates to s-inherit!
            t.control({'name': 'delegate', 'value': False, 'scope': 'profile'}, session_id='s-inherit')
            self.assertEqual(t.flags('s-inherit')['moa'], False)
            self.assertEqual(t.flags('s-inherit')['delegate'], False)


class JevGateTests(unittest.TestCase):
    def _load_gate(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('toolbox_jev_gate', Path(__file__).resolve().parent.parent / 'jev_gate.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_high_prob_injects_only_enabled_flags(self):
        gate = self._load_gate()
        seen = {}
        def fake_transport(url, headers, payload, timeout):
            seen['url'] = url
            seen['model'] = payload['model']
            seen['questions'] = list(payload['questions'].keys())
            return {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.91}}}
        out = gate.advise_turn(
            'We have contradictory evidence across two logs on a complex race condition.',
            flags={'moa': True, 'delegate': False},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=fake_transport,
        )
        self.assertEqual(seen['url'], 'http://127.0.0.1:3425/v1/systemone')
        self.assertEqual(seen['model'], 'typesafe/jev-latest')
        self.assertEqual(seen['questions'], ['need_moa_advice'])
        self.assertIn('role=advise', out)

    def test_low_prob_injects_nothing(self):
        gate = self._load_gate()
        def fake_transport(url, headers, payload, timeout):
            return {'answers': {
                'need_moa_advice': {'type': 'noul', 'noul': 0.4},
                'need_delegation': {'type': 'noul', 'noul': 0.3},
                'need_review': {'type': 'noul', 'noul': 0.2},
            }}
        out = gate.advise_turn(
            'Please check this moderately sized message with low complexity.',
            flags={'moa': True, 'delegate': True},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=fake_transport,
        )
        self.assertEqual(out, '')

    def test_error_fails_open(self):
        gate = self._load_gate()
        def boom(url, headers, payload, timeout):
            raise TimeoutError('slow')
        out = gate.advise_turn(
            'Please diagnose this complex production issue right away.',
            flags={'moa': True, 'delegate': True},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=boom,
        )
        self.assertEqual(out, '')

    def test_live_systemone_noul_shape_and_threshold(self):
        gate = self._load_gate()
        def fake_transport(url, headers, payload, timeout):
            return {
                'model': 'jev-1.14.0',
                'answers': {
                    'need_moa_advice': {'type': 'noul', 'noul': 0.85},
                    'need_delegation': {'type': 'noul', 'noul': 0.849},
                    'need_review': {'type': 'noul', 'noul': 0.2},
                },
            }
        out = gate.advise_turn(
            'Design a multi-tenant RAG migration with contradictory benchmark results.',
            flags={'moa': True, 'delegate': True},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=fake_transport,
        )
        self.assertIn('role=advise', out)
        self.assertNotIn('research/implement', out)
        self.assertNotIn('review', out)

    def test_strict_noul_validation_rejects_bad_shapes(self):
        gate = self._load_gate()
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': float('nan')}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': float('inf')}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': 1.5}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': -0.1}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': True}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': 10 ** 400}))
        self.assertIsNone(gate._extract_probability({'type': 'bool', 'noul': 0.95}))
        self.assertIsNone(gate._extract_probability({'type': 'noul', 'noul': 0.95, 'extra': 1}))
        self.assertIsNone(gate._extract_probability({'probability': 0.95}))
        self.assertIsNone(gate._extract_probability({'score': 0.95}))
        self.assertIsNone(gate._extract_probability(0.95))
        self.assertEqual(gate._extract_probability({'type': 'noul', 'noul': 0.95}), 0.95)

        def mismatched_keys(url, headers, payload, timeout):
            return {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.95}}}
        out = gate.advise_turn(
            'Design a multi-tenant RAG migration with contradictory benchmark results.',
            flags={'moa': True, 'delegate': True},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=mismatched_keys,
        )
        self.assertEqual(out, '')

    def test_gateway_resolution_and_loopback_guard(self):
        import os
        gate = self._load_gate()
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(gate.resolve_gateway(cfg_magpie={}), ('http://127.0.0.1:3425/v1', 'magpie'))
            self.assertEqual(gate.resolve_gateway(cfg_magpie={'api_key': 'cfg-k'}), ('http://127.0.0.1:3425/v1', 'cfg-k'))
            self.assertEqual(gate.resolve_gateway(base_url='http://example.com/v1'), ('', ''))
        with patch.dict(os.environ, {'MAGPIE_API_KEY': 'env-k'}, clear=True):
            self.assertEqual(gate.resolve_gateway(cfg_magpie={'api_key': 'cfg-k'}), ('http://127.0.0.1:3425/v1', 'env-k'))

    def test_sanitize_fails_closed_without_redactor(self):
        gate = self._load_gate()
        with patch.dict('sys.modules', {'agent.redact': None}):
            self.assertEqual(gate.sanitize_text('This is a long enough prompt with no redactor installed.'), '')

    def test_team_hint_dedup_and_effective_delegate_flag(self):
        calls = []
        fake_agent = SimpleNamespace(
            provider='magpie', model='codex/gpt-6.2-sol', session_id='s1',
            valid_tool_names={'subscription_team'},  # delegate_task intentionally absent
        )
        t = team.Team(SimpleNamespace(state=State({'team_default': {'moa': True, 'delegate': True, 'jev': True}})))
        def record_jev(text, eff):
            calls.append((text, eff))
            return '[Jev gate] Consider subscription_team (role=advise) if helpful.'
        t._jev_advice = record_jev
        msg = 'Analyze this complex architecture tradeoff between two storage engines.'
        with patch.object(team, 'live_parent', return_value=fake_agent):
            out1 = t.hint('s1', [], user_text=msg)
            out2 = t.hint('s1', [], user_text=msg)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], {'moa': True, 'delegate': False})
        self.assertIn('[Jev gate]', out1)
        self.assertNotIn('[Jev gate]', out2)

    def test_redact_before_truncate_no_boundary_leak(self):
        import types
        gate = self._load_gate()
        secret = 'sk-ABCDEFGHIJKLMNOPQRST123456'
        prefix = 'a' * (gate.MAX_CHARS - 8)
        raw = prefix + ' ' + secret + ' tail text here'
        fake_redact = types.ModuleType('agent.redact')
        fake_redact.redact_for_egress = lambda s, urls=True: s.replace(secret, '[REDACTED]')
        with patch.dict('sys.modules', {'agent.redact': fake_redact}):
            out = gate.sanitize_text(raw)
        self.assertNotIn('sk-ABCD', out)
        self.assertLessEqual(len(out), gate.MAX_CHARS)

    def test_mixed_valid_and_invalid_answers_reject_batch(self):
        gate = self._load_gate()
        gate._reset_breaker()
        def mixed(url, headers, payload, timeout):
            return {'answers': {
                'need_moa_advice': {'type': 'noul', 'noul': 0.95},
                'need_delegation': {'type': 'noul', 'noul': 'bad'},
                'need_review': {'type': 'noul', 'noul': 0.2},
            }}
        self.assertIsNone(gate.advise_turn_result(
            'Design a multi-tenant RAG migration with contradictory benchmark results.',
            flags={'moa': True, 'delegate': True},
            base_url='http://127.0.0.1:3425/v1',
            api_key='local-key',
            transport=mixed,
        ))

    def test_duplicate_json_keys_and_bad_gateway_urls(self):
        import json
        gate = self._load_gate()
        with self.assertRaises(ValueError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=gate._unique_object)
        self.assertEqual(gate.resolve_gateway(base_url='http://[::1/v1'), ('', ''))
        self.assertEqual(gate.resolve_gateway(base_url='http://127.0.0.1:3425/v1?x=1'), ('', ''))
        self.assertEqual(gate.resolve_gateway(base_url='http://127.0.0.1:3425/v1#frag'), ('', ''))

    def test_circuit_breaker_opens_and_resets(self):
        gate = self._load_gate()
        gate._reset_breaker()
        calls = []
        def boom(url, headers, payload, timeout):
            calls.append(1)
            raise TimeoutError('down')
        for _ in range(4):
            self.assertIsNone(gate.advise_turn_result(
                'Please diagnose this complex production issue right away.',
                flags={'moa': True, 'delegate': False},
                base_url='http://127.0.0.1:3425/v1',
                api_key='local-key',
                transport=boom,
            ))
        self.assertEqual(len(calls), gate.BREAKER_THRESHOLD)
        gate._reset_breaker()

    def test_team_hint_retries_after_none_and_reruns_on_flag_change(self):
        calls = []
        responses = [None, '', '[Jev gate] Consider subscription_team (role=advise) if helpful.']
        fake_agent = SimpleNamespace(
            provider='magpie', model='codex/gpt-6.2-sol', session_id='s2',
            valid_tool_names={'subscription_team'},
        )
        t = team.Team(SimpleNamespace(state=State({'team_default': {'moa': True, 'delegate': True, 'jev': True}})))
        def fake_jev(text, eff):
            calls.append(eff)
            return responses.pop(0)
        t._jev_advice = fake_jev
        msg = 'Analyze this complex architecture tradeoff between two storage engines.'
        with patch.object(team, 'live_parent', return_value=fake_agent):
            t.hint('s2', [], user_text=msg)  # None -> NOT cached
            t.hint('s2', [], user_text=msg)  # '' -> cached for delegate=False
            t.hint('s2', [], user_text=msg)  # dedup hit -> skipped
            fake_agent.valid_tool_names = {'subscription_team', 'delegate_task'}
            out = t.hint('s2', [], user_text=msg)  # delegate changed -> re-run
        self.assertEqual(len(calls), 3)
        self.assertIn('[Jev gate]', out)


if __name__ == '__main__':
    unittest.main()
