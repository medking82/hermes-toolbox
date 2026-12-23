"""Offline contracts for same-subscription collaboration (team.py); no provider traffic."""
import importlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hermes_toolbox_t', ROOT / '__init__.py', submodule_search_locations=[str(ROOT)])
pkg = importlib.util.module_from_spec(spec)
sys.modules['hermes_toolbox_t'] = pkg
spec.loader.exec_module(pkg)
team = sys.modules['hermes_toolbox_t.team']

import agent.account_usage  # noqa: E402,F401  (patched by name below; must be importable first)
import hermes_cli.plugin_provider_requests  # noqa: E402,F401
from agent.delegation_provider import DelegationRouteError  # noqa: E402

CODEX_CAT = {'gpt-6.3-astra': True, 'gpt-6.2-sol': True, 'gpt-6.1-terra': True, 'gpt-6.0-terra': True,
             'gpt-6.1-terra-1m': True, 'gpt-6-luna': False}
CLAUDE_CAT = {'claude-mythos-5-2': False, 'claude-fable-5-2': False, 'claude-opus-5-5': False,
              'claude-sonnet-5-5': False, 'claude-sonnet-5-0': False, 'claude-haiku-5-5': False}
MAGPIE_CAT = {'codex/gpt-6.3-astra': False, 'codex/gpt-6.2-sol': False, 'codex/gpt-6.1-terra': False,
              'claude/claude-opus-5-5': False, 'claude/claude-sonnet-5-5': False, 'claude/claude-haiku-5-5': False,
              'claude/claude-mythos-5-2': False}
AGY_MAGPIE_CAT = {'agy-cli/gemini-4-carbon': False, 'agy-cli/gemini-4-neon': False,
                  'agy-cli/gemini-4-hydrogen': False, 'agy-cli/gemini-helium': False}
MAGPIE_CFG = {'providers': {'magpie': {'base_url': 'http://127.0.0.1:3425/v1',
                                       'models': [*MAGPIE_CAT, 'group/athena', 'deepseek/deepseek-v4-pro']}},
              'delegation': {'backend': 'subscription_team'}}


class State(dict):
    def set(self, k, v):
        self[k] = json.loads(json.dumps(v))


def agent(**kw):
    base = dict(session_id='s1', provider='openai-codex', model='gpt-6.2-sol',
                valid_tool_names={'subscription_team', 'delegate_task'}, _delegation_backend='subscription_team')
    base.update(kw)
    return SimpleNamespace(**base)


def join_catalog_threads():
    for th in list(__import__('threading').enumerate()):
        if th.name == 'toolbox-catalog':
            th.join(2)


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
        with self.assertRaises(team.Unavailable):  # no tier skipping
            pick('anthropic', 'claude-haiku-5-5', 'advise', {'claude-haiku-5-5': False, 'claude-opus-5-5': False})

    def test_worker_roles_newest_same_subscription(self):
        pick = team.pick
        self.assertEqual(pick('openai-codex', 'gpt-6.3-astra', 'research', CODEX_CAT), 'gpt-6.1-terra', 'newest, no -1m variant')
        self.assertEqual(pick('openai-codex', 'gpt-6.3-astra', 'analyze', CODEX_CAT), 'gpt-6.2-sol')
        self.assertEqual(pick('openai-codex', 'gpt-6.2-sol', 'review', CODEX_CAT), 'gpt-6.2-sol', 'review = main')
        with self.assertRaises(team.Unavailable):
            pick('openai-codex', 'gpt-7-sol', 'review', CODEX_CAT)

    def test_magpie_keeps_prefix_and_family(self):
        pick = team.pick
        self.assertEqual(pick('magpie', 'claude/claude-opus-5-5', 'research', MAGPIE_CAT), 'claude/claude-haiku-5-5')
        self.assertEqual(pick('magpie', 'codex/gpt-6.2-sol', 'research', MAGPIE_CAT), 'codex/gpt-6.1-terra')
        self.assertEqual(pick('magpie', 'group/athena', 'advise', MAGPIE_CAT), 'codex/gpt-6.3-astra')
        self.assertEqual(pick('magpie', 'group/themis', 'advise', MAGPIE_CAT), 'claude/claude-mythos-5-2')

    def test_agy_family(self):
        main = 'agy-cli/gemini-4-neon'
        self.assertIsNone(team.classify('magpie', 'agy-cli/gemini-4-hydrogen'))
        self.assertEqual(team.pick('magpie', main, 'advise', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-carbon')
        self.assertEqual(team.pick('magpie', main, 'research', AGY_MAGPIE_CAT), 'agy-cli/gemini-helium')
        self.assertEqual(team.pick('magpie', main, 'analyze', AGY_MAGPIE_CAT), 'agy-cli/gemini-4-neon')


class Catalogs(unittest.TestCase):
    @staticmethod
    def usage(*used, reason=None):
        windows = tuple(SimpleNamespace(scope='account', used_percent=u) for u in used)
        return SimpleNamespace(windows=windows, unavailable_reason=reason)

    def test_codex_list_comes_from_hermes_made_requests(self):
        rows = [{'slug': 'gpt-6.2-sol', 'visibility': 'list', 'context_window': 400000, 'service_tiers': [{'id': 'priority'}]},
                {'slug': 'gpt-6.1-terra', 'visibility': 'list', 'context_window': 400000, 'additional_speed_tiers': []},
                {'slug': 'gpt-6.1-terra-hidden', 'visibility': 'hide', 'context_window': 400000},
                {'slug': 'gpt-6-tiny', 'visibility': 'list', 'context_window': 4096}]
        request = Mock(return_value=SimpleNamespace(status=200, json=lambda: {'models': rows}))
        with patch('hermes_cli.plugin_provider_requests.credentialed_provider_request', request):
            self.assertEqual(team.codex_models(), {'gpt-6.2-sol': True, 'gpt-6.1-terra': False})
        provider, method, url = request.call_args.args
        self.assertEqual((provider, method), ('openai-codex', 'GET'))
        self.assertTrue(url.startswith('https://chatgpt.com/backend-api/codex/models?client_version='))
        self.assertNotIn('headers', request.call_args.kwargs, 'Hermes attaches the credential, never the plugin')

    def test_allowance_read_only_and_refused_when_out_or_unknown(self):
        seen = []

        def fetch(provider, s=None, **kw):
            seen.append((provider, kw))
            return s
        for snap in (None, self.usage(), self.usage(10, 100), self.usage(10, reason='Rate limited')):
            with patch('agent.account_usage.fetch_account_usage', lambda p, s=snap, **kw: fetch(p, s, **kw)), \
                 self.assertRaises(team.Unavailable):
                team.codex_allowance()
        with patch('agent.account_usage.fetch_account_usage', lambda p, **kw: fetch(p, self.usage(10, 40), **kw)):
            team.codex_allowance()
        self.assertTrue(all(p == 'openai-codex' and kw == {'read_only': True} for p, kw in seen),
                        'read_only: a plugin read never refreshes or rotates a credential')

    def test_allowance_rechecked_before_spending(self):
        t = team.Team(SimpleNamespace(state=State()))
        calls = []
        with patch.object(team, 'codex_models', lambda: dict(CODEX_CAT)), \
             patch.object(team, 'codex_allowance', lambda: calls.append(1)):
            self.assertEqual(t.resolve('openai-codex', 'gpt-6.2-sol', 'research'), 'gpt-6.1-terra')
            t.resolve('openai-codex', 'gpt-6.2-sol', 'research')
            self.assertEqual(len(calls), 1, 'cached for ALLOWANCE_TTL')
            t.allowances[t.home()] = (0, None)
            t.resolve('openai-codex', 'gpt-6.2-sol', 'research')
            self.assertEqual(len(calls), 2, 'expired: read again')
            t.resolve('openai-codex', 'gpt-6.2-sol', 'research', wait=False)
            self.assertEqual(len(calls), 2, 'the panel preview spends nothing, so it does not read usage')
        with patch.object(team, 'codex_allowance', side_effect=team.Unavailable('Codex allowance used up or unknown')):
            t.allowances.clear()
            with self.assertRaisesRegex(team.Unavailable, 'used up'):
                t.resolve('openai-codex', 'gpt-6.2-sol', 'research')

    def test_custom_route_counts_as_magpie_only_on_the_gateway(self):
        with patch.object(team, '_config', lambda: MAGPIE_CFG):
            self.assertIsNone(team.route_supported('custom', 'http://127.0.0.1:3425/v1/'))
            self.assertIn('not the configured Magpie', team.route_supported('custom', 'https://other.example/v1'))
            self.assertIsNone(team.route_supported('magpie'))
            self.assertIn('Claude', team.route_supported('anthropic'))

    def test_magpie_from_config_and_claude_direct_unavailable(self):
        t = team.Team(SimpleNamespace(state=State()))
        with patch.object(team, '_config', lambda: MAGPIE_CFG):
            self.assertEqual(t.catalog('magpie'), MAGPIE_CAT, 'groups and non-subscription models left out')
        remote = {'providers': {'magpie': {'base_url': 'https://x.example/v1', 'models': ['codex/gpt-6.2-sol']}}}
        with patch.object(team, '_config', lambda: remote):
            self.assertEqual(t.catalog('magpie'), {}, 'only a loopback gateway')
        with self.assertRaises(team.Unavailable):
            t.catalog('anthropic')

    def test_first_codex_read_runs_in_background_for_the_panel(self):
        t = team.Team(SimpleNamespace(state=State()))
        with patch.object(team, 'codex_models', lambda: dict(CODEX_CAT)):
            self.assertIsNone(t.catalog('openai-codex', wait=False))
            join_catalog_threads()
            self.assertEqual(t.catalog('openai-codex', wait=False), CODEX_CAT)
        t2 = team.Team(SimpleNamespace(state=State()))
        with patch.object(team, 'codex_models', side_effect=team.Unavailable('Codex model list unavailable')):
            with self.assertRaisesRegex(team.Unavailable, 'model list'):
                t2.catalog('openai-codex')
        key = (t2.home(), 'openai-codex')
        t2.catalogs[key] = (0, {})  # an expired failure: the next real use reads again, inline
        with patch.object(team, 'codex_models', lambda: dict(CODEX_CAT)):
            self.assertEqual(t2.catalog('openai-codex'), CODEX_CAT)


class Surface(unittest.TestCase):
    def setUp(self):
        self.grants = {'llm.model_override', 'llm.provider_override'}
        self.ctx = SimpleNamespace(state=State(), llm=SimpleNamespace(complete=Mock()),
                                   has_capability=self.grants.__contains__)
        self.team = team.Team(self.ctx)
        self.live = agent()
        for p in (patch.object(team, 'live_parent', lambda sid: self.live if sid == 's1' else None),
                  patch.object(team, '_config', lambda: MAGPIE_CFG),
                  patch.object(team, 'codex_allowance', lambda: None),
                  patch.object(team, 'codex_models', lambda: dict(CODEX_CAT))):
            p.start()
            self.addCleanup(p.stop)

    def control(self, **kw):
        return self.team.control(kw, session_id='s1')

    def test_switches_default_off_and_no_hint(self):
        r = self.control()
        self.assertEqual((r['moa'], r['delegate']), (False, False))
        self.assertIsNone(r['route'], 'no route before the first turn')
        self.assertEqual(self.team.hint('s1'), '', 'switches off -> nothing injected')

    def test_reinstall_pauses_only_advice_and_rechecks_without_resetting_preferences(self):
        self.control(name='moa', value=True, scope='profile')
        self.control(name='jev', value=True)
        self.team.turn_started('s1')
        join_catalog_threads()
        self.grants.clear()
        saved = dict(self.ctx.state)
        status = self.control()
        self.assertEqual(status['advisorBlock'], 'both')
        self.assertTrue(status['moa'])
        with patch.object(team, 'codex_allowance') as usage, patch.object(self.team, '_jev_advice') as jev:
            self.assertEqual(self.team.hint('s1', user_text='A hard question about the design'), '')
            refused = json.loads(self.team.invoke({'question': 'why?'}, session_id='s1'))
            self.assertIn('permission', refused['error'])
            self.assertNotIn('allow_', refused['error'])
            usage.assert_not_called()
            jev.assert_not_called()
            self.ctx.llm.complete.assert_not_called()
        self.assertEqual(self.ctx.state, saved)
        self.control(name='delegate', value=True)
        note = self.team.hint('s1')
        self.assertIn('set team_role', note)
        self.assertNotIn('call subscription_team', note)
        self.grants.add('llm.model_override')
        self.assertEqual(self.control()['advisorBlock'], 'provider')
        self.grants.add('llm.provider_override')
        self.assertIsNone(self.control()['advisorBlock'])
        self.assertIn('call subscription_team', self.team.hint('s1', [{'role': 'user', 'content': note}]))
        self.ctx.llm.complete.return_value = SimpleNamespace(text='ok', provider='openai-codex', model='gpt-6.3-astra')
        self.assertEqual(json.loads(self.team.invoke({'question': 'why?'}, session_id='s1'))['guidance'], 'ok')

    def test_magpie_needs_only_the_model_grant_and_an_unreadable_grant_fails_closed(self):
        self.grants.clear()
        self.assertEqual(self.control()['advisorBlock'], 'model', 'before the first message only the model is known')
        self.live = agent(provider='magpie', model='claude/claude-opus-5-5')
        self.team.turn_started('s1')
        self.control(name='moa', value=True)
        self.assertEqual(self.control()['advisorBlock'], 'model')
        self.grants.add('llm.model_override')
        self.assertIsNone(self.control()['advisorBlock'])
        self.assertIn('call subscription_team', self.team.hint('s1'))
        self.ctx.has_capability = Mock(side_effect=RuntimeError('cannot read profile'))
        self.assertEqual(self.control()['advisorBlock'], 'check')
        self.assertEqual(self.team.hint('s1'), '')
        self.assertIn('error', json.loads(self.team.invoke({'question': 'why?'}, session_id='s1')))
        self.ctx.llm.complete.assert_not_called()

    def test_hidden_team_does_not_start_requests_and_preview_reads_one_snapshot(self):
        with patch.object(self.team, 'catalog', return_value=CODEX_CAT) as catalog:
            self.team.turn_started('s1')
            self.control(preview=False)
            catalog.assert_not_called()
            self.control(preview=True)
            catalog.assert_called_once_with('openai-codex', wait=False)

    def test_turn_learns_route_and_panel_resolves_roles(self):
        self.team.turn_started('s1')
        self.control(preview=True)
        join_catalog_threads()
        r = self.control()
        self.assertEqual(r['backend'], {'session': 'subscription_team', 'ours': True})
        self.assertEqual({k: v['model'] for k, v in r['route']['roles'].items()},
                         {'advise': 'gpt-6.3-astra', 'research': 'gpt-6.1-terra', 'implement': 'gpt-6.1-terra',
                          'analyze': 'gpt-6.2-sol', 'review': 'gpt-6.2-sol'})
        self.live = agent(provider='anthropic', model='claude-opus-5-5', _delegation_backend='default')
        self.team.turn_started('s1')
        r = self.control()
        self.assertFalse(r['route']['resolved'])
        self.assertIn('Claude model list', r['route']['reason'])
        self.assertEqual(r['backend'], {'session': 'default', 'ours': False})

    def test_profile_default_applies_until_the_chat_sets_its_own(self):
        r = self.control(name='moa', value=True, scope='profile')
        self.assertEqual((r['defaults'], r['moa'], r['delegate']), ({'moa': True, 'delegate': False, 'jev': False}, True, False))
        self.assertIn('call subscription_team', self.team.hint('s1'))
        self.control(name='moa', value=False)
        self.assertFalse(self.control()['moa'], 'the chat\'s own switch wins')
        self.assertEqual(self.team.flags(''), {'moa': False, 'delegate': False, 'jev': False})
        self.assertEqual(self.control(name='moa', value=True, scope='all')['error'], 'invalid')

    def test_tool_surface_follows_the_profile_default(self):
        def registered(state):
            seen = {}
            ctx = SimpleNamespace(state=state, register_rpc=lambda *a, **k: None, register_tool=lambda **k: seen.update(k),
                                  register_auxiliary_task=lambda *a, **k: None,
                                  register_delegation_provider=lambda p: seen.update(backend=p.name))
            team.register(ctx)
            return seen['toolset'], tuple(seen['default_platforms']), seen['backend']
        self.assertEqual(registered(State()), ('desktop_ui', ('desktop',), 'subscription_team'))
        self.assertEqual(registered(State({team.DEFAULT_KEY: {'delegate': True}})), ('subscription_team', (), 'subscription_team'))

    def test_hint_follows_switches_and_backend(self):
        self.control(name='moa', value=True)
        hint = self.team.hint('s1')
        self.assertIn('call subscription_team', hint)
        self.assertNotIn('team_role', hint)
        self.control(name='delegate', value=True)
        self.assertIn('set team_role', self.team.hint('s1'))
        self.live = agent(_delegation_backend='model_map')
        self.assertNotIn('team_role', self.team.hint('s1'), 'no team_role on this session\'s delegate_task')
        for banned in ('grants no tools', 'Continue locally', 'Keep the answer concise'):
            self.assertNotIn(banned, self.team.hint('s1'))
        self.live = agent(provider='nous', model='upstage/solar')
        self.assertEqual(self.team.hint('s1'), '', 'non-subscription route gets no hint')
        self.live = agent(provider='anthropic', model='claude-opus-5-5')
        self.assertEqual(self.team.hint('s1'), '', 'direct Claude has no model list, so nothing is offered')

    def test_hint_said_once_until_switches_change_or_compaction(self):
        self.control(name='moa', value=True)
        first = self.team.hint('s1', [{'role': 'user', 'content': 'hi'}])
        seen = [{'role': 'user', 'content': 'hi', 'api_content': 'hi\n\n' + first}, {'role': 'user', 'content': 'next'}]
        self.assertEqual(self.team.hint('s1', seen), '', 'already in the transcript')
        parts = [{'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}, {'type': 'text', 'text': first}]}]
        self.assertEqual(self.team.hint('s1', parts), '', 'multimodal rows count too')
        self.assertEqual(self.team.hint('s1', [{'role': 'user', 'content': 'summary'}]), first, 'compaction dropped it')
        legacy = [{'role': 'user', 'content': 'x', 'api_content': 'x\n\nsubscription_team is enabled for this chat. Stay'}]
        self.assertEqual(self.team.hint('s1', legacy), first, 'a 5.5 note is replaced once')
        self.control(name='moa', value=False)
        self.assertEqual(self.team.hint('s1', seen), team.HINT_OFF)
        seen.append({'role': 'user', 'content': 'y', 'api_content': 'y\n\n' + team.HINT_OFF})
        self.assertEqual(self.team.hint('s1', seen), '', 'off is said once')

    def test_advise_goes_through_ctx_llm_on_the_live_route(self):
        def call(**a):
            return json.loads(self.team.invoke(a, session_id='s1'))
        self.assertIn('not enabled', call(question='q')['error'])
        self.control(name='moa', value=True)
        self.assertIn('one question', call(question='')['error'])
        self.ctx.llm.complete.return_value = SimpleNamespace(text=' look at the lock order ', provider='openai-codex', model='gpt-6.3-astra')
        out = call(question='why the deadlock?', context='token sk-abcdefghijklmnopqrstuvwx in the log')
        self.assertEqual(out, {'advisor': 'gpt-6.3-astra', 'guidance': 'look at the lock order'})
        kw = self.ctx.llm.complete.call_args.kwargs
        self.assertEqual((kw['model'], kw['purpose']), ('gpt-6.3-astra', 'toolbox_advise'))
        self.assertEqual(kw['provider'], 'openai-codex', 'direct Codex is pinned so auto fallback cannot hop')
        self.assertNotIn('sk-abcdefghijklmnopqrstuvwx', json.dumps(kw['messages']), 'redacted before it leaves')
        self.ctx.llm.complete.return_value = SimpleNamespace(text='x', provider='openrouter', model='m')
        self.assertIn('not on this chat', call(question='why?')['error'])
        self.ctx.llm.complete.return_value = SimpleNamespace(text='x', provider='openai-codex', model='gpt-6.2-sol')
        self.assertIn('instead of gpt-6.3-astra', call(question='why?')['error'], 'a fallback to the main model is refused')
        self.ctx.llm.complete.side_effect = PermissionError('allow_provider_override')
        self.assertIn('refused the advisor route', call(question='why?')['error'])
        self.ctx.llm.complete.side_effect = None
        self.live = agent(provider='magpie', model='claude/claude-opus-5-5')
        self.ctx.llm.complete.return_value = SimpleNamespace(text='ok', provider='custom', model='claude-mythos-5-2')
        self.assertEqual(call(question='why?')['advisor'], 'claude/claude-mythos-5-2')
        self.assertNotIn('provider', self.ctx.llm.complete.call_args.kwargs, 'Magpie stays on the live route')
        activity = self.control()['activity']
        self.assertEqual([(a['role'], a['ok']) for a in activity],
                         [('advise', True), ('advise', False), ('advise', False), ('advise', False), ('advise', True)])


class Backend(unittest.TestCase):
    def setUp(self):
        self.team = team.Team(SimpleNamespace(state=State()))
        self.backend = team.TeamBackend(self.team)
        self.parent = agent(model='gpt-6.3-astra')
        for p in (patch('agent.subagent_lifecycle.get_active_subagent_parent', lambda: self.parent),
                  patch.object(team, 'codex_models', lambda: dict(CODEX_CAT)),
                  patch.object(team, 'codex_allowance', lambda: None),
                  patch.object(team, '_config', lambda: MAGPIE_CFG)):
            p.start()
            self.addCleanup(p.stop)

    def route(self, **task):
        return self.backend.route_task({'goal': 'g', 'index': 0, **task}, {'reasoning_effort': 'high'})

    def test_schema_is_deterministic_and_unreserved(self):
        from agent.delegation_provider import RESERVED_TASK_PARAMETERS
        params = self.backend.task_parameters({})
        self.assertEqual(params, self.backend.task_parameters({}))
        self.assertFalse(set(params) & RESERVED_TASK_PARAMETERS)
        self.assertEqual(params['team_role']['enum'], ['research', 'implement', 'analyze', 'review'])

    def test_no_role_keeps_the_default_route(self):
        self.assertEqual(self.route(), {'reasoning_effort': 'high'})

    def test_role_routes_carry_only_a_model(self):
        with self.assertRaisesRegex(DelegationRouteError, 'off for this chat'):
            self.route(team_role='research')
        self.team.ctx.state.set(team.DEFAULT_KEY, {'delegate': True})
        self.assertEqual(self.route(team_role='research'),
                         {'model': 'gpt-6.1-terra', 'fallback_providers': [], 'label': 'research · gpt-6.1-terra'},
                         'no service_tier: the child inherits the parent\'s /fast choice')
        review = self.route(team_role='review')
        self.assertEqual(review['model'], 'gpt-6.3-astra', 'review = main')
        for route in (self.route(team_role='analyze'), review):
            self.assertFalse({'provider', 'base_url', 'api_key', 'api_mode'} & set(route), 'child inherits the parent route')
        self.parent = agent(provider='magpie', model='claude/claude-opus-5-5')
        self.assertEqual(self.route(team_role='implement')['model'], 'claude/claude-sonnet-5-5')
        self.parent = agent(provider='custom', model='claude/claude-opus-5-5', base_url='https://other.example/v1')
        with self.assertRaisesRegex(DelegationRouteError, 'not the configured Magpie'):
            self.route(team_role='implement')
        self.parent = agent(provider='anthropic', model='claude-opus-5-5')
        with self.assertRaisesRegex(DelegationRouteError, 'without team_role'):
            self.route(team_role='research')


class Assignments(unittest.TestCase):
    def setUp(self):
        self.ctx = SimpleNamespace(state=State(), profile_name='work', has_capability=lambda cap: False,
                                   llm=SimpleNamespace(complete=Mock()))
        self.team = team.Team(self.ctx)
        self.parent = agent(provider='ollama', model='qwen3:8b')
        self.backend = team.TeamBackend(self.team)
        self.slots = {'toolbox_advise': {'provider': 'anthropic', 'model': 'claude-sonnet-5-5'},
                      'toolbox_research': {'provider': 'ollama', 'model': 'qwen3:4b',
                                           'base_url': 'http://127.0.0.1:11434/v1', 'api_key': 'hidden'},
                      'toolbox_implement': {'provider': 'custom:studio', 'model': 'code/medium'},
                      'toolbox_analyze': {'provider': 'openrouter', 'model': 'vendor/analysis'},
                      'toolbox_review': {'provider': 'anthropic', 'model': 'claude-opus-5-5'}}
        for p in (patch.object(team, '_config', lambda: {**MAGPIE_CFG, 'auxiliary': self.slots}),
                  patch.object(team, 'live_parent', lambda sid: self.parent),
                  patch('agent.subagent_lifecycle.get_active_subagent_parent', lambda: self.parent),
                  patch.object(team, 'codex_models', side_effect=AssertionError('unexpected Codex lookup')),
                  patch.object(team, 'codex_allowance', side_effect=AssertionError('unexpected Codex usage'))):
            p.start()
            self.addCleanup(p.stop)
        self.team.turn_started('s1')

    def confirm(self, role):
        data = self.team.roles({})
        return self.team.roles({'role': role, 'revision': data['choices'][role]['revision']})

    def route(self, role, **extra):
        return self.backend.route_task({'team_role': role, **extra}, {'provider': 'main', 'fallback_providers': ['other']})

    def test_manually_assigned_team_never_fetches_the_main_codex_catalog(self):
        self.parent.provider = 'openai-codex'
        self.parent.model = 'gpt-6.2-sol'
        for role in team.ROLES:
            self.confirm(role)
        with patch.object(self.team, 'catalog') as catalog:
            self.team.turn_started('s1')
            reply = self.team.control({'preview': True}, session_id='s1')
            self.assertTrue(reply['route']['resolved'])
            catalog.assert_not_called()

    def test_picker_is_separate_from_activation_and_can_be_reset(self):
        panel = self.team.roles({'session_id': 's1'}, session_id='s1')
        self.assertEqual(panel['profile'], 'work')
        self.assertCountEqual(panel['choices'], team.ROLES)
        self.assertNotIn('hidden', json.dumps(panel))
        self.assertNotIn('127.0.0.1', json.dumps(panel))
        self.assertEqual(self.team.roles({'role': 'advise', 'revision': panel['choices']['advise']['revision'],
                                          'expectedProfile': 'other'})['error'], 'changed')
        self.assertFalse(panel['choices']['advise']['active'])
        self.assertFalse(self.team.control({}, session_id='s1')['route']['eligible'])
        self.assertEqual(self.team.roles({'role': 'advise', 'revision': 'stale'})['error'], 'changed')
        self.assertIn('error', self.team.roles({'role': 'other', 'revision': None}))
        self.assertTrue(self.confirm('advise')['choices']['advise']['active'])
        self.assertNotIn('hidden', json.dumps(self.ctx.state))
        self.assertFalse(self.team.flags('s1')['moa'])
        self.assertEqual(self.team.hint('s1'), '')
        self.assertFalse(self.team.roles({'role': 'advise', 'revision': None})['choices']['advise']['active'])
        self.assertEqual(self.slots['toolbox_advise']['provider'], 'anthropic')

    def test_native_moa_turn_does_not_stack_another_advisor_or_replace_main_preview(self):
        self.ctx.state.set(team.DEFAULT_KEY, {'moa': True, 'delegate': True, 'jev': True})
        self.confirm('advise')
        self.confirm('research')
        self.parent.provider = 'moa'
        self.parent.model = 'compare'
        self.team.turn_started('s1')
        self.assertEqual(self.team.control({}, session_id='s1')['route']['provider'], 'ollama')
        hint = self.team.hint('s1')
        self.assertNotIn('call subscription_team', hint)
        self.assertIn('set team_role', hint)
        self.assertIn('MoA', json.loads(self.team.invoke({'question': 'again?'}, session_id='s1'))['error'])
        self.ctx.llm.complete.assert_not_called()
        self.parent.provider = 'ollama'
        self.parent.model = 'qwen3:8b'
        self.assertIn('call subscription_team', self.team.hint('s1', [{'role': 'user', 'content': hint}]))

    def test_ambiguous_custom_provider_cannot_select_a_host_router(self):
        self.ctx.state.set(team.DEFAULT_KEY, {'delegate': True})
        self.confirm('implement')
        self.assertEqual(self.route('implement')['provider'], 'custom:studio')
        for name in ('auto', 'main', 'moa', 'codex', 'openai-codex', 'chatgpt', 'chatgpt-codex',
                     'openai_codex', 'custom', 'local', 'x-ai-oauth', 'nous', 'nousresearch', 'openrouter', 'or'):
            with self.subTest(provider=name):
                self.slots['toolbox_implement']['provider'] = 'custom:' + name
                choice = self.team.roles({})['choices']['implement']
                self.assertIsNone(choice['revision'])
                self.assertTrue(choice['paused'])
                with self.assertRaises(DelegationRouteError):
                    self.route('implement')

    def test_codex_aliases_cannot_skip_allowance_check(self):
        for alias in ('codex', 'chatgpt', 'chatgpt-codex', 'openai_codex', 'openai-codex'):
            self.slots['toolbox_advise']['provider'] = alias
            self.confirm('advise')
            with patch.object(self.team, 'allowance', side_effect=team.Unavailable('no allowance')):
                with self.assertRaisesRegex(team.Unavailable, 'no allowance'):
                    self.team.advise(self.parent, 'check', '')
        self.ctx.llm.complete.assert_not_called()

    def test_claude_picker_aliases_use_the_host_anthropic_provider(self):
        for alias in ['claude', 'claude-code', 'claude-oauth']:
            self.slots['toolbox_advise']['provider'] = alias
            self.confirm('advise')
            self.ctx.llm.complete.return_value = SimpleNamespace(text='ok', provider='anthropic', model='claude-sonnet-5-5')
            self.assertEqual(self.team.advise(self.parent, 'check', '')['guidance'], 'ok')

    def test_selected_advisor_on_local_main_uses_only_its_owned_slot(self):
        self.ctx.state.set(team.DEFAULT_KEY, {'moa': True, 'delegate': True})
        self.assertEqual(self.team.hint('s1'), '')
        self.confirm('advise')
        status = self.team.control({}, session_id='s1')
        self.assertIsNone(status['advisorBlock'])
        self.assertEqual(status['route']['roles']['advise']['provider'], 'anthropic')
        self.assertIn('call subscription_team', self.team.hint('s1'))
        self.assertNotIn('set team_role', self.team.hint('s1'))
        self.ctx.llm.complete.return_value = SimpleNamespace(text='advice', provider='anthropic', model='claude-sonnet-5-5')
        answer = self.team.advise(self.parent, 'check sk-abcdefghijklmnopqrstuvwx', '')
        self.assertEqual(answer['guidance'], 'advice')
        args = self.ctx.llm.complete.call_args.kwargs
        self.assertEqual(args['task'], 'toolbox_advise')
        self.assertFalse({'model', 'provider', 'profile'} & args.keys())
        self.assertNotIn('sk-abcdefghijklmnopqrstuvwx', json.dumps(args))
        for provider, model in [('openrouter', 'claude-sonnet-5-5'), ('anthropic', 'claude-sonnet-5-50')]:
            self.ctx.llm.complete.return_value = SimpleNamespace(text='other', provider=provider, model=model)
            with self.assertRaises(team.Unavailable):
                self.team.advise(self.parent, 'check', '')
        self.slots['toolbox_advise'] = {'provider': 'ollama', 'model': 'qwen3:8b'}
        self.assertEqual(self.team.hint('s1'), '', 'changed pin must be confirmed')
        self.confirm('advise')
        self.ctx.llm.complete.return_value = SimpleNamespace(text='local', provider='ollama', model='qwen3:8b')
        self.assertEqual(self.team.advise(self.parent, 'check', '')['guidance'], 'local')

    def test_selected_openai_alias_and_dated_snapshots_keep_the_model_check(self):
        self.slots['toolbox_advise'] = {'provider': 'openai', 'model': 'local-openai'}
        self.confirm('advise')
        self.ctx.llm.complete.return_value = SimpleNamespace(text='ok', provider='custom', model='local-openai')
        self.assertEqual(self.team.advise(self.parent, 'check', '')['advisor'], 'local-openai')
        for prov, mdl in [('openai', 'local-openai-alternate'), ('other', 'local-openai'), ('', '')]:
            self.assertFalse(team.matches_selection('openai', 'local-openai', prov, mdl))
        self.assertTrue(team.matches_selection('anthropic', 'claude-x', 'anthropic', 'claude-x-20260101'))
        self.assertFalse(team.matches_selection('anthropic', 'claude-x', 'custom', 'claude-x'))

    def test_manual_role_without_confirmed_allowance_does_not_suggest_a_different_route(self):
        self.ctx.state.set(team.DEFAULT_KEY, {'delegate': True})
        self.slots['toolbox_review'] = {'provider': team.CODEX, 'model': 'gpt-6.2-sol'}
        self.confirm('review')
        with patch.object(self.team, 'allowance', side_effect=team.Unavailable('Codex allowance unknown')):
            with self.assertRaises(DelegationRouteError) as stopped:
                self.route('review')
        self.assertIn('allowance', str(stopped.exception))
        self.assertNotIn('without team_role', str(stopped.exception))

    def test_paused_and_selected_roles_are_visible_before_a_first_turn(self):
        self.confirm('advise')
        self.confirm('analyze')
        del self.slots['toolbox_advise']
        preview = self.team.control({}, session_id='new')['route']
        self.assertTrue(preview['roles']['advise']['paused'])
        self.assertEqual(preview['roles']['analyze']['provider'], 'openrouter')
        self.assertTrue(preview['pending'])

    def test_each_child_uses_its_own_confirmed_model_and_no_task_supplied_endpoint(self):
        self.confirm('research')
        with self.assertRaises(DelegationRouteError):
            self.route('research')
        self.ctx.state.set(team.DEFAULT_KEY, {'delegate': True})
        note = self.team.hint('s1')
        self.assertIn('set team_role', note)
        self.assertIn('research', note)
        self.assertNotIn('implement', note)
        self.assertEqual(self.team.hint('s1', [{'role': 'user', 'content': note}]), '')
        with self.assertRaises(DelegationRouteError):
            self.route('review')
        for role in team.WORKER_ROLES:
            self.confirm(role)
            route = self.route(role, provider='bad', model='bad', base_url='https://bad.invalid', api_key='bad')
            slot = self.slots['toolbox_' + role]
            self.assertEqual((route['provider'], route['model']), (slot['provider'], slot['model']))
            self.assertEqual(route.get('base_url'), slot.get('base_url'))
            self.assertEqual(route['fallback_providers'], [])
            self.assertFalse({'profile', 'api_key'} & route.keys())
        self.assertEqual(self.backend.route_task({}, {'model': 'original'}), {'model': 'original'})

    def test_changed_or_missing_slot_never_silently_uses_automatic_or_another_provider(self):
        self.parent = agent(provider='magpie', model='claude/claude-opus-5-5')
        self.ctx.state.set(team.DEFAULT_KEY, {'delegate': True})
        self.confirm('research')
        self.assertEqual(self.route('analyze')['model'], 'claude/claude-sonnet-5-5', 'unassigned roles stay automatic')
        self.slots['toolbox_research']['base_url'] = 'https://changed.invalid/v1'
        with self.assertRaises(DelegationRouteError):
            self.route('research')
        for bad in [{}, {'provider': 'auto', 'model': 'x'}, {'provider': 'main', 'model': 'x'},
                    {'provider': 'custom', 'model': 'x'}, {'provider': 'provider', 'model': 'x', 'api_mode': 'bad mode'},
                    {'provider': 'ollama', 'model': 'x', 'base_url': 'http://u:secret@localhost/v1'},
                    {'provider': 'ollama', 'model': 'x', 'base_url': 'https://example.org/?key=secret'}]:
            self.slots['toolbox_research'] = bad
            choice = self.team.roles({})['choices']['research']
            self.assertTrue(choice['paused'])
            self.assertFalse(choice.get('revision'))
            with self.assertRaises(DelegationRouteError):
                self.route('research')
        self.team.roles({'role': 'research', 'revision': None})
        self.assertEqual(self.route('research')['model'], 'claude/claude-haiku-5-5')


class Contract(unittest.TestCase):
    """What catalog rules 9 and 11 forbid stays out of the source."""

    def test_desktop_discloses_only_the_two_advisor_permissions(self):
        import hermes_yaml
        from hermes_cli.plugin_capabilities import capability_disclosure

        manifest = hermes_yaml.safe_load((ROOT / 'plugin.yaml').read_text())
        review = capability_disclosure(manifest)
        self.assertCountEqual(review['declared'], ['llm.model_override', 'llm.provider_override'])
        self.assertEqual(manifest['requires_auth'], ['openai-codex'])

    def test_no_credentials_no_core_override_no_env(self):
        for name in ('team.py', 'role_models.py', 'jev_gate.py', '__init__.py'):
            code = re.sub(r'"""(?:.|\n)*?"""|#[^\n]*', '', (ROOT / name).read_text())
            for banned in ('.api_key', 'load_pool', 'credentials_cfg', 'ContextCompressor', 'context_compressor',
                           'os.environ', 'getenv', 'auth.json', '_inherit_parent_endpoint', 'codex_headers'):
                self.assertNotIn(banned, code, f'{name}: {banned}')
        self.assertNotIn('import httpx', (ROOT / 'team.py').read_text(), 'team.py makes no HTTP requests of its own')


class JevGateTests(unittest.TestCase):
    def _load_gate(self):
        spec = importlib.util.spec_from_file_location('toolbox_jev_gate', ROOT / 'jev_gate.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod._reset_breaker()
        return mod

    @staticmethod
    def ask(gate, answers, flags, text='We have contradictory evidence across two logs on a complex race condition.'):
        seen = {}

        def transport(url, headers, payload, timeout):
            seen.update(url=url, model=payload['model'], questions=list(payload['questions']), auth=headers['Authorization'])
            return answers() if callable(answers) else answers
        out = gate.advise_turn_result(text, flags=flags, base_url='http://127.0.0.1:3425/v1', api_key='local-key',
                                      transport=transport)
        return out, seen

    def test_high_prob_injects_only_enabled_flags(self):
        gate = self._load_gate()
        out, seen = self.ask(gate, {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.91}}}, {'moa': True, 'delegate': False})
        self.assertEqual((seen['url'], seen['model'], seen['questions'], seen['auth']),
                         ('http://127.0.0.1:3425/v1/systemone', 'typesafe/jev-preview', ['need_moa_advice'], 'Bearer local-key'))
        self.assertIn('subscription_team advisor', out)

    def test_gate_cannot_suggest_a_role_that_is_unavailable(self):
        gate = self._load_gate()
        for allowed, expected in [('analyze', 'need_delegation'), ('review', 'need_review')]:
            flags = {'delegate': True, **{r: r == allowed for r in team.WORKER_ROLES}}
            out, seen = self.ask(gate, {'answers': {expected: {'type': 'noul', 'noul': 0.98}}}, flags)
            self.assertEqual(seen['questions'], [expected])
            self.assertIn(allowed, out)
            self.assertNotIn('implement', out)

    def test_threshold_and_strict_shapes(self):
        gate = self._load_gate()
        out, _ = self.ask(gate, {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.85},
                                             'need_delegation': {'type': 'noul', 'noul': 0.849},
                                             'need_review': {'type': 'noul', 'noul': 0.2}}}, {'moa': True, 'delegate': True})
        self.assertIn('advisor', out)
        self.assertNotIn('team_role', out)
        out, _ = self.ask(gate, {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.95}}}, {'moa': True, 'delegate': True})
        self.assertIsNone(out, 'answer keys must match the questions')
        for bad in ({'type': 'noul', 'noul': float('nan')}, {'type': 'noul', 'noul': 1.5}, {'type': 'noul', 'noul': True},
                    {'type': 'bool', 'noul': 0.95}, {'type': 'noul', 'noul': 0.95, 'extra': 1}, 0.95):
            self.assertIsNone(gate._extract_probability(bad), bad)

    def test_gateway_resolution_never_reads_the_environment(self):
        import os
        gate = self._load_gate()
        with patch.dict(os.environ, {'MAGPIE_API_KEY': 'env-k', 'MAGPIE_BASE_URL': 'http://127.0.0.1:9/v1'}, clear=True):
            self.assertEqual(gate.resolve_gateway(), ('http://127.0.0.1:3425/v1', 'magpie'))
        self.assertEqual(gate.resolve_gateway(api_key='scoped-k'), ('http://127.0.0.1:3425/v1', 'scoped-k'))
        for bad in ('http://example.com/v1', 'http://[::1/v1', 'http://127.0.0.1:3425/v1?x=1'):
            self.assertEqual(gate.resolve_gateway(base_url=bad), ('', ''), bad)

    def test_team_passes_the_scoped_secret(self):
        seen = {}
        secrets = {'MAGPIE_API_KEY': 'scoped-k', 'TYPESAFE_API_KEY': 'ts-k'}
        with patch('agent.secret_scope.get_secret', lambda name, default=None: secrets.get(name)), \
             patch.object(team, '_config', lambda: MAGPIE_CFG), \
             patch.object(importlib.import_module('hermes_toolbox_t.jev_gate'), 'advise_turn_result', lambda text, **kw: seen.update(kw) or ''):
            team.Team._jev_advice('x' * 40, {'moa': True, 'delegate': False})
            self.assertEqual(team.Team._jev_via(), 'typesafe')
            secrets.pop('TYPESAFE_API_KEY')
            self.assertEqual(team.Team._jev_via(), 'magpie')
        self.assertEqual((seen['api_key'], seen['typesafe_key'], seen['base_url']), ('scoped-k', 'ts-k', 'http://127.0.0.1:3425/v1'))

    def test_typesafe_key_selects_the_fixed_official_endpoint(self):
        gate = self._load_gate()
        seen = {}

        def transport(url, headers, payload, timeout):
            seen.update(url=url, model=payload['model'], auth=headers['Authorization'], timeout=timeout)
            return {'answers': {'need_moa_advice': {'type': 'noul', 'noul': 0.9}}}
        out = gate.advise_turn_result('We have contradictory evidence across two logs on a complex race.', flags={'moa': True},
                                      base_url='http://example.com/v1', typesafe_key=' ts-k ', transport=transport)
        self.assertEqual(seen, {'url': 'https://api.typesafe.ai/v1/systemone', 'model': 'jev-preview', 'auth': 'Bearer ts-k', 'timeout': 1.5})
        self.assertIn('advisor', out)
        self.assertEqual(gate.resolve_route(base_url='http://example.com/v1'), ('', '', '', ''))

    def test_sanitize_fails_closed_without_redactor(self):
        gate = self._load_gate()
        with patch.dict('sys.modules', {'agent.redact': None}):
            self.assertEqual(gate.sanitize_text('This is a long enough prompt with no redactor installed.'), '')

    def test_circuit_breaker_opens_and_resets(self):
        gate = self._load_gate()
        calls = []

        def boom():
            calls.append(1)
            raise TimeoutError('down')
        for _ in range(4):
            self.assertIsNone(self.ask(gate, boom, {'moa': True, 'delegate': False})[0])
        self.assertEqual(len(calls), gate.BREAKER_THRESHOLD)
        gate._reset_breaker()

    def test_team_hint_dedup_and_effective_delegate_flag(self):
        calls = []
        fake = SimpleNamespace(provider='magpie', model='codex/gpt-6.2-sol', session_id='s1',
                               valid_tool_names={'subscription_team'}, _delegation_backend='subscription_team')
        t = team.Team(SimpleNamespace(state=State({'team_default': {'moa': True, 'delegate': True, 'jev': True}}),
                                      has_capability=lambda cap: cap == 'llm.model_override'))
        t._jev_advice = lambda text, eff: calls.append(eff) or '[Jev gate] Consider the subscription_team advisor if helpful.'
        msg = 'Analyze this complex architecture tradeoff between two storage engines.'
        with patch.object(team, 'live_parent', return_value=fake):
            out1 = t.hint('s1', [], user_text=msg)
            out2 = t.hint('s1', [], user_text=msg)
            fake.valid_tool_names = {'subscription_team', 'delegate_task'}
            t.hint('s1', [], user_text=msg)
        self.assertEqual(calls, [{'moa': True, 'delegate': False}, {'moa': True, 'delegate': True}])
        self.assertIn('[Jev gate]', out1)
        self.assertNotIn('[Jev gate]', out2)


if __name__ == '__main__':
    unittest.main()
