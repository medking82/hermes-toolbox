"""Run with the target Hermes Python, no account or inference required."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from agent.subagents import routes


class Routing(unittest.TestCase):
    def test_role_bound_native_routes(self):
        source=Path(__file__).resolve().parents[1]/'__init__.py'
        spec=importlib.util.spec_from_file_location('toolbox_fixture',source)
        assert spec and spec.loader
        plugin=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'toolbox_fixture':plugin}):
            spec.loader.exec_module(plugin)
            ctx=Mock()
            plugin.register(ctx)
            ctx.register_delegation_provider.assert_called_once()
            backend=ctx.register_delegation_provider.call_args.args[0]
        self.assertEqual(backend.name,'hermes-toolbox')
        models={'research':'fixture-small','review':'fixture-large'}
        config={'backend':backend.name,'backends':{backend.name:models}}
        tasks=[{'goal':'Check fixtures','toolbox_role':role} for role in ('research','review','other')]
        with patch.object(routes,'_active_provider',return_value=backend):
            batch,error=routes.resolve_task_routes(tasks,config,SimpleNamespace())
        self.assertFalse(error)
        for route,expected in zip(batch,models.values()):
            self.assertFalse(route.error,route.error)
            self.assertEqual(route.creds['model'],expected)
            self.assertFalse(route.creds.get('provider'))
        self.assertTrue(batch[2].error)
        for invalid in ['http://invalid','../other','',False,'group/other']:
            with self.assertRaises(ValueError):
                backend.route_task(tasks[0],{'backends':{backend.name:{'research':invalid}}})
        with self.assertRaises(ValueError):
            backend.route_task(tasks[0],dict(config,provider='explicit'))


if __name__=='__main__':
    unittest.main()
