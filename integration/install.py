"""Offline installer for an explicitly selected, stopped Hermes installation."""
import argparse
from contextlib import contextmanager, nullcontext
import fcntl
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MANIFEST_SHA = 'BUILD_MANIFEST_SHA'


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def path_at(root, name):
    rel = Path(name)
    require(rel.parts and not rel.is_absolute() and '..' not in rel.parts, 'unsafe path')
    p = root
    for part in rel.parts:
        p = p / part
        require(not p.is_symlink(), f'symlink refused: {p}')
    return p


def read(p):
    if not p.exists():
        return None
    require(p.is_file() and p.stat().st_nlink == 1, f'not a regular private file: {p}')
    return p.read_bytes()


def replace(p, data, mode=0o644):
    if data is None:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def locked(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


LEGACY = ('plugins/same-account-compression', 'plugins/compression-panel', 'plugins/direct-team',
          'desktop-plugins/compression-panel', 'desktop-plugins/direct-team',
          'desktop-plugins/neo-next-prompt', 'desktop-plugins/chat-reading-width',
          'desktop-plugins/typing-guard')


def legacy_plan(home, state, meta, action, archive):
    require(not archive or action in ('check', 'apply'), 'archive only with check or apply')
    standalone = path_at(home, 'desktop-plugins/hermes-toolbox')
    if standalone.exists():
        # Electron mirrors unified packages on startup and prunes them on uninstall.
        raw = read(path_at(standalone, '.hermes-package.json'))
        marker = json.loads(raw) if raw else None
        source = path_at(home, 'plugins/hermes-toolbox/desktop')
        require(meta and isinstance(marker, dict) and marker.get('package') == 'hermes-toolbox'
                and marker.get('source') == str(source) and not marker.get('linked')
                and read(path_at(standalone, 'plugin.js')) == read(path_at(source, 'plugin.js')),
                'separate or modified Desktop Toolbox already present')
    names = meta.get('archived', [])
    require(isinstance(names, list) and all(n in LEGACY for n in names), 'invalid archive list')
    moves = []
    for name in LEGACY:
        live = path_at(home, name)
        saved = path_at(state, 'legacy/' + name)
        if name in names:
            require(saved.is_dir() != live.is_dir() and not (saved.exists() and live.exists()),
                    'missing or conflicting legacy archive: ' + name)
            if not saved.exists():
                require(action == 'rollback' and meta['phase'] in ('applying', 'restoring'),
                        'legacy component reappeared: ' + name)
            elif action == 'rollback':
                moves.append((saved, live))
        elif live.exists():
            require(not meta and archive and live.is_dir(), 'legacy component: ' + name)
            require(live.stat().st_dev == home.stat().st_dev, 'legacy directory on another volume')
            moves.append((live, saved))
    return moves


def run(action, source, home, workspace=None, source_runtime=False, archive_legacy=False):
    raw = (HERE / 'manifest.json').read_bytes()
    require(digest(raw) == MANIFEST_SHA, 'manifest mismatch')
    manifest = json.loads(raw)
    require(source_runtime == (workspace is None), 'select exactly one runtime layout')
    roots = {'source': source, 'profile': home}
    if workspace is not None:
        roots['workspace'] = workspace
    for key, root in roots.items():
        require(root.is_absolute() and root.resolve() == root and root.is_dir(), f'{key}: use an existing canonical absolute path')
    require(source != workspace and home not in (source, workspace), 'expected separate source, workspace and profile')
    rev = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    require(rev == manifest['revision'], 'unsupported Hermes revision; no changes')
    state = path_at(home, '.toolbox-overlay-v1')
    receipt = path_at(state, 'receipt.json')
    plugin = path_at(home, 'plugins/hermes-toolbox')
    with locked(source), (locked(workspace) if workspace else nullcontext()), locked(home):
        meta: dict = json.loads(read(receipt) or b'{}')
        target = {('linux', 'x86_64'): 'linux-x64', ('darwin', 'arm64'): 'darwin-arm64'}.get((sys.platform, platform.machine()))
        require(target and target == manifest['target'], 'unsupported platform; no changes')
        identity = dict(bundle=MANIFEST_SHA, roots={k: str(v) for k, v in roots.items()})
        if meta:
            require(meta['identity'] == identity, 'different installation or bundle; use its original rollback')
        else:
            require(not state.exists(), 'unfinished backup: inspect before retry')
            require(not plugin.exists(), 'existing Toolbox: use a clean profile or remove the previous version first')
            require(action in ('check', 'apply'), 'no recorded installation')
        moves = legacy_plan(home, state, meta, action, archive_legacy)
        rows = []
        stamp = 'apps/desktop/dist/hermes-build.json'
        stamp_hash = meta.get('stamp_hash')
        if not meta:
            initial = read(path_at(source, stamp))
            require(initial and json.loads(initial)['outputHash'] == manifest['stock_hash'], 'unsupported Desktop build')
            stamp_hash = digest(initial)
        require(isinstance(stamp_hash, str) and len(stamp_hash) == 64 and all(c in '0123456789abcdef' for c in stamp_hash), 'invalid stamp')
        for entry in manifest['files']:
            if source_runtime and entry['root'] == 'workspace':
                continue
            name = entry['path']
            target = path_at(roots[entry['root']], name)
            new = read(path_at(HERE, 'objects/' + entry['after'])) if entry['after'] else None
            require(digest(new) == entry['after'], 'damaged bundle: ' + name)
            if name == stamp:
                if new is None:
                    raise ValueError('missing build receipt')
                info = json.loads(new)
                for item in info['inputs']['prepared']:
                    item['path'] = str(source / item['path'])
                new = (json.dumps(info, indent=2) + '\n').encode()
                entry = dict(entry, before=stamp_hash, after=digest(new))
            current = read(target)
            actual = digest(current)
            if not meta:
                allowed = [entry['before']]
            elif meta['phase'] == 'installed' and action != 'rollback':
                allowed = [entry['after']]
            else:
                allowed = [entry['before'], entry['after']]
            require(actual in allowed, 'unexpected contents: ' + str(target))
            backup = path_at(state, 'original/' + str(entry['before']))
            old = read(backup) if meta and entry['before'] else (None if meta else current)
            require(digest(old) == entry['before'], 'damaged backup: ' + name)
            rows.append((target, current, old, new, backup))
        if action in ('check', 'verify') or (action == 'apply' and meta.get('phase') == 'installed'):
            if action == 'verify':
                require(meta.get('phase') == 'installed', 'interrupted installation; rollback required')
            print(meta.get('phase', 'ready'), len(rows), 'verified targets', rev)
            return
        if action == 'apply':
            require(not meta, 'interrupted installation; rollback before retry')
            state.mkdir(mode=0o700)
            modes = []
            for target, current, old, new, backup in rows:
                modes.append(target.stat().st_mode & 0o777 if current is not None else 0o644)
                if old is not None and not backup.exists():
                    replace(backup, old, 0o600)
                require(digest(read(backup)) == digest(old), 'backup verification failed')
            meta = dict(identity=identity, phase='applying', modes=modes, stamp_hash=stamp_hash,
                        archived=[str(src.relative_to(home)) for src, _ in moves])
        else:
            meta['phase'] = 'restoring'
        replace(receipt, json.dumps(meta).encode(), 0o600)
        touched = []
        moved = []
        try:
            for src, dst in moves:
                dst.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                require(not os.path.lexists(dst), 'legacy destination occupied')
                src.rename(dst)
                moved.append((src, dst))
            for i, (target, current, old, new, backup) in enumerate(rows):
                data = old if action == 'rollback' else new
                require(read(target) == current, f'concurrent edit: {target}')
                if data != current:
                    replace(target, data, meta['modes'][i])
                    touched.append((target, current, data, meta['modes'][i]))
                require(read(target) == data, f'verification failed: {target}')
        except BaseException:
            for target, original, expected, mode in reversed(touched):
                if read(target) == expected:
                    replace(target, original, mode)
            for src, dst in reversed(moved):
                if not os.path.lexists(src):
                    dst.rename(src)
            raise
        if action == 'rollback':
            for name in ('legacy/plugins', 'legacy/desktop-plugins', 'legacy'):
                directory = state / name
                if directory.is_dir():
                    directory.rmdir()
            for directory in (plugin / 'desktop', plugin):
                if directory.is_dir():
                    try:
                        directory.rmdir()
                    except OSError:
                        pass  # Never remove untracked files or user data.
            receipt.unlink()
            for backup in {row[-1] for row in rows if row[2] is not None}:
                backup.unlink()
            (state / 'original').rmdir()
            state.rmdir()
            print('restored', len(rows), 'targets')
        else:
            meta['phase'] = 'installed'
            replace(receipt, json.dumps(meta).encode(), 0o600)
            print('installed', len(rows), 'targets; profile settings unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'apply', 'verify', 'rollback'])
    parser.add_argument('--archive-legacy', action='store_true', help='move known legacy plugin directories into the rollback backup')
    layout = parser.add_mutually_exclusive_group(required=True)
    layout.add_argument('--workspace', type=Path)
    layout.add_argument('--source-runtime', action='store_true')
    for key in ('source', 'home'):
        parser.add_argument('--' + key, type=Path, required=True)
    try:
        run(**vars(parser.parse_args()))
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
