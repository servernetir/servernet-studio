#!/usr/bin/env python3
"""Apply only the reviewed Studio model-picker CI web bundle to its registered runtime."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import subprocess
import tempfile
import time
import zipfile


ROOT = Path('/home/servernetcloud')
APP = ROOT / 'studio-stage.sOsXeb/servernet'
DIST = APP / 'web/dist'
CONFIG = APP / 'runtime/config.json'
BACKUPS = ROOT / 'deploy-backups'
ORIGIN = 'https://studio.servernet.cloud'
REPO = 'servernetir/servernet-studio'
SOURCE_OLD = 'b32821a00912e1920c8b2b2ea87a76ed84aca1d1'
SOURCE_BASE = '50766e41098d0eff2bf1aa50a7c5611d58a465dc'
REVIEWED_TREE = '93505528c08ce743c3dd3ad21833a3751e4c79fd'
REVIEWED_PATHS = frozenset({
    'servernet/web/src/catalog.ts', 'servernet/web/src/main.tsx',
    'servernet/web/src/model-picker-state.ts', 'servernet/web/src/model-picker.css',
    'servernet/web/src/model-picker.tsx', 'servernet/web/src/workspace.css',
    'servernet/web/tests/model-picker.test.ts',
})
INDEX_OLD = '1b87b1e2a7e4e2054f1bb799b57b16b79baba6a398d5a68c2203903fd0f39139'
BACKEND = 'f4c95f431eb3cf0dd3da500840af0612a761f9b4ffc5ad5f7df292fc98d1d2dc'
NEW_FILES = {
    'index.html': (583, 'a9a2ffd0b3662625a137ea88438f3f364f834f0320a6e88de3e1be920e5c19b3'),
    'assets/index-DiXAX0Ex.js': (330135, 'c20764eefa2a9c0580b7f8ebb707170216ed800b4a157d837a8c489941bb0986'),
    'assets/index-XBqcRqwz.css': (41712, '984fe32a1597fb8dacd261e18bc7b90eb6b82fd62cf24d8252637cd163a62c34'),
}
STATIC = {
    'manifest.webmanifest': '559e77601c1f347fb242f804e477371ba40f7ab99a0854776f79d721a5cb7f56',
    'servernet.svg': 'bbf41eb396b59822a7794932b831d358307d004fb6c38f9d2e7c8d5ca8a1c488',
    'icons/studio-180.png': '7fd0bba4c4a5ca2c77dadb5b036afd565ab6508301333cb12473b917d0706cb6',
    'icons/studio-192.png': 'da4aaee72feeb372025aabd8e0596f626a995f3b15d04c1d35fac5d37c6b5e03',
    'icons/studio-512.png': '616e224527b68c566f0fda1a2f158190a0effe7c55f564835fa1cdc4349ee7af',
}
PROTECTED = dict(STATIC, **{
    'assets/index-DRDqPPPB.js': '56cc59174ddfed5a419d059c51f74c9af75a245e1d84eaa35d570b7a89ddd02a',
    'assets/index-tsmPX0xU.css': '512b0e5ca1ad0127ce0f71fd5108686e0cb962f4e10ef5b57f9f5f7020033965',
    'studio-chrome-extension.zip': '73fd1f32d7c6dba12ffe49d15dba8994f9980e1771316112c7848649c4d0d536',
})
LOCKS = ('.servernet-web-release.lock', 'servernet-release.lock', '.codex-web-deploy.lock')
SOURCE_KEY = b'"SERVERNET_STUDIO_SOURCE_URL"'
SOURCE_PATTERN = re.compile(rb'"SERVERNET_STUDIO_SOURCE_URL"\s*:\s*"https://github\.com/servernetir/servernet-studio/tree/([0-9a-f]{40})"')
JS = re.compile(r'assets/index-[A-Za-z0-9_-]+\.js\Z')
CSS = re.compile(r'assets/index-[A-Za-z0-9_-]+\.css\Z')


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def safe(path, missing=False):
    require(ROOT in path.parents and '..' not in path.parts, 'unsafe runtime path')
    current = ROOT
    for part in path.relative_to(ROOT).parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            require(missing and current == path, 'missing approved runtime parent')
            return None
        require(not stat.S_ISLNK(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o002,
                'unexpected runtime owner, mode, or symlink: ' + current.name)
        if current != path:
            require(stat.S_ISDIR(info.st_mode), 'invalid runtime parent')
    return info


def digest(path, missing=False):
    info = safe(path, missing)
    if info is None:
        return None
    require(stat.S_ISREG(info.st_mode), 'not a regular runtime file')
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def run(argv, label, timeout=50):
    result = subprocess.run(argv, cwd=APP, capture_output=True, timeout=timeout)
    require(result.returncode == 0, label + ' failed')
    return result.stdout


def get(url, target, status=200):
    headers = target.with_suffix(target.suffix + '.headers')
    result = run(['curl', '--silent', '--show-error', '--proto', '=https', '--max-time', '35',
                  '--connect-timeout', '10', '--max-filesize', '8000000', '--header', 'Accept-Encoding: identity',
                  '--dump-header', str(headers), '--output', str(target), '--write-out', '%{http_code}', url], 'HTTP check', 45)
    require(result.decode().strip() == str(status), 'unexpected HTTP status: ' + target.name)
    return headers.read_text(encoding='latin1').lower()


def api(path, stage, name):
    target = stage / (name + '.json')
    get('https://api.github.com/repos/' + REPO + '/' + path, target)
    return json.loads(target.read_text())


def verify_ci(args, stage):
    for value in (args.source_sha, args.source_tree, args.bundle_sha):
        require(re.fullmatch(r'[0-9a-f]{40}', value), 'exact Git SHA required')
    require(re.fullmatch(r'[0-9a-f]{64}', args.archive_sha256) and 0 < args.archive_size < 8_000_000,
            'exact archive hash/size required')
    require(args.source_tree == REVIEWED_TREE, 'source tree differs from reviewed implementation')
    source = api('commits/' + args.source_sha, stage, 'source')
    require(source['sha'] == args.source_sha and source['commit']['tree']['sha'] == args.source_tree
            and source['parents'][0]['sha'] == SOURCE_BASE, 'unexpected source tree/merge parent')
    changes = api('compare/' + SOURCE_BASE + '...' + args.source_sha, stage, 'changes')
    require({x['filename'] for x in changes['files']} == REVIEWED_PATHS, 'source changed paths differ from review')
    workflow = api(f'actions/runs/{args.ci_run}', stage, 'workflow')
    require(workflow['head_sha'] == args.source_sha and workflow['conclusion'] == 'success'
            and workflow['path'].split('@')[0] == '.github/workflows/servernet-web-pwa.yml', 'CI source/build mismatch')
    artifact = api(f'actions/artifacts/{args.artifact_id}', stage, 'artifact')
    require(artifact['name'] == 'servernet-studio-pwa-dist' and artifact['workflow_run']['id'] == args.ci_run
            and artifact['workflow_run']['head_sha'] == args.source_sha and artifact['size_in_bytes'] == args.archive_size
            and artifact['digest'] == 'sha256:' + args.archive_sha256 and not artifact['expired'], 'CI archive receipt mismatch')


def stage_bundle(args, stage):
    archive_path = stage / 'bundle.zip'
    get(f'https://raw.githubusercontent.com/{REPO}/{args.bundle_sha}/release/studio-model-picker.zip', archive_path)
    require(archive_path.stat().st_size == args.archive_size and digest(archive_path) == args.archive_sha256,
            'public deployment bundle does not match verified CI artifact')
    target = stage / 'new'
    target.mkdir(mode=0o700)
    with zipfile.ZipFile(archive_path) as archive:
        rows = archive.infolist()
        dirs = [x for x in rows if x.is_dir()]
        files = [x for x in rows if not x.is_dir()]
        names = [x.filename for x in files]
        js = [x for x in names if JS.fullmatch(x)]
        css = [x for x in names if CSS.fullmatch(x)]
        require(len(js) == len(css) == 1 and len(files) == 8
                and set(names) == set(STATIC) | {'index.html', js[0], css[0]}
                and all(x.filename in ('assets/', 'icons/') for x in dirs), 'unexpected archive paths')
        require(all(not stat.S_ISLNK(x.external_attr >> 16) and 0 < x.file_size < 2_000_000 for x in files),
                'unexpected archive type or size')
        require(archive.testzip() is None, 'archive CRC mismatch')
        for name, expected in STATIC.items():
            with archive.open(name, 'r') as reader:
                require(hashlib.file_digest(reader, 'sha256').hexdigest() == expected, 'unrelated PWA asset changed: ' + name)
        pins = {}
        for name in [js[0], css[0], 'index.html']:
            dest = target / name
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with archive.open(name, 'r') as reader, dest.open('xb') as output:
                shutil.copyfileobj(reader, output)
            pins[name] = digest(dest)
            require(name in NEW_FILES and (dest.stat().st_size, pins[name]) == NEW_FILES[name],
                    'CI mutable asset differs from reviewed local build: ' + name)
    index = (target / 'index.html').read_text()
    require(all('/' + x in index for x in pins if x.startswith('assets/'))
            and 'rel="manifest" href="/manifest.webmanifest"' in index, 'entrypoint missing reviewed assets')
    return pins


@contextlib.contextmanager
def locks():
    with contextlib.ExitStack() as stack:
        for name in LOCKS:
            path = ROOT / name
            safe(path, missing=True)
            fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            stack.callback(os.close, fd)
            st = os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and not st.st_mode & 0o022, 'unsafe release lock')
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def check_registration():
    # Only the registered app path and source-override booleans are examined; no environment values are returned.
    data = json.loads(run(['/usr/local/cpanel/bin/uapi', '--output=json', 'PassengerApps', 'list_applications'],
                          'Application registration'))['result']['data']
    rows = [x for x in (data.values() if isinstance(data, dict) else data)
            if isinstance(x, dict) and x.get('domain') == 'studio.servernet.cloud']
    require(len(rows) == 1 and rows[0].get('base_uri') == '/' and Path(rows[0]['path']) == APP
            and rows[0].get('enabled') in (1, '1', True), 'unapproved application mapping')
    env = rows[0].get('envvars') or {}
    require(isinstance(env, dict) and not env.get('SERVERNET_STUDIO_CONFIG') and not env.get('SERVERNET_STUDIO_SOURCE_URL'),
            'source provenance overridden; stop for approved separate release procedure')


def identity(path):
    info = safe(path)
    require(stat.S_ISREG(info.st_mode), 'unexpected private config type')
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_mode, info.st_nlink)


def source_location(path):
    """Examine only the public source-URL pattern; never parse or emit private config values."""
    expected = safe(path)
    require(stat.S_ISREG(expected.st_mode) and expected.st_nlink == 1 and stat.S_IMODE(expected.st_mode) == 0o600
            and 0 < expected.st_size <= 16384, 'private provenance file is not in the approved state')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        actual = os.fstat(fd)
        require((actual.st_dev, actual.st_ino) == (expected.st_dev, expected.st_ino), 'private provenance changed')
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as mapping:
            first = mapping.find(SOURCE_KEY)
            require(first >= 0 and mapping.find(SOURCE_KEY, first + len(SOURCE_KEY)) < 0, 'ambiguous public source key')
            match = SOURCE_PATTERN.match(mapping, first)
            require(match is not None, 'unexpected public source key format')
            return (match.group(1).decode('ascii'), match.start(1))
    finally:
        os.close(fd)


def private_copy(source, target):
    """Copy byte-for-byte within private storage using kernel file transfer, without inspecting credentials."""
    inp = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        size = os.fstat(inp).st_size
        out = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            offset = 0
            while offset < size:
                count = os.sendfile(out, inp, offset, size - offset)
                require(count > 0, 'private copy incomplete')
                offset += count
            os.fsync(out)
        finally:
            os.close(out)
    finally:
        os.close(inp)


def copied_replacement(source, destination, mode):
    fd, name = tempfile.mkstemp(prefix='.studio-picker-', dir=destination.parent)
    os.close(fd)
    temp = Path(name)
    try:
        with source.open('rb') as inp, temp.open('wb') as out:
            shutil.copyfileobj(inp, out)
            os.fchmod(out.fileno(), mode)
            out.flush(); os.fsync(out.fileno())
        return temp
    except BaseException:
        temp.unlink()
        raise


def private_replace(source, identity_expected):
    require(identity(CONFIG) == identity_expected, 'private provenance drift')
    temp = CONFIG.parent / ('.studio-picker-' + secrets.token_hex(12))
    try:
        private_copy(source, temp)
        require(identity(CONFIG) == identity_expected, 'private provenance drift before rename')
        os.replace(temp, CONFIG)
    finally:
        if temp.exists(): temp.unlink()


def make_provenance(stage, source):
    old_identity = identity(CONFIG)
    current, offset = source_location(CONFIG)
    require(current in (SOURCE_OLD, source), 'unreviewed source provenance')
    if current == source:
        return None, None, old_identity
    before = stage / 'provenance.before'
    after = stage / 'provenance.after'
    private_copy(CONFIG, before)
    private_copy(before, after)
    require(identity(CONFIG) == old_identity and source_location(before)[0] == SOURCE_OLD, 'provenance changed during backup')
    fd = os.open(after, os.O_RDWR | os.O_NOFOLLOW)
    try:
        with mmap.mmap(fd, 0, access=mmap.ACCESS_WRITE) as mapping:
            require(mapping[offset:offset + 40] == SOURCE_OLD.encode(), 'public provenance bytes changed')
            mapping[offset:offset + 40] = source.encode()
            mapping.flush()
        os.fsync(fd)
    finally:
        os.close(fd)
    require(source_location(after)[0] == source and after.stat().st_size == before.stat().st_size,
            'public provenance edit verification failed')
    return before, after, old_identity


def replace_index(source, before_sha):
    path = DIST / 'index.html'
    require(digest(path) == before_sha, 'index drift')
    temp = copied_replacement(source, path, stat.S_IMODE(safe(path).st_mode))
    try:
        require(digest(path) == before_sha, 'index drift before rename')
        os.replace(temp, path)
    finally:
        if temp.exists(): temp.unlink()


@contextlib.contextmanager
def defer_interrupts():
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def restart_studio():
    temp = APP / 'tmp'
    if safe(temp, missing=True) is None:
        temp.mkdir(mode=0o700)
    marker = temp / 'restart.txt'
    st = safe(marker, missing=True)
    require(st is None or stat.S_ISREG(st.st_mode), 'unapproved Passenger restart marker')
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        os.utime(fd, None)
    finally:
        os.close(fd)


def public_provenance(stage, source):
    target = stage / 'legal.html'
    require('no-store' in get(ORIGIN + '/legal', target), 'legal cache policy changed')
    require(f'https://github.com/{REPO}/tree/{source}' in target.read_text(), 'live provenance mismatch')


def verify_live(stage, pins, source):
    health = stage / 'health.json'
    require('no-store' in get(ORIGIN + '/healthz', health), 'health cache policy changed')
    report = json.loads(health.read_text())
    require(report['service'] == 'servernet-studio' and report['status'] == 'ok', 'Studio unhealthy')
    public_provenance(stage, source)
    for i, (name, expected) in enumerate(pins.items()):
        target = stage / f'live-{i}'
        headers = get(ORIGIN + ('/' if name == 'index.html' else '/' + name), target)
        require(digest(target) == expected, 'public runtime digest mismatch: ' + name)
        if name == 'index.html': require('no-store' in headers, 'root cache policy changed')
    headers = get(ORIGIN + '/api/session', stage / 'anonymous-session.json', 401)
    require('no-store' in headers and 'cf-cache-status: hit' not in headers, 'anonymous session cache policy changed')


def install(args):
    require(ROOT.resolve() == ROOT and ROOT.stat().st_uid == os.getuid(), 'must run as ServerNet Studio account owner')
    require(APP.resolve() == APP and DIST.resolve() == DIST, 'unexpected application path')
    safe(BACKUPS)
    stage = Path(tempfile.mkdtemp(prefix='studio-model-picker-', dir=BACKUPS))
    print('STAGE', stage, flush=True)
    verify_ci(args, stage)
    pins = stage_bundle(args, stage)
    with locks():
        check_registration()
        require(digest(APP / 'hosted/app.py') == BACKEND, 'unrelated live backend drift')
        require(all(digest(DIST / name) == sha for name, sha in PROTECTED.items()), 'protected live assets drifted')
        index = DIST / 'index.html'
        before_idx = digest(index)
        require(before_idx in (INDEX_OLD, pins['index.html']), 'unreviewed entrypoint drift')
        backup = stage / 'index.before'
        shutil.copyfile(index, backup); backup.chmod(0o600)
        require(digest(backup) == before_idx, 'index backup mismatch')
        current_source = source_location(CONFIG)[0]
        public_provenance(stage, current_source)
        before_cfg, after_cfg, before_identity = make_provenance(stage, args.source_sha)
        for name, sha in pins.items():
            if name != 'index.html': require(digest(DIST / name, missing=True) in (None, sha), 'new immutable asset already conflicts')
        index_changed = False
        config_identity = None
        try:
            for name, sha in pins.items():
                if name == 'index.html': continue
                src, dest = stage / 'new' / name, DIST / name
                if safe(dest, missing=True) is None:
                    src.chmod(0o644)
                    os.link(src, dest, follow_symlinks=False)
                require(digest(dest) == sha, 'immutable asset verification failed')
            if after_cfg is not None:
                with defer_interrupts():
                    private_replace(after_cfg, before_identity)
                    config_identity = identity(CONFIG)
                require(source_location(CONFIG)[0] == args.source_sha, 'provenance update failed')
            if before_idx != pins['index.html']:
                index_changed = True
                replace_index(stage / 'new/index.html', before_idx)
            require(digest(index) == pins['index.html'] and digest(APP / 'hosted/app.py') == BACKEND
                    and all(digest(DIST / name) == sha for name, sha in PROTECTED.items()), 'runtime or protected bytes drifted')
            if config_identity is not None: restart_studio()
            for attempt in range(6):
                try:
                    verify_live(stage, pins, args.source_sha)
                    break
                except Exception:
                    if attempt == 5: raise
                    time.sleep(3)
            (stage / 'APPLIED.json').write_text(json.dumps({'source': args.source_sha, 'tree': args.source_tree,
                'ci_run': args.ci_run, 'ci_archive_sha256': args.archive_sha256, 'assets': pins}, indent=2) + '\n')
            print('APPLIED_OK', args.source_sha, json.dumps(pins, sort_keys=True), flush=True)
        except BaseException:
            failures = []
            if index_changed:
                try:
                    if digest(index) != before_idx: replace_index(backup, pins['index.html'])
                except Exception: failures.append('index')
            if config_identity is not None:
                try:
                    require(source_location(CONFIG)[0] == args.source_sha, 'newer provenance present')
                    private_replace(before_cfg, config_identity)
                    require(source_location(CONFIG)[0] == current_source, 'provenance rollback failed')
                    restart_studio()
                except Exception: failures.append('private provenance / Studio reload')
            print('ROLLBACK_INCOMPLETE' if failures else 'ROLLED_BACK_MUTABLE_PATHS', failures, flush=True)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--source-tree', required=True)
    parser.add_argument('--bundle-sha', required=True)
    parser.add_argument('--ci-run', required=True, type=int)
    parser.add_argument('--artifact-id', required=True, type=int)
    parser.add_argument('--archive-size', required=True, type=int)
    parser.add_argument('--archive-sha256', required=True)
    args = parser.parse_args()
    def interrupted(_signum, _frame): raise RuntimeError('rollout interrupted')
    signal.signal(signal.SIGTERM, interrupted)
    try:
        install(args)
    except RuntimeError as error:
        print('STOPPED', str(error), flush=True)
        return 1
    except Exception as error:
        print('STOPPED', type(error).__name__, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
