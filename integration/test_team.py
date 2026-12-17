"""Synthetic direct subscriptions only; never load real credentials."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import toolbox_team as team


class Routing(unittest.TestCase):
    def fixture(self):
        import sys
        from pathlib import Path
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
        from importlib import import_module
        fixture=import_module('test_toolbox').Contract()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        return fixture

    def test_depth_check_reaches_tool_result_without_dispatch(self):
        import json
        from tools.calls import _apply_transform_tool_result_hook
        from tools.context import CallIds
        from hermes_cli import lifecycle
        fixture=self.fixture()
        fixture.set('depth','auto')
        fixture.hooks['pre_llm_call'](session_id='a',turn_id='test',platform='desktop',user_message='修改标题')
        def hook(name,**kw):
            return [fixture.hooks[name](**kw)]
        with patch.object(lifecycle,'has_hook',return_value=True),patch.object(lifecycle,'invoke_hook',side_effect=hook):
            def run(call,tool,result):
                ids=CallIds(session_id='a',turn_id='test',tool_call_id=call)
                return json.loads(_apply_transform_tool_result_hook(tool,{},json.dumps(result),10,ids))
            write=run('w','patch',dict(success=True,verified=True))
            self.assertIn('toolbox_depth',write)
            self.assertEqual(fixture.call('collaboration')['depth'],'deep')
            self.assertNotIn('toolbox_depth',run('e1','terminal',dict(exit_code=1)))
            self.assertIn('toolbox_depth',run('e2','terminal',dict(exit_code=1)))
            report=fixture.call('collaboration')
            self.assertEqual(report['depth'],'rigorous')
            self.assertEqual(report['depthChecks'],['edit','retry'])
            self.assertEqual(report['delegation'],'unobserved')
            fixture.send.assert_not_called()

    def test_same_defect_four_depths(self):
        """Replay identical local work; the driver, not a model, chooses the edits."""
        import json, subprocess, sys, tempfile
        from pathlib import Path
        from tools.calls import _apply_transform_tool_result_hook
        from tools.context import CallIds
        from hermes_cli import lifecycle
        for mode in ('normal','deep','rigorous','auto'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                fixture=self.fixture()
                fixture.set('depth',mode)
                start=fixture.hooks['pre_llm_call'](session_id='a',turn_id='same',platform='desktop',user_message='修复边界错误')
                root=Path(tmp)
                (root/'test_limit.py').write_text('import unittest\nfrom limit import allowed\nclass Case(unittest.TestCase):\n def test_boundary(self):\n  self.assertTrue(allowed(4))\n  self.assertFalse(allowed(5))\n')
                code=root/'limit.py'
                code.write_text('def allowed(n): return n < 4\n')
                def invoke(name,**kw):
                    return [fixture.hooks[name](**kw)]
                def event(i,tool,args,data):
                    ids=CallIds(session_id='a',turn_id='same',tool_call_id=str(i))
                    fixture.hooks['pre_tool_call'](tool_name=tool,args=args,**ids.hook_kwargs())
                    wire=_apply_transform_tool_result_hook(tool,args,json.dumps(data),1,ids)
                    value=json.loads(wire)
                    hint=value.pop('toolbox_depth','')
                    self.assertEqual(value,data)
                    return hint
                def run(i,expected,command='python -m unittest test_limit'):
                    p=subprocess.run([sys.executable,'-B',*command.split()[1:]],cwd=tmp,capture_output=True,timeout=8)
                    self.assertEqual(p.returncode,expected)
                    return event(i,'terminal',dict(command=command,workdir=tmp),dict(exit_code=p.returncode))
                def edit(i,condition):
                    code.write_text('def allowed(n): return '+condition+'\n')
                    return event(i,'write_file',dict(path=str(code)),dict(bytes_written=code.stat().st_size,verified=True))
                def state():
                    return fixture.call('collaboration').get('recheck')
                with patch.object(lifecycle,'has_hook',return_value=True),patch.object(lifecycle,'invoke_hook',side_effect=invoke):
                    run(1,1)
                    retry=run(2,1)
                    first=edit(3,'n <= 5')
                    wrong=run(4,1)
                    pending=state()
                    edit(5,'n <= 4')
                    run(6,0,'python -m unittest -h')
                    unrelated=state()
                    passed=run(7,0)
                    final=state()
                    self.assertEqual('counterexample' in passed,mode in ('rigorous','auto'))
                    self.assertFalse(run(9,0))
                    print(mode, 'start:',bool(start),'retry:',bool(retry),'edit:',bool(first),'retest:',pending,unrelated,final)
                    fixture.send.assert_not_called()
                    if mode=='normal':
                        self.assertFalse(any([start,retry,first,wrong,pending,unrelated,final]))
                    else:
                        self.assertTrue(retry and first)
                        self.assertEqual((pending,unrelated,final),('failed','pending','passed'))
                        self.assertIn('still fails',wrong)
                        self.assertNotIn(tmp,str(fixture.call('collaboration')))
                        edit(8,'n < 4')
                        self.assertEqual(state(),'pending')

    def test_integrated_hook_to_native_spawn(self):
        from agent import toolbox_team as host
        from agent.subagents.spawn import _routes_for
        from hermes_cli.plugins_context import PluginContext
        fixture=self.fixture()
        ctx=fixture.rpc['settings'].__self__.ctx
        ctx.plugin_id='hermes-toolbox'
        ctx.toolbox_direct=lambda *args: PluginContext.toolbox_direct(ctx,*args)
        fixture.set('dispatch','smart')
        fixture.set('council','smart')
        parent=SimpleNamespace(session_id='a',_current_turn_id='t',model='gpt-6-sol',provider=team.CODEX,tools=[],
                               api_key='offline',base_url=team.ORIGIN[team.CODEX],api_mode='codex_responses')
        row=SimpleNamespace(runtime_api_key='offline',auth_type='oauth',runtime_base_url=parent.base_url)
        pool=SimpleNamespace(entries=lambda:[row],_entry_needs_refresh=lambda e:False)
        def start(text,turn):
            parent._current_turn_id=turn
            return host.run_hooks(parent,fixture.hooks['pre_llm_call'],session_id='a',turn_id=turn,platform='desktop',user_message=text)
        with patch('agent.credential_pool.load_pool',return_value=pool), patch.object(host,'catalog',return_value={
                'gpt-6-sol':False,'gpt-6-astra':False,'gpt-6-terra':True}),patch.object(host,'advice',return_value='Synthetic check') as send:
            self.assertNotIn('Synthetic check',start('What color is this?', 'simple'))
            from gateway.toolbox_status import snapshot
            observed=[]
            def replying(*args):
                observed.append(snapshot(parent,None).get('advising'))
                return 'Synthetic check'
            send.side_effect=replying
            self.assertIn('Synthetic check',start('Review the production database migration','risk'))
            self.assertEqual(observed,[True])
            self.assertIs(snapshot(parent,None)['advising'],False)
            tasks=[dict(goal='Look up docs',context='[role:research]')]
            self.assertIsNone(fixture.hooks['pre_tool_call'](tool_name='delegate_task',args={'tasks':tasks},session_id='a',turn_id='risk'))
            routes,error=_routes_for(tasks,{},None,parent)
            self.assertIsNone(error)
            self.assertEqual(routes[0].creds['model'],'gpt-6-terra')
            self.assertNotIn('offline',str(routes[0].report()))
            child=SimpleNamespace(provider=parent.provider,model='gpt-6-terra',api_key='offline',api_mode=parent.api_mode,
                                  base_url=parent.base_url,_credential_pool=None,_fallback_chain=[],_toolbox_fixed='gpt-6-terra')
            child._toolbox_grant=parent._toolbox_workers
            self.assertTrue(host.can_start(parent,child))
            child.api_key='rotated'
            self.assertFalse(host.can_start(parent,child))
            child.api_key='offline'
            fixture.set('dispatch','off')
            self.assertFalse(host.can_start(parent,child))
            self.assertTrue(_routes_for(tasks,{},None,parent)[1])
            start('不要委派，检查数据库迁移','private')
            self.assertEqual(send.call_count,1)
            pool.entries=lambda:[row,row]
            start('Review production database migration','unknown')
            self.assertEqual(send.call_count,1)

    def test_native_routing_and_revocation(self):
        parent=SimpleNamespace(session_id='a',_current_turn_id='t',model='gpt-6-sol',provider=team.CODEX,tools=[])
        valid=[True]
        def start(**event):
            return team.connect('a','t',lambda:valid[0],{'routing':'smart','dispatch':'always','council':'always'},'Compare options')
        with patch.object(team,'identity',return_value=(team.CODEX,parent.model,'synthetic')), \
             patch.object(team,'catalog',return_value={'gpt-6-'+f:False for f in ('astra','sol','terra')}), \
             patch.object(team,'advice',return_value='Check the input.') as send:
            self.assertIn('Check the input.',team.run_hooks(parent,start,turn_id='t'))
            self.assertEqual(send.call_args.args[1],'gpt-6-astra')
            tasks=[{'goal':'Read docs','context':'[role:research]'}, {'goal':'Review','context':'[role:review]'}]
            routes,err=team.route_batch(parent,tasks,{})
            self.assertIsNone(err)
            self.assertEqual([r.creds['model'] for r in routes],['gpt-6-terra',parent.model])
            self.assertTrue(all(r.routing_cfg['fallback_providers']==[] for r in routes))
            self.assertTrue(team.route_batch(parent,tasks,{'model':'override'})[1])
            valid[0]=False
            self.assertTrue(team.route_batch(parent,tasks,{})[1])
            self.assertEqual(send.call_count,1)

    def test_ladder_and_workers(self):
        for provider, names, advice, workers in (
            ('openai-codex','luna terra sol astra','terra sol astra astra','terra terra sol'),
            ('anthropic','haiku sonnet opus mythos fable','sonnet opus mythos fable mythos','haiku sonnet sonnet')):
            def model(f):
                return 'gpt-6.10-'+f if provider=='openai-codex' else 'claude-'+f+'-5-10'
            catalog = {model(f) for f in names.split()} | {'gpt-6.9-terra','gpt-7-terra-preview'}
            for f, up in zip(names.split(), advice.split()):
                def pick(role, pref='smart'):
                    return team.select(provider,model(f),role,catalog,pref)
                self.assertEqual(pick('advisor'),model(up))
                self.assertEqual(pick('review'),model(f))
                for role, family in zip(('research','implement','analyze'),workers.split()):
                    self.assertEqual(pick(role),model(family))
                    self.assertEqual(pick(role,'main'),model(f))
                    self.assertEqual(pick(role,model(up)),model(up))
                with self.assertRaises(ValueError):
                    pick('advisor','unavailable')

    def test_no_cross_provider_or_missing_main(self):
        for models in (set(),{'gpt-6-sol'},{'gpt-6-terra','claude-sonnet-5'}):
            with self.assertRaises(ValueError):
                team.select('openai-codex','gpt-6-terra','advisor',models,'smart')
