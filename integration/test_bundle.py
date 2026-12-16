"""Exercise the unpacked installer with explicit disposable paths only."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys


def check(bundle, source, workspace, home):
    assert (home / 'isolated-test').is_file()
    def call(action, ok=True):
        p = subprocess.run([sys.executable, '-B', str(bundle / 'install.py'), action,
                            '--source', str(source), '--workspace', str(workspace), '--home', str(home)],
                           capture_output=True, text=True)
        assert (p.returncode == 0) == ok, (action, p.stdout, p.stderr)
        print(action, p.stdout.strip() or p.stderr.strip()[-180:])
        return p.stdout + p.stderr

    def snapshot():
        return {str(f): hashlib.sha256(f.read_bytes()).digest() for root in (source, workspace, home / 'plugins')
                for f in root.rglob('*') if f.is_file() and not set(f.parts).intersection({'.git', 'node_modules', '__pycache__', '.venv'})}

    before = snapshot()
    assert 'ready' in call('check')
    assert before == snapshot()
    target = workspace / 'agent/agent_init.py'
    original = target.read_bytes()
    target.write_bytes(original + b'# local change\n')
    assert 'agent_init.py' in call('apply', False)
    target.write_bytes(original)
    assert snapshot() == before
    (home / 'plugins').mkdir(exist_ok=True)
    dest = home / 'plugins/hermes-toolbox'
    dest.symlink_to(workspace)
    assert 'symlink' in call('apply', False)
    dest.unlink()
    assert 'installed' in call('apply')
    assert 'installed' in call('verify')
    assert 'installed' in call('apply')
    assert target.read_bytes() != original
    assert target.read_bytes() == (source / 'agent/agent_init.py').read_bytes()
    assert (dest / 'desktop/plugin.js').is_file()
    changed = target.read_bytes()
    target.write_bytes(changed + b'# drift\n')
    assert 'agent_init.py' in call('rollback', False)
    assert (dest / 'plugin.yaml').exists()
    target.write_bytes(changed)
    assert 'restored' in call('rollback')
    assert before == snapshot()
    assert not dest.exists()
    print('PASS full file inventory restored')
    call('apply')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for item in ('bundle', 'source', 'workspace', 'home'):
        ap.add_argument(item, type=Path)
    check(**vars(ap.parse_args()))
