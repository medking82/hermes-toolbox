"""Build from an audited stock tree and corresponding built candidate."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from install import digest, require

BASE = 'e84079c39520fd83a678a41cbeaab2c01dc4c114'
ROOT = Path(__file__).resolve().parent
HOST = '''agent/agent_init.py agent/client_lifecycle.py agent/conversation_loop.py
agent/native_compaction.py agent/prepared_compaction.py agent/turn_response_intake.py
agent/subscription_summary.py gateway/session_local.py gateway/session_mutation_compress.py
gateway/session_tui_config.py hermes_cli/config_defaults.py hermes_cli/models.py
apps/desktop/src/app/chat/composer/index.tsx apps/desktop/src/app/chat/composer/plugin-ghost.ts
apps/desktop/src/app/redesign/portal-composer.css apps/desktop/src/sdk/index.ts'''.split()


def build(stock, host, output):
    for root in (stock, host):
        require(subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip() == BASE, 'wrong base')
    dist = Path('apps/desktop/dist')
    stamp = dist / 'hermes-build.json'
    old_info = json.loads((stock / stamp).read_bytes())
    records = []
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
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
        raw = json.dumps(dict(revision=BASE, stock_hash=old_info['outputHash'], files=records), indent=2).encode()
        (out / 'manifest.json').write_bytes(raw)
        (out / 'install.py').write_text((ROOT / 'install.py').read_text().replace('BUILD_MANIFEST_SHA', str(digest(raw))))
        shutil.copyfile(stock / 'LICENSE', out / 'LICENSE-Hermes')
        shutil.copyfile(ROOT / 'INSTALL.md', out / 'INSTALL.md')
        with tarfile.open(output, 'x:gz') as archive:
            archive.add(out, arcname='bundle')
        print(output, len(records), digest(output.read_bytes()))


if __name__ == '__main__':
    build(*(Path(arg).resolve() for arg in sys.argv[1:]))
