"""Model-free SSOT book utilities. Run with Python 3.8 or newer."""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import unquote, urlsplit


SECTION = re.compile(r"sections/(\d{4})\.md\Z")
LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s()]+))(?:\s+\"[^\"\n]*\")?\s*\)")


def inside(root, relative):
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"Path leaves the book folder: {relative}")
    return target


def manifest(root):
    entries = []
    for line in inside(root, 'manifest.md').read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if not SECTION.fullmatch(line):
            raise ValueError(f"Invalid section path: {line}")
        if entries and line <= entries[-1]:
            raise ValueError(f"Duplicate or out-of-order section: {line}")
        entries.append(line)
    if not entries:
        raise ValueError('The manifest has no sections.')
    return entries


def numbered(root, folder):
    return {p.stem for p in inside(root, folder).glob('*.md') if p.is_file() and re.fullmatch(r'\d{4}', p.stem)}


def status(root):
    state = json.loads(inside(root, 'state.json').read_text(encoding='utf-8-sig'))
    if not isinstance(state, dict) or not isinstance(state.get('stage'), str):
        raise ValueError('Invalid workflow state.')
    drafts = numbered(root, 'sections')
    planned = numbered(root, 'briefs')
    audited = len(manifest(root)) if state['stage'] == 'done' and inside(root, 'manifest.md').is_file() else None
    figures = sum(p.is_file() for p in inside(root, 'figures').glob('*.svg'))
    issues = inside(root, 'open_issues.md')
    return dict(stage=state['stage'], cursor=state.get('cursor'), section_files=len(drafts),
                planned_sections=len(planned) if planned else None, manifest_sections=audited,
                svg_files=figures, open_issues_file=str(issues) if issues.is_file() else None)


def lint(root, entries, texts):
    issues = []
    styles = inside(root, 'style-bans.txt')
    bans = [line.strip() for line in styles.read_text(encoding='utf-8-sig').splitlines()
            if line.strip() and not line.lstrip().startswith('#')] if styles.is_file() else []
    for rel, text in zip(entries, texts):
        fence = None
        for number, line in enumerate(text.splitlines(), 1):
            marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
            if marker:
                token = marker[1]
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence):
                    fence = None
                continue
            if fence:
                continue
            for phrase in bans:
                if re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', line, re.I):
                    issues.append(f'{rel}:{number}: banned phrase: {phrase}')
            for match in LINK.finditer(line):
                link = urlsplit(match[1] or match[2])
                if link.scheme or link.netloc or not link.path:
                    continue
                path = Path(unquote(link.path))
                parent = root if path.parts and path.parts[0] == 'figures' else root / 'sections'
                try:
                    target = inside(root, parent / path)
                    if not target.exists():
                        issues.append(f'{rel}:{number}: missing local target: {link.path}')
                except ValueError as error:
                    issues.append(f'{rel}:{number}: {error}')
    return issues


def build(root, entries, texts):
    toc, sections = [], []
    for rel, text in zip(entries, texts):
        number = SECTION.fullmatch(rel)[1]
        heading = re.search(r'^#{1,6}\s+(.+)$', text, re.M)
        label = heading[1].strip() if heading else f'Section {number}'
        label = label.replace('\\', '\\\\').replace('[', '\\[').replace(']', '\\]')
        toc.append(f'- [{label}](#section-{number})')

        def rewrite(match):
            original = match[1] or match[2]
            link = urlsplit(original)
            if not link.path or link.scheme or link.netloc:
                return match[0]
            path = Path(unquote(link.path))
            if path.parts and path.parts[0] == 'figures':
                return match[0]
            target = inside(root, root / 'sections' / path).relative_to(root).as_posix()
            if target in entries and not link.fragment and not link.query:
                new = '#section-' + SECTION.fullmatch(target)[1]
            else:
                from urllib.parse import quote
                new = link._replace(path=quote(target, safe='/')).geturl()
            start, end = match.span(1 if match[1] is not None else 2)
            return match[0][:start-match.start()] + new + match[0][end-match.start():]

        rewritten, fence = [], None
        for line in text.splitlines(keepends=True):
            marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
            if marker:
                token = marker[1]
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence):
                    fence = None
                rewritten.append(line)
            else:
                rewritten.append(line if fence else LINK.sub(rewrite, line))
        sections.append(f'<a id="section-{number}"></a>\n\n' + ''.join(rewritten).strip())
    dest = root / 'book.md'
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=root, delete=False) as output:
            temp = Path(output.name)
            output.write('# Contents\n\n' + '\n'.join(toc) + '\n\n' + '\n\n'.join(sections) + '\n')
        temp.replace(dest)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status', 'lint', 'build'])
    parser.add_argument('--book', type=Path, default=Path('ssot-book'), help='Path to the book directory.')
    args = parser.parse_args()
    root = args.book.resolve()
    try:
        if args.command == 'status':
            print(json.dumps(status(root), indent=2))
            return 0
        entries = manifest(root)
        texts = [inside(root, entry).read_text(encoding='utf-8-sig') for entry in entries]
        issues = lint(root, entries, texts)
        if issues:
            print('\n'.join(issues), file=sys.stderr)
            return 1
        if args.command == 'build':
            print(build(root, entries, texts))
        else:
            print(f'Checked {len(entries)} sections; no issues found in the supported checks.')
    except (OSError, ValueError) as error:
        print(f'ssot: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
