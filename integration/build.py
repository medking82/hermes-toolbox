"""Build from an audited stock tree and corresponding built candidate."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from install import digest, require

BASES = {'e84079c39520fd83a678a41cbeaab2c01dc4c114', 'bfc3c81caa2837c53baa6930c3c9a458b1c0acc0'}
ROOT = Path(__file__).resolve().parent
HOST = '''agent/turn_context.py agent/toolbox_team.py agent/subagents/spawn.py hermes_cli/plugins_context.py
agent/agent_init.py agent/client_lifecycle.py agent/conversation_loop.py
agent/conversation_compression.py agent/conversation_compression_telemetry.py
gateway/session_controls.py gateway/toolbox_status.py tui_gateway/contracts/canonical.py
agent/native_compaction.py agent/prepared_compaction.py agent/turn_response_intake.py
agent/subscription_summary.py gateway/session_local.py gateway/session_mutation_compress.py
gateway/session_tui_config.py hermes_cli/config_defaults.py hermes_cli/models.py
apps/desktop/src/app/chat/composer/index.tsx apps/desktop/src/app/chat/composer/plugin-ghost.ts
apps/desktop/src/app/redesign/portal-composer.css apps/desktop/src/sdk/index.ts'''.split()


def build(stock, host, output):
    revision = subprocess.check_output(['git', '-C', str(stock), 'rev-parse', 'HEAD'], text=True).strip()
    require(revision in BASES, 'unsupported base')
    for root in (stock, host):
        require(subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip() == revision, 'wrong base')
    dist = Path('apps/desktop/dist')
    stamp = dist / 'hermes-build.json'
    old_info = json.loads((stock / stamp).read_bytes())
    target = old_info['platform'] + '-' + old_info['arch']
    candidate = json.loads((host / stamp).read_bytes())
    require(target in ('linux-x64', 'darwin-arm64') and target == candidate['platform'] + '-' + candidate['arch'], 'unsupported build pair')
    records = []
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        # Reconstruct the reviewed host sources independently of the build tree.
        expected = out / 'expected'
        expected.mkdir()
        for name in HOST:
            if (stock / name).is_file():
                (expected / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stock / name, expected / name)
        subprocess.run(['git', 'apply', str(ROOT / 'host.patch')], cwd=expected, check=True)
        subprocess.run(['git', 'apply', str(ROOT / 'team.patch')], cwd=expected, check=True)
        shutil.copyfile(ROOT / 'toolbox_team.py', expected / 'agent/toolbox_team.py')
        shutil.copyfile(ROOT / 'toolbox_status.py', expected / 'gateway/toolbox_status.py')
        (out / 'objects').mkdir()

        def add(label, name, old, new):
            if new is not None:
                require((str(Path.home()) + '/').encode() not in new, 'local path in ' + str(name))
                (out / 'objects' / str(digest(new))).write_bytes(new)
            records.append(dict(root=label, path=str(name), before=digest(old), after=digest(new)))

        for name in HOST:
            old = (stock / name).read_bytes() if (stock / name).exists() else None
            if old is not None:
                require(old == subprocess.check_output(['git', '-C', str(stock), 'show', 'HEAD:' + name]), name)
            new = (host / name).read_bytes()
            require(new.removesuffix(b'\n') == (expected / name).read_bytes().removesuffix(b'\n'),
                    'unreviewed host changes: ' + name)
            add('source', name, old, new)
            if name.endswith('.py'):
                add('workspace', name, old, new)
        for name in sorted({p.relative_to(root) for root in (stock, host) for p in (root / dist).rglob('*') if p.is_file()}):
            old = (stock / name).read_bytes() if (stock / name).exists() else None
            new = (host / name).read_bytes() if (host / name).exists() else None
            if name == stamp:
                info = json.loads((host / name).read_bytes())
                for item in info['inputs']['prepared']:
                    item['path'] = str(Path(item['path']).relative_to(host))
                new = json.dumps(info).encode()
            if old != new:
                add('source', name, old, new)
        for name in ['__init__.py', 'compact.py', 'roles.py', 'plugin.yaml', 'desktop/plugin.js', 'README.md']:
            add('profile', 'plugins/hermes-toolbox/' + name, None, (ROOT.parent / name).read_bytes())
        raw = json.dumps(dict(revision=revision, target=target, stock_hash=old_info['outputHash'], files=records), indent=2).encode()
        (out / 'manifest.json').write_bytes(raw)
        (out / 'install.py').write_text((ROOT / 'install.py').read_text().replace('BUILD_MANIFEST_SHA', str(digest(raw))))
        shutil.rmtree(expected)
        shutil.copyfile(stock / 'LICENSE', out / 'LICENSE-Hermes')
        shutil.copyfile(ROOT / 'INSTALL.md', out / 'INSTALL.md')
        with tarfile.open(output, 'x:gz') as archive:
            archive.add(out, arcname='bundle')
        print(output, len(records), digest(output.read_bytes()))


if __name__ == '__main__':
    build(*(Path(arg).resolve() for arg in sys.argv[1:]))
