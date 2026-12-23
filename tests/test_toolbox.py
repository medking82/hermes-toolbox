"""Offline contracts for Hermes Toolbox 4; no provider traffic."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hermes_toolbox', ROOT / '__init__.py',
                                              submodule_search_locations=[str(ROOT)])
tb = importlib.util.module_from_spec(spec)
sys.modules['hermes_toolbox'] = tb
spec.loader.exec_module(tb)


class State(dict):
    def set(self, key, value):
        self[key] = json.loads(json.dumps(value))


class Ctx:
    def __init__(self):
        self.state = State()
        self.rpc, self.hooks, self.aux, self.tools = {}, {}, [], {}
        self.llm = SimpleNamespace(complete=Mock())
        self.child = False
        self.saved_backend = None
        self.delegation_backends = SimpleNamespace(
            list_backends=lambda: [{'name': 'default', 'label': 'Default', 'description': '', 'available': True, 'reason': ''},
                                   {'name': 'model_map', 'label': 'Model routes', 'description': '', 'available': True, 'reason': ''},
                                   {'name': 'broken', 'label': 'X', 'description': '', 'available': False, 'reason': 'no'}],
            set_global_backend=self.save_backend)

    def save_backend(self, name, *, session_key='', apply_now=False):
        self.saved_backend = (name, apply_now)

    def register_auxiliary_task(self, key, **_):
        self.aux.append(key)

    def register_tool(self, name, **kw):
        self.tools[name] = kw

    def register_rpc(self, name, fn):
        self.rpc[name] = fn

    def register_hook(self, name, fn):
        self.hooks[name] = fn

    def register_delegation_provider(self, provider):
        self.delegation = provider

    def in_delegated_child(self, **_):
        return self.child


BANNED = ('grants no tools', 'Keep the answer concise', 'Continue locally', 'could not verify', 'Do not assume permission')


class Toolbox4(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        tb.register(self.ctx)
        self.ctx.rpc['settings'].__self__.read_official = lambda: {}
        self.ctx.state[tb.STATE_KEY] = {'preset': 'smart', 'neo': True, 'ai': False}
        self.start = self.ctx.hooks['pre_llm_call']
        self.transform = self.ctx.hooks['transform_tool_result']
        self.end = self.ctx.hooks['post_llm_call']

    def send(self, text, sid='s', turn='t1', **kw):
        return self.start(session_id=sid, turn_id=turn, user_message=text, platform='desktop', **kw)

    def set(self, name, value):
        return self.ctx.rpc['settings']({'name': name, 'value': value}, session_id='s')

    # registration / settings ------------------------------------------------
    def test_registers_only_needed_surface(self):
        self.assertEqual(set(self.ctx.rpc), {'settings', 'status', 'predict', 'official', 'delegation', 'team', 'roles'})
        self.assertCountEqual(self.ctx.aux, ['toolbox_neo', 'toolbox_advise', 'toolbox_research',
                                             'toolbox_implement', 'toolbox_analyze', 'toolbox_review'])
        self.assertEqual(set(self.ctx.tools), {'subscription_team'})
        self.assertEqual(set(self.ctx.hooks), {'pre_llm_call', 'transform_tool_result', 'post_llm_call'})
        self.assertEqual(self.ctx.delegation.name, 'subscription_team')
        self.assertFalse(hasattr(tb, 'LocalContextEngine'), 'no context engine: the official compressor owns compaction')

    def test_defaults_and_validation(self):
        self.ctx.state.pop(tb.STATE_KEY)
        cfg = self.ctx.rpc['settings']({}, session_id='s')
        self.assertEqual((cfg['preset'], cfg['neo'], cfg['ai'], cfg['version']), ('off', True, False, tb.VERSION))
        self.assertEqual(self.send('修复登录报错'), '', 'task guidance is opt-in in 5.0')
        self.assertEqual(self.set('preset', 'deep')['preset'], 'deep')
        self.assertEqual(self.set('preset', 'bogus')['error'], 'invalid')
        self.assertEqual(self.set('neo', 'yes')['error'], 'invalid')
        self.assertEqual(self.set('workerLimit', 2)['error'], 'invalid')
        self.assertEqual(self.ctx.rpc['settings']({}, session_id='other')['preset'], 'deep', 'settings are global')
        self.ctx.state[tb.STATE_KEY] = {'preset': 'weird', 'neo': 1}
        cfg = self.ctx.rpc['settings']({}, session_id='s')
        self.assertEqual((cfg['preset'], cfg['neo']), ('off', True))

    # guidance ---------------------------------------------------------------
    def test_simple_messages_get_nothing(self):
        for text in ('你好', 'thanks!', '这个怎么读', 'What is the capital of France?', '', '好的'):
            self.assertEqual(self.send(text), '', text)

    def test_task_aware_guidance_never_restricts(self):
        cases = {
            'Hermes Toolbox 始终觉得不智能不好用 怎么优化迭代': 'debug',
            '登录接口报错 500，帮我排查原因': 'debug',
            '给设置页实现一个导出功能，并补测试': 'code',
            '把生产数据库迁移到新集群': 'risk',
            '重构整个插件，所有模块都要改': 'large',
            '为什么 rustdesk 连不上': 'debug',
            '把这个仓库推送到 GitHub': 'risk',
            'PD2 opening 4K 重绘 全部做完': 'large',
        }
        for text, kind in cases.items():
            hint = self.send(text)
            self.assertTrue(hint.startswith('[Toolbox] '), text)
            self.assertIn(tb.HINTS[kind], hint, text)
            for banned in BANNED:
                self.assertNotIn(banned, hint)
            self.assertLess(len(hint), 900)

    def test_deep_adds_verification_and_off_is_silent(self):
        self.set('preset', 'deep')
        self.assertIn(tb.HINTS['deep'], self.send('修复登录报错'))
        self.assertEqual(self.send('你好'), '', 'deep does not touch simple chat')
        self.set('preset', 'off')
        self.assertEqual(self.send('修复登录报错'), '')

    def test_continuation_uses_previous_request(self):
        history = [{'role': 'user', 'content': '重构 Toolbox 插件并补测试'}, {'role': 'assistant', 'content': 'ok'}]
        self.assertIn(tb.HINTS['code'], self.send('开始吧', conversation_history=history))
        self.assertEqual(self.send('开始吧', conversation_history=[]), '')

    def test_subagents_get_no_guidance(self):
        self.assertEqual(self.send('修复登录报错', parent_session_id='parent'), '')
        self.ctx.child = True
        self.assertEqual(self.send('修复登录报错'), '')

    # tool results -----------------------------------------------------------
    def tool(self, name, result, args=None, status='ok', turn='t1'):
        return self.transform(tool_name=name, args=args or {}, result=json.dumps(result), session_id='s',
                              turn_id=turn, status=status)

    def test_failure_streak_nudges_once(self):
        self.send('修复登录报错')
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}))
        out = json.loads(self.tool('terminal', {'exit_code': 1, 'output': 'boom'}))
        self.assertIn('Two failures', out['toolbox_hint'])
        self.assertEqual(out['output'], 'boom', 'original result preserved')
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}))
        self.assertIn('Four failures', json.loads(self.tool('terminal', {'exit_code': 2}))['toolbox_hint'])
        self.assertIsNone(self.tool('terminal', {'exit_code': 0}))
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}))
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}), 'retry nudge is once per turn')

    def test_edit_nudge_then_test_tracking(self):
        self.send('给设置页实现一个导出功能')
        self.assertIn('Run the relevant test', json.loads(self.tool('patch', {'success': True}))['toolbox_hint'])
        self.assertIsNone(self.tool('write_file', {'bytes_written': 3}))
        self.assertIsNone(self.tool('terminal', {'exit_code': 0}, {'command': 'cd x && python3 -m unittest discover'}))
        status = self.ctx.rpc['status']({}, session_id='s')
        self.assertEqual((status['kinds'], status['nudges'], status['edits']), (['code'], ['edit', 'tested'], 2))

    def test_tool_nudges_respect_turn_preset_and_shape(self):
        self.send('你好')
        self.assertIsNone(self.tool('patch', {'success': True}), 'no edit nudge for unclassified chat')
        self.set('preset', 'off')
        self.send('修复登录报错', turn='t2')
        self.tool('terminal', {'exit_code': 1}, turn='t2')
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}, turn='t2'))
        self.set('preset', 'smart')
        self.send('修复登录报错', turn='t3')
        self.assertIsNone(self.transform(tool_name='terminal', args={}, result='plain text', session_id='s',
                                         turn_id='t3', status='error'))
        self.assertIsNone(self.tool('terminal', {'exit_code': 1}, turn='stale'))

    # neo --------------------------------------------------------------------
    def test_next_intent(self):
        self.assertEqual(tb.next_intent('改好了。但是集成测试还没跑，待验证'), 'verify')
        self.assertEqual(tb.next_intent('构建失败：缺少依赖'), 'failure')
        self.assertIsNone(tb.next_intent('之前失败。现在全部通过'))
        self.assertEqual(tb.next_intent('改动未提交'), 'commit')
        self.assertEqual(tb.next_intent('要重启 Hermes 才会生效'), 'restart')
        self.assertIsNone(tb.next_intent('完成。'))

    def test_local_prediction(self):
        self.assertEqual(self.ctx.rpc['predict']({}, session_id='s')['status'], 'waiting')
        self.end(session_id='s', turn_id='t1', user_message='修一下', assistant_response='修好了，但测试还没跑，待验证')
        self.assertEqual(self.ctx.rpc['predict']({}, session_id='s'), {'status': 'local', 'intent': 'verify'})
        self.ctx.llm.complete.assert_not_called()

    def test_ai_prediction_and_filtering(self):
        self.set('ai', True)
        self.ctx.llm.complete.return_value = SimpleNamespace(text='跑一下回归测试', model='m1')
        self.end(session_id='s', turn_id='t1', user_message='修一下', assistant_response='已修改 foo.py。\n```\ncode token=abc\n```')
        r = self.ctx.rpc['predict']({}, session_id='s')
        self.assertEqual((r['status'], r['hint'], r['model']), ('ai', '跑一下回归测试', 'm1'))
        prompt = self.ctx.llm.complete.call_args.kwargs['messages'][1]['content']
        self.assertNotIn('token=abc', prompt, 'code blocks and secrets are not sent')
        self.assertEqual(self.ctx.rpc['predict']({}, session_id='s')['hint'], '跑一下回归测试', 'cached')
        self.assertEqual(self.ctx.llm.complete.call_count, 1)
        for bad in ('NONE', 'line1\nline2', 'x' * 200, 'use password hunter2'):
            self.assertIsNone(tb.clean_hint(bad), bad)
        self.ctx.llm.complete.side_effect = RuntimeError('down')
        self.end(session_id='s', turn_id='t2', user_message='a', assistant_response='构建失败')
        r = self.ctx.rpc['predict']({}, session_id='s')
        self.assertEqual((r['status'], r['intent'], r['error']), ('local', 'failure', 'RuntimeError'))

    def test_steps_aside_for_official_suggestions(self):
        self.box().read_official = lambda: {'display': {'prompt_suggestions': True}}
        self.assertTrue(self.ctx.rpc['settings']({}, session_id='s')['officialNeo'])
        self.set('ai', True)
        self.end(session_id='s', turn_id='t1', user_message='a', assistant_response='构建失败')
        self.assertEqual(self.ctx.rpc['predict']({}, session_id='s'), {'status': 'official'})
        self.ctx.llm.complete.assert_not_called()

    def test_neo_off_stores_nothing(self):
        self.set('neo', False)
        self.end(session_id='s', turn_id='t1', user_message='a', assistant_response='构建失败')
        self.assertEqual(self.ctx.rpc['predict']({}, session_id='s')['status'], 'waiting')

    # official features / cache ---------------------------------------------------
    def box(self):
        return self.ctx.rpc['settings'].__self__

    def test_official_summary_reads_moa_delegation_compression(self):
        self.box().read_official = lambda: {
            'moa': {'default_preset': 'review', 'presets': {'review': {
                'reference_models': [{'provider': 'magpie', 'model': 'codex/gpt-6.1-sol'}],
                'aggregator': {'provider': 'magpie', 'model': 'claude/opus'}, 'enabled': True}}},
            'delegation': {'backend': 'model_map'},
            'context': {'engine': 'hermes-toolbox', 'same_account': True},
            'compression': {'prepare_ahead': True},
            'auxiliary': {'compression': {'provider': 'magpie', 'model': 'codex/gpt-6.1-terra'}},
            'prompt_caching': {'cache_ttl': '1h'}}
        r = self.ctx.rpc['official']({}, session_id='s')
        self.assertEqual(r['moa']['presets'], [{'name': 'review', 'enabled': True, 'aggregator': 'magpie:claude/opus',
                                                'references': ['magpie:codex/gpt-6.1-sol']}])
        self.assertEqual((r['moa']['default'], r['delegation']['backend']), ('review', 'model_map'))
        self.assertEqual([b['name'] for b in r['delegation']['backends']], ['default', 'model_map', 'broken'])
        c = r['compression']
        self.assertEqual((c['engine'], c['prepareAhead'], c['model']),
                         ('hermes-toolbox', True, 'magpie:codex/gpt-6.1-terra'))
        self.assertEqual(r['cache']['ttl'], '1h')
        self.box().read_official = lambda: {}
        r = self.ctx.rpc['official']({}, session_id='s')
        self.assertEqual((r['moa']['presets'], r['compression']['engine'], r['compression']['model']), ([], 'compressor', None))

    def test_unavailable_and_disabled_settings_are_not_host_defaults(self):
        self.box().read_official = lambda: None
        self.assertFalse(self.ctx.rpc['official']({})['available'])
        for off in [None, False, 'off', 'disabled']:
            info = tb.official_summary({'compression': {'enabled': 'no', 'prepare_ahead': 'false'},
                                        'auxiliary': {'compression': {'provider': 'ollama'}},
                                        'prompt_caching': {'cache_ttl': off}})
            self.assertEqual(info['cache']['ttl'], 'off')
            self.assertFalse(info['compression']['prepareAhead'])
            self.assertFalse(info['compression']['enabled'])
            self.assertEqual(info['compression']['provider'], 'ollama')
        self.assertEqual(tb.official_summary({})['cache']['ttl'], 'auto')
        self.assertTrue(tb.official_summary({'compression': {'prepare_ahead': 'on'}})['compression']['prepareAhead'])
        refs = [{'provider': 'test', 'model': 'one'}, {'provider': 'test', 'model': 'two', 'enabled': False}]
        info = tb.official_summary({'moa': {'presets': {'default': {'reference_models': refs}}}})
        self.assertEqual(info['moa']['presets'][0]['references'], ['test:one'])

    def test_delegation_switch_is_next_session_only(self):
        self.assertEqual(self.ctx.rpc['delegation']({'backend': 'broken'}, session_id='s')['error'], 'invalid')
        self.assertEqual(self.ctx.rpc['delegation']({'backend': 'nope'}, session_id='s')['error'], 'invalid')
        self.assertIsNone(self.ctx.saved_backend)
        self.ctx.rpc['delegation']({'backend': 'model_map'}, session_id='s')
        self.assertEqual(self.ctx.saved_backend, ('model_map', False), 'apply_now=False keeps the running prompt cache')

    def test_routes_hint_only_with_route_backend(self):
        self.box().read_official = lambda: {'delegation': {'backend': 'model_map'}}
        self.assertIn(tb.HINTS['routes'], self.send('重构整个插件，所有模块都要改'))
        self.assertNotIn(tb.HINTS['routes'], self.send('修复登录报错'))
        self.box().read_official = lambda: {'delegation': {'backend': 'default'}}
        self.assertNotIn(tb.HINTS['routes'], self.send('重构整个插件，所有模块都要改'))

    def test_guidance_is_cache_stable(self):
        # Same request -> byte-identical text: no timestamps, ids or counters that would vary the tail.
        texts = {self.send('给设置页实现一个导出功能', sid=f's{i}', turn=f't{i}') for i in range(5)}
        self.assertEqual(len(texts), 1)
        self.assertNotRegex(texts.pop(), r'\d{4}-\d{2}-\d{2}|[0-9a-f]{12,}')

    def test_guidance_reuses_replayed_notes_until_the_original_leaves_context(self):
        msg = '修复登录报错'
        note = self.send(msg)
        history = [{'role': 'user', 'content': msg, 'api_content': msg + '\n\n' + note}]
        saved = json.dumps(history)
        for _ in range(12):
            self.assertEqual(self.send(msg, conversation_history=history), '')
        self.assertEqual(json.dumps(history), saved)
        self.assertIn(tb.HINTS['risk'], self.send('部署到生产环境', conversation_history=history))
        self.assertEqual(self.send(msg, conversation_history=[{'role': 'user', 'content': 'summary'}]), note)
        self.assertEqual(self.send(msg, conversation_history=[{'role': 'assistant', 'content': note}]), note)
        self.assertEqual(self.send(msg, conversation_history=[{'role': 'user', 'content': [{'type': 'text', 'text': note}]}]), '')

    def test_ai_suggestion_reserves_one_call_per_reply_when_two_views_read(self):
        self.set('ai', True)
        self.end(session_id='s', assistant_response='I fixed it. Try now.', user_message='fix this')
        predict = lambda: self.ctx.rpc['predict']({}, session_id='s')
        def run(**kwargs):
            self.assertEqual(predict()['status'], 'waiting')
            return SimpleNamespace(text='Run the tests', model='local')
        self.ctx.llm.complete.side_effect = run
        self.assertEqual(predict()['status'], 'ai')
        self.ctx.llm.complete.assert_called_once()


if __name__ == '__main__':
    unittest.main()
