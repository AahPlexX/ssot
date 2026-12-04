"""Local, single-writer recovery for generated book files and private Git checkpoints."""

import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import uuid


FILES = {'state.json', 'charter.md', 'competencies.md', 'decisions.md', 'examples.md',
         'open_issues.md', 'index.md', 'manifest.md', 'mock-exam.md', 'mock-exam-answers.md'}
DIRS = {'ledger', 'graph', 'briefs', 'sections', 'checks', 'figures', 'audit'}
REF = 'refs/heads/checkpoints'


def private(root):
    directory = root / '.ssot-recovery'
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise ValueError('Invalid .ssot-recovery directory.')
    return directory


def managed(root):
    """Enumerate generated files only; never traverse symlinks or special files."""
    def visit(path):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            for child in sorted(path.iterdir()):
                yield from visit(child)
        elif stat.S_ISREG(info.st_mode):
            yield path.relative_to(root)
        else:
            raise ValueError(f'Unsupported generated path: {path.relative_to(root)}')

    for name in sorted(FILES | DIRS):
        path = root / name
        if path.exists() or path.is_symlink():
            if path.is_symlink() or (name in DIRS and not path.is_dir()) or (name in FILES and not path.is_file()):
                raise ValueError(f'Invalid generated path: {name}')
            yield from visit(path)


def replace_file(path, data, mode=None):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
            output.close()
            if mode is not None:
                temp.chmod(mode)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def pending(root):
    path = private(root) / 'pending'
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError('Invalid recovery journal directory.')
    return path


def begin(root, state):
    journal = pending(root)
    journal.parent.mkdir(mode=0o700, exist_ok=True)
    ignore = journal.parent / '.gitignore'
    if not ignore.exists() and not ignore.is_symlink():
        replace_file(ignore, b'*\n')
    try:
        journal.mkdir(mode=0o700)
    except FileExistsError as error:
        raise ValueError('A unit is pending; stop the runner and run recover before continuing.') from error
    try:
        backup = journal / 'before'
        backup.mkdir()
        for rel in managed(root):
            target = backup / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            source = root / rel
            replace_file(target, source.read_bytes(), stat.S_IMODE(source.stat().st_mode))
        token = uuid.uuid4().hex
        path = root / 'state.json'
        section = current_section(state)
        replace_file(journal / 'ready', b'1')
        replace_file(path, json.dumps(dict(state, units_per_turn=1, unit_transaction=token), ensure_ascii=False).encode(),
                     stat.S_IMODE(path.stat().st_mode))
        return token, section
    except BaseException:
        if not (journal / 'ready').exists():
            retire(journal)
        raise


def current_section(state):
    queue, cursor = state['queue'], state['cursor']
    if state['stage'] == 'draft' and cursor < len(queue):
        value = str(queue[cursor])
        match = re.fullmatch(r'(?:sections/)?([0-9]{1,4})(?:\.md)?', value)
        if match and int(match[1]) > 0:
            return match[1].zfill(4)
    return None


def retire(journal):
    # Rename before removing: interruption during cleanup cannot leave a
    # partially deleted backup looking like a pending transaction.
    retired = journal.with_name('retired-' + uuid.uuid4().hex)
    journal.rename(retired)
    shutil.rmtree(retired, ignore_errors=True)


def recover(root):
    journal = pending(root)
    if not journal.is_dir():
        return False
    ready = journal / 'ready'
    if ready.is_symlink() or (ready.exists() and ready.read_bytes() != b'1'):
        raise ValueError('Invalid recovery marker; preserve the journal for inspection.')
    if ready.is_file():
        checkpoint_id = journal / 'checkpoint-ref'
        if checkpoint_id.is_file():
            expected = checkpoint_id.read_text(encoding='ascii').strip()
            ref = private(root) / 'checkpoints.git' / REF
            if re.fullmatch(r'[0-9a-f]{40}', expected) and ref.is_file() and ref.read_text(encoding='ascii').strip() == expected:
                # The Git ref is the commit point. The saved state was already
                # written before updating it; only cleanup was interrupted.
                retire(journal)
                return 'finalized'
        backup = journal / 'before'
        if backup.is_symlink() or not backup.is_dir():
            raise ValueError('Recovery backup is missing.')
        saved, current = set(managed(backup)), set(managed(root))
        if Path('state.json') not in saved:
            raise ValueError('Recovery backup has no workflow state.')
        for rel in sorted(current - saved):
            (root / rel).unlink()
        for rel in sorted(saved, key=lambda p: (p.name == 'state.json', p.as_posix())):
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            source = backup / rel
            replace_file(path, source.read_bytes(), stat.S_IMODE(source.stat().st_mode))
    retire(journal)
    return 'restored'


def finish(root, before, after, token, section, checkpoints):
    if after.get('unit_transaction') != token:
        raise ValueError('The unit transaction marker was not preserved; run recover.')
    if after['stage'] == before['stage'] and after['cursor'] > before['cursor'] + 1:
        raise ValueError('The runner advanced more than one unit; run recover.')
    path = root / 'state.json'
    after.pop('unit_transaction')
    if 'units_per_turn' in before:
        after['units_per_turn'] = before['units_per_turn']
    else:
        after.pop('units_per_turn', None)
    replace_file(path, json.dumps(after, ensure_ascii=False, indent=2).encode() + b'\n', stat.S_IMODE(path.stat().st_mode))
    journal = pending(root)
    receipt = None if not section else root / 'checks' / (section + '.passed')
    paths = set(managed(root))
    advanced = bool(section and (
        after['stage'] == 'draft' and after['cursor'] == before['cursor'] + 1
        or after['stage'] == 'audit' and before['cursor'] == len(before['queue']) - 1))
    if checkpoints and advanced and (receipt.relative_to(root) not in paths or receipt.read_text(encoding='utf-8').strip() != token):
        raise ValueError('Missing passed-section receipt; update the plugin and run recover.')
    if receipt and receipt.relative_to(root) in paths and receipt.read_text(encoding='utf-8').strip() == token:
        if not advanced or Path(f'sections/{section}.md') not in paths or Path(f'checks/{section}.md') not in paths:
            raise ValueError('Passed section receipt is inconsistent with saved progress; run recover.')
        if checkpoints:
            checkpoint(root, section, token, paths)
    retire(journal)


def checkpoint(root, section, token, paths):
    """Commit an exact generated snapshot without touching the enclosing Git repo."""
    store = private(root) / 'checkpoints.git'
    if store.is_symlink():
        raise ValueError('Checkpoint repository must not be a symlink.')
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)

    def git(*args, data=None, explicit=True):
        command = ['git', '-c', 'user.name=SSOT Forge', '-c', 'user.email=ssot@localhost']
        if explicit:
            command += ['--git-dir', str(store)]
        result = subprocess.run(command + list(args), input=data, cwd=store.parent, env=env, capture_output=True, timeout=60)
        if result.returncode:
            raise ValueError('Local checkpoint failed: ' + result.stderr.decode(errors='replace').strip())
        return result.stdout.strip()

    if not store.exists():
        git('init', '--bare', '--template=', '--object-format=sha1', str(store), explicit=False)
    with tempfile.TemporaryDirectory(dir=store.parent) as temp:
        env['GIT_INDEX_FILE'] = str(Path(temp) / 'index')
        records = bytearray()
        for rel in sorted(paths):
            file = root / rel
            blob = git('hash-object', '-w', '--stdin', data=file.read_bytes())
            mode = b'100755' if file.stat().st_mode & stat.S_IXUSR else b'100644'
            records += mode + b' ' + blob + b'\t' + rel.as_posix().encode('utf-8') + b'\x00'
        git('update-index', '--add', '-z', '--index-info', data=bytes(records))
        tree = git('write-tree').decode()
        previous = git('for-each-ref', '--format=%(objectname)', REF).decode()
        parent = ['-p', previous] if previous else []
        commit = git('commit-tree', tree, *parent, '-m', f'Pass section {section}', '-m', f'SSOT-Unit: {token}').decode()
        replace_file(pending(root) / 'checkpoint-ref', (commit + '\n').encode('ascii'))
        git('update-ref', REF, commit, previous or '0' * 40)
