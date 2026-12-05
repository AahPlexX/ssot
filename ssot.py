"""Model-free SSOT book utilities. Run with Python 3.8 or newer."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

import ssot_recovery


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
                svg_files=figures, open_issues_file=str(issues) if issues.is_file() else None,
                open_issue_list_entries=sum(bool(re.match(r'^\s*(?:[-*+] |\d+\. )\S', line))
                                            for line in issues.read_text(encoding='utf-8-sig').splitlines())
                if issues.is_file() else None)


def planning_estimate(root):
    state = json.loads(inside(root, 'state.json').read_text(encoding='utf-8-sig'))
    if state.get('stage') not in {'draft', 'audit', 'done'}:
        raise ValueError('Planning is not complete; section and figure estimates are not yet available.')
    briefs = [inside(root, f'briefs/{number}.md').read_text(encoding='utf-8-sig')
              for number in sorted(numbered(root, 'briefs'))]
    if not briefs:
        raise ValueError('No numbered briefs found.')
    units = state.get('units_per_turn', 3)
    if type(units) is not int or units < 1:
        raise ValueError('units_per_turn must be a positive integer.')
    return dict(planned_sections=len(briefs), planned_figures=sum(len(re.findall(r'^\s*-\s+id:\s+\d{4}-[a-z]\s*$', text, re.M)) for text in briefs),
                configured_units_per_turn=units, estimated_initial_draft_batches=(len(briefs)+units-1)//units,
                excludes='Retries, audit, repair passes, and variable batch size.')


def chapter_groups(root, entries):
    groups = {}
    for entry in entries:
        number = SECTION.fullmatch(entry)[1]
        brief = inside(root, f'briefs/{number}.md').read_text(encoding='utf-8-sig')
        matches = re.findall(r'^chapter:[ \t]*([1-9][0-9]{0,5})[ \t]*$', brief, re.M)
        if len(matches) != 1:
            raise ValueError(f'Expected one numeric chapter in briefs/{number}.md')
        chapter = int(matches[0])
        if groups and chapter < next(reversed(groups)):
            raise ValueError(f'Chapter order would disagree with the manifest at section {number}.')
        groups.setdefault(chapter, []).append(entry)
    return groups


def reading_aids(root, entries, texts):
    index = inside(root, 'index.md')
    charter = inside(root, 'charter.md')
    front, back = [], []
    if charter.is_file():
        blocks = re.split(r'^##\s+(.+?)\s*$', charter.read_text(encoding='utf-8-sig'), flags=re.M)
        approved = {'Input', 'Type and version', 'Scope', 'Limits of a book', 'Source mode'}
        front = [f'## {name}\n\n{body.strip()}' for name, body in zip(blocks[1::2], blocks[2::2])
                 if name in approved and body.strip()]
    terms_block = (re.search(r'^## Terms[ \t]*\n(.*?)(?=^##\s|\Z)',
                            index.read_text(encoding='utf-8-sig'), re.M|re.S) if index.is_file() else None)
    terms = {}
    for line in terms_block[1].splitlines() if terms_block else []:
        fields = [field.strip() for field in line.strip().strip('|').split('|', 2)]
        if len(fields) == 3 and re.fullmatch(r'\d{4}', fields[1]) and fields[0] and fields[2]:
            terms.setdefault(fields[0].casefold(), fields)
    if terms:
        glossary, term_index = [], []
        for term, section, meaning in sorted(terms.values(), key=lambda row: row[0].casefold()):
            glossary.append(f'- **{term}** — {meaning}')
            matcher = re.compile(r'(?<!\w)' + re.escape(term) + r'(?!\w)', re.I)
            ids = [SECTION.fullmatch(entry)[1] for entry, text in zip(entries, texts)
                   if SECTION.fullmatch(entry)[1] == section or matcher.search(text)]
            if ids:
                links = ', '.join(f'[{number}](#section-{number})' for number in ids)
                term_index.append(f'- **{term}** — {links}')
        back.append('# Glossary\n\n' + '\n'.join(glossary))
        if term_index:
            back.append('# Index of terms\n\n' + '\n'.join(term_index))
    references = []
    for entry, text in zip(entries, texts):
        number = SECTION.fullmatch(entry)[1]
        brief = inside(root, f'briefs/{number}.md')
        if brief.is_file() and re.search(r'^form:[ \t]*reference[ \t]*$', brief.read_text(encoding='utf-8-sig'), re.M):
            name = re.search(r'^#{1,6}[ \t]+(.+)$', text, re.M)
            label = markdown_label(name[1] if name else number)
            excerpts = []
            # Keep complete pipe tables and display formulas together. Ignore
            # fenced code to avoid copying syntax examples as book facts.
            fence = None
            for block in re.split(r'\n\s*\n', text):
                lines = block.splitlines()
                if not lines:
                    continue
                fenced = False
                for line in lines:
                    mark = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
                    if mark:
                        token = mark[1]
                        if not fence:
                            fence = token
                        elif token[0] == fence[0] and len(token) >= len(fence):
                            fence = None
                        fenced = True
                if fenced or fence:
                    continue
                if (len(lines) >= 2 and all(line.strip().startswith('|') for line in lines)
                        and re.fullmatch(r'\s*\|(?:\s*:?-{3,}:?\s*\|)+\s*', lines[1])):
                    excerpts.append(block)
                elif re.fullmatch(r'\s*\$\$[\s\S]+\$\$\s*', block):
                    excerpts.append(block)
            references.append(f'## [{label}](#section-{number})' +
                              ('\n\n' + '\n\n'.join(excerpts) if excerpts else ''))
    if references:
        back.append('# Quick-reference sections\n\n' + '\n\n'.join(references))
    objective_file = inside(root, 'audit/objective-map.json')
    if objective_file.is_file():
        blueprint = load_blueprint(objective_file)
        sections = {SECTION.fullmatch(entry)[1] for entry in entries}
        rows = []
        for ident, data in sorted(blueprint['objectives'].items()):
            ids = data.get('sections', [])
            if not set(ids) <= sections:
                raise ValueError(f'Objective {ident} names a section outside the manifest.')
            links = ', '.join(f'[{number}](#section-{number})' for number in ids)
            rows.append(f'- **{markdown_label(ident)}:** {markdown_label(data["title"])} — {links or "not mapped"}')
        back.append('# Exam-objective map\n\n' + '\n'.join(rows))
    return front, back


def markdown_label(text):
    return text.replace('\\', '\\\\').replace('[', '\\[').replace(']', '\\]')


def load_blueprint(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('version'), str) or not data['version'].strip():
        raise ValueError(f'{path.name}: expected an exam version string.')
    objectives = data.get('objectives')
    if not isinstance(objectives, dict) or not objectives:
        raise ValueError(f'{path.name}: expected nonempty objectives keyed by ID.')
    for ident, row in objectives.items():
        if (not re.fullmatch(r'[A-Za-z0-9._-]+', ident) or not isinstance(row, dict)
                or not isinstance(row.get('title'), str) or not row['title'].strip() or '\n' in row['title']):
            raise ValueError(f'{path.name}: invalid objective {ident!r}.')
        ids = row.get('sections', [])
        if (not isinstance(ids, list) or any(not isinstance(i, str) or not re.fullmatch(r'\d{4}', i) for i in ids)
                or len(ids) != len(set(ids))):
            raise ValueError(f'{path.name}: invalid section IDs for {ident}.')
    return data


def compare_blueprints(saved, current):
    old, new = load_blueprint(saved), load_blueprint(current)
    a, b = old['objectives'], new['objectives']
    seen = ('title', 'domain', 'weight')
    changed = {}
    for ident in sorted(a.keys() & b.keys()):
        fields = {k: {'before': a[ident].get(k), 'after': b[ident].get(k)} for k in seen if a[ident].get(k) != b[ident].get(k)}
        if fields:
            changed[ident] = fields
    return dict(saved_version=old['version'], supplied_version=new['version'],
                added=sorted(b.keys()-a.keys()), removed=sorted(a.keys()-b.keys()), changed=changed,
                note='Compares supplied snapshots only; renumbered IDs appear as added/removed.')


def refresh_plan(root):
    """Identify volatile claim IDs and their consumers; do not research or write."""
    entries = manifest(root)
    volatile = {}
    for file in sorted(inside(root, 'ledger').glob('D-*.md')):
        for line in inside(root, file).read_text(encoding='utf-8-sig').splitlines():
            fields = [part.strip() for part in line.split('|')]
            if len(fields) >= 3 and re.fullmatch(r'C-[\w-]+', fields[0]) and 'vol: volatile' in fields[2:]:
                if fields[0] in volatile:
                    raise ValueError(f'Duplicate volatile claim ID: {fields[0]}')
                volatile[fields[0]] = {'ledger': file.relative_to(root).as_posix(), 'sections': []}
    for entry in entries:
        number = SECTION.fullmatch(entry)[1]
        brief = inside(root, f'briefs/{number}.md').read_text(encoding='utf-8-sig')
        claims = set(re.findall(r'(?m)^claims:[ \t]*([^\n]*)', brief))
        if len(claims) != 1:
            raise ValueError(f'Expected one claims field in briefs/{number}.md.')
        for ident in sorted(set(re.findall(r'(?<!\w)C-[\w-]+', claims.pop())) & volatile.keys()):
            volatile[ident]['sections'].append(number)
    return {'volatile_claims': volatile,
            'note': 'Review the listed claims against sources. No claims were checked or sections rewritten.'}


def doctor():
    return dict(python=sys.version.split()[0], **{name: shutil.which(name) for name in ('bash', 'claude', 'pandoc', 'pdflatex')},
                note='No model, web search, or diagram render was invoked.')


def init_book(parent, subject, slug=None, **settings):
    """Create a new isolated workspace; never modify an existing book."""
    if not subject or not subject.strip():
        raise ValueError('Enter your own subject or exam with --subject.')
    if slug is None:
        ascii_text = unicodedata.normalize('NFKD', subject).encode('ascii', 'ignore').decode()
        slug = re.sub(r'[^a-z0-9]+', '-', ascii_text.lower()).strip('-')[:48].rstrip('-') or 'book'
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}', slug) or re.fullmatch(r'con|prn|aux|nul|com[1-9]|lpt[1-9]', slug):
        raise ValueError('Use a book name of 1–48 lowercase letters, digits or hyphens (not a reserved name).')
    shelf = inside(parent, 'ssot-book')
    shelf.mkdir(exist_ok=True)
    count = 1
    while True:
        workspace = shelf / (slug if count == 1 else f'{slug}-{count}')
        try:
            workspace.mkdir()
            break
        except FileExistsError:
            count += 1
    book = workspace / 'ssot-book'
    (book / 'sources').mkdir(parents=True)
    figures = settings.pop('figures', None)
    state = dict(input=subject, stage='charter', queue=[], cursor=0, retries={},
                 units_per_turn=3, audit_round=0, max_audit_rounds=3,
                 figures=figures != 'off', settings={k: v for k, v in settings.items() if v is not None})
    with (book / 'state.json').open('x', encoding='utf-8') as output:
        json.dump(state, output, ensure_ascii=False, indent=2)
        output.write('\n')
    return workspace


def append_run_event(root, batch, outcome, state, **details):
    path = inside(root, 'run-log.jsonl')
    if path.exists() and not path.is_file():
        raise ValueError('run-log.jsonl is not a regular file.')
    record = dict(time=datetime.now(timezone.utc).isoformat(), batch=batch,
                  outcome=outcome, stage=state['stage'], cursor=state['cursor'],
                  audit_round=state.get('audit_round'), retries=state.get('retries'), **details)
    with path.open('a', encoding='utf-8') as output:
        output.write(json.dumps(record) + '\n')
        output.flush()
        os.fsync(output.fileno())


def last_run_event(root):
    log = inside(root, 'run-log.jsonl')
    if not log.is_file():
        return None
    last = None
    with log.open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip():
                try:
                    last = json.loads(line)
                except ValueError:
                    last = {'outcome': 'incomplete log record'}
    return last


def inventory(root):
    folder = inside(root, 'sources')
    formats = {'.md', '.txt', '.pdf'}
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob('*')
                  if not p.is_symlink() and p.is_file() and p.suffix.lower() in formats
                  and inside(folder, p) == p)


def quality(root):
    """Report only measurements present in the saved audit and ledger."""
    metrics_path = inside(root, 'audit/metrics.json')
    metrics = json.loads(metrics_path.read_text(encoding='utf-8-sig')) if metrics_path.is_file() else {}
    if not isinstance(metrics, dict):
        raise ValueError('Invalid audit metrics.')

    def fraction(key, numerator):
        row = metrics.get(key)
        if row is None:
            return 'not recorded'
        if not isinstance(row, dict):
            raise ValueError(f'Invalid audit metric: {key}')
        a, b = row.get(numerator), row.get('total')
        if type(a) is not int or type(b) is not int or not 0 <= a <= b:
            raise ValueError(f'Invalid audit counts: {key}')
        return f'{a}/{b} ({a/b:.0%})' if b else 'none evaluated'

    unverified = set()
    ledger = list(inside(root, 'ledger').glob('D-*.md'))
    for file in ledger:
        for line in inside(root, file).read_text(encoding='utf-8-sig').splitlines():
            row = re.match(r'^\s*(C-[\w-]+)\s*\|.*\|\s*status:\s*unverified\s*$', line)
            if row:
                unverified.add(row[1])
    issues = inside(root, 'open_issues.md')
    dropped = set()
    if issues.is_file():
        for line in issues.read_text(encoding='utf-8-sig').splitlines():
            found = re.match(r'^\s*(?:[-*]\s+)?figure dropped:\s*([^,\s]+)', line, re.I)
            if found:
                dropped.add(found[1])
    return '\n'.join((
        f'Competencies covered: {fraction("coverage", "covered")}',
        f'Practice scenarios passed: {fraction("scenarios", "passed")}',
        f'Claims marked unverified in the ledger: {len(unverified) if ledger else "not recorded"}',
        f'Figures logged as dropped: {len(dropped) if issues.is_file() else "not recorded"}',
        'These are saved audit results, not independent verification.',
    ))


def adaptive_result(stdout):
    """Read peak main-thread request size; result token totals are cumulative."""
    report = None
    peaks = {}
    for line in stdout.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if not isinstance(event, dict):
            raise ValueError('Invalid Claude stream event.')
        if event.get('type') == 'result':
            report = event
        if (event.get('type') != 'assistant' or 'parent_tool_use_id' not in event
                or event['parent_tool_use_id'] is not None or event.get('agent_id')
                or event.get('error') or event.get('aborted')):
            continue
        message = event.get('message')
        if not isinstance(message, dict) or not isinstance(message.get('model'), str):
            continue
        usage = message.get('usage')
        if not isinstance(usage, dict):
            continue
        tokens = [usage.get('input_tokens'), usage.get('output_tokens'),
                  usage.get('cache_read_input_tokens'), usage.get('cache_creation_input_tokens')]
        tokens[2:] = [0 if value is None else value for value in tokens[2:]]
        if any(type(value) is not int or value < 0 for value in tokens):
            continue
        model = message['model']
        peaks[model] = max(peaks.get(model, 0), sum(tokens))
    models = report.get('modelUsage') if report else None
    if not isinstance(models, dict) or not peaks:
        return report, None
    fractions = []
    for model, peak in peaks.items():
        entry = models.get(model)
        window = entry.get('contextWindow') if isinstance(entry, dict) else None
        if type(window) is not int or window <= 0 or not peak:
            return report, None
        fractions.append(min(100, (100 * peak + window - 1) // window))
    return report, max(fractions)


def adaptive_units(state, previous=None):
    """Adjust within a stage and never ask for more than its outstanding units."""
    if state['stage'] in {'charter', 'competencies'}:
        return 1
    remaining = max(1, len(state['queue']) - state['cursor'])
    units = 1
    if previous is not None:
        asked, completed, peak_pct = previous
        if peak_pct is not None:
            if peak_pct >= 75:
                units = max(1, asked // 2)
            elif peak_pct <= 50 and completed >= asked:
                units = asked + 1
            else:
                units = max(1, min(asked, completed))
    return min(units, remaining, 6)


def run_headless(workspace, max_batches, timeout, cli='claude', reviewed=False,
                 recover_units=False, checkpoints=False, adaptive=False):
    """Resume an existing standard-layout book with one foreground call per batch."""
    root = inside(workspace, 'ssot-book')
    active = {'charter', 'competencies', 'ledger', 'graph', 'plan', 'draft', 'audit'}

    def load():
        state = json.loads(inside(root, 'state.json').read_text(encoding='utf-8-sig'))
        if not isinstance(state, dict) or state.get('stage') not in active | {'done'}:
            raise ValueError('Cannot resume: missing or invalid stage.')
        if not isinstance(state.get('queue'), list) or type(state.get('cursor')) is not int or state['cursor'] < 0:
            raise ValueError('Cannot resume: missing or invalid queue/cursor.')
        return state

    def signature(state):
        return json.dumps([state.get(k) for k in ('stage', 'cursor', 'queue', 'audit_round', 'retries')], sort_keys=True)

    if ssot_recovery.pending(root).exists():
        raise ValueError('Unfinished unit transaction. Stop any active runner and use recover before resuming.')
    if checkpoints and not shutil.which('git'):
        raise ValueError('Install Git before enabling section checkpoints.')
    recover_units = recover_units or checkpoints
    if adaptive and recover_units:
        raise ValueError('Adaptive batching cannot be combined with one-unit recovery or checkpoints.')
    before = load()
    seen = {signature(before)}
    if before['stage'] == 'done':
        print('Book already done; no model call made.')
        return 0
    previous = last_run_event(root)
    if previous is not None and (not isinstance(previous, dict) or previous.get('outcome') in {'started', 'review required', 'incomplete log record'}):
        if not reviewed:
            raise ValueError('Review the saved state and partial files before using --acknowledge-review to resume.')
        append_run_event(root, 0, 'review acknowledged', before)
    env = dict(os.environ, SSOT_AUTO_CONTINUE='0')
    command = [cli, '--print', '--output-format', 'stream-json' if adaptive else 'json', '--permission-prompts', 'none',
               '--', '/ssot-forge:continue']
    if adaptive:
        command[1:1] = ['--verbose']
    if before.get('settings', {}).get('offline') is True:
        # Restrict built-in tools to local file operations. Do not inherit MCP
        # servers or local settings. This is not an operating-system sandbox.
        command[1:1] = ['--restricted', '--strict-mcp-config', '--tools', 'Read,Glob,Grep,Write,Edit']
    previous_sample = None
    for batch in range(1, max_batches + 1):
        details = {}
        call = command
        if adaptive:
            units = adaptive_units(before, previous_sample)
            details['requested_units'] = units
            call = command[:-1] + [f'{command[-1]} --batch-units {units}']
        sizing = f', up to {units} unit(s)' if adaptive else ''
        print(f'Headless batch {batch}/{max_batches} (stage: {before["stage"]}{sizing})', flush=True)
        append_run_event(root, batch, 'started', before, **details)
        try:
            if recover_units:
                token, section = ssot_recovery.begin(root, before)
            result = subprocess.run(call, cwd=workspace, env=env, capture_output=True, text=True, timeout=timeout)
            if result.returncode:
                raise ValueError(f'Claude exited with code {result.returncode}: {result.stderr.strip()[-500:]}')
            report, peak = adaptive_result(result.stdout) if adaptive else (json.loads(result.stdout), None)
            if not isinstance(report, dict) or report.get('type') != 'result' or report.get('subtype') != 'success' or report.get('is_error') or report.get('permission_denials'):
                raise ValueError('Claude did not report success or a tool permission was denied. Inspect the saved book before resuming.')
            after = load()
            update = signature(after)
            if after['stage'] != 'done' and update in seen:
                raise ValueError('Saved progress stalled or repeated; inspect state before resuming.')
            if adaptive:
                details['observed_peak_context_percent'] = peak
                previous_sample = None
                if after['stage'] == before['stage'] and after['queue'] == before['queue']:
                    completed = after['cursor'] - before['cursor']
                    if completed > units:
                        raise ValueError('Saved progress exceeded the requested batch size; inspect state before resuming.')
                    previous_sample = units, completed, peak
            if recover_units:
                ssot_recovery.finish(root, before, after, token, section, checkpoints)
        except (OSError, ValueError, subprocess.TimeoutExpired, KeyboardInterrupt):
            append_run_event(root, batch, 'review required', before, **details)
            raise
        before = after
        append_run_event(root, batch, 'done' if before['stage'] == 'done' else 'advanced', before, **details)
        if before['stage'] == 'done':
            print('Book done. Run build to assemble the final Markdown.')
            return 0
        seen.add(update)
    print('Paused at the requested batch limit. Run again to resume explicitly.')
    return 0


def lint(root, entries, texts):
    issues = []
    styles = inside(root, 'style-bans.txt')
    bans = [line.strip() for line in styles.read_text(encoding='utf-8-sig').splitlines()
            if line.strip() and not line.lstrip().startswith('#')] if styles.is_file() else []
    aliases = notation_aliases(root)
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
            for alias, preferred in aliases.items():
                if re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', line):
                    issues.append(f'{rel}:{number}: notation: use {preferred} instead of {alias}')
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


def figure_accessibility(root):
    namespace = '{http://www.w3.org/2000/svg}'
    findings = []
    for path in sorted(inside(root, 'figures').glob('*.svg')):
        try:
            data = inside(root, path).read_text(encoding='utf-8-sig')
            if re.search(r'<!DOCTYPE|<!ENTITY', data, re.I):
                raise ValueError('unsupported XML declaration')
            svg = ET.fromstring(data)
            nodes = [svg.find(namespace + name) for name in ('title', 'desc')]
            ids = [node.get('id') if node is not None and ''.join(node.itertext()).strip() else None for node in nodes]
            referenced = svg.get('aria-labelledby', '').split()
            all_ids = [node.get('id') for node in svg.iter() if node.get('id')]
            if (svg.tag != namespace + 'svg' or svg.get('role') != 'img' or not all(ids)
                    or any(all_ids.count(ident) != 1 or ident not in referenced for ident in ids)
                    or any(ident not in all_ids for ident in referenced)):
                raise ValueError('expected a nonempty title and desc with unique IDs referenced by aria-labelledby, and role="img"')
        except (OSError, ValueError, ET.ParseError) as error:
            findings.append(f'{path.name}: {error}')
    return findings


def notation_aliases(root):
    path = inside(root, 'notation.json')
    if not path.is_file():
        return {}
    registry = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(registry, dict):
        raise ValueError('notation.json must be an object keyed by concept.')
    aliases, canonical = {}, set()
    for concept, fields in registry.items():
        if not concept or not isinstance(fields, dict) or 'name' not in fields or fields.keys() - {'name', 'symbol', 'unit'}:
            raise ValueError('notation.json concepts require a name and may specify a symbol and unit.')
        for field in fields.values():
            if not isinstance(field, dict) or not isinstance(field.get('preferred'), str) or not field['preferred'].strip():
                raise ValueError(f'Invalid preferred notation for {concept}.')
            preferred = field['preferred']
            canonical.add(preferred)
            alternatives = field.get('avoid', [])
            if not isinstance(alternatives, list):
                raise ValueError(f'Invalid notation aliases for {concept}.')
            for alias in alternatives:
                if not isinstance(alias, str) or not alias.strip() or ('\n' in alias) or (alias in aliases and aliases[alias] != preferred):
                    raise ValueError(f'Invalid or conflicting notation alias for {concept}.')
                aliases[alias] = preferred
    if canonical & aliases.keys():
        raise ValueError('Preferred notation cannot also be marked as an alias to avoid.')
    return aliases


def anchored(text, number):
    """Attach the section id to its first heading so deep links land there."""
    lines = text.splitlines()
    fence = None
    for index, line in enumerate(lines):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if marker:
            token = marker[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None and re.match(r'^ {0,3}#{1,6}\s+\S', line):
            lines[index] = re.sub(r'\s*\{#[^}]*\}\s*$', '', line).rstrip() + ' {#section-%s}' % number
            return '\n'.join(lines)
    return '<a id="section-%s"></a>\n\n%s' % (number, text)


def build(root, entries, texts, chapter=None, all_entries=None):
    toc, sections = [], []
    for rel, text in zip(entries, texts):
        number = SECTION.fullmatch(rel)[1]
        heading = re.search(r'^#{1,6}\s+(.+)$', text, re.M)
        label = heading[1].strip() if heading else f'Section {number}'
        label = markdown_label(label)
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
            if target in (all_entries or entries) and not link.fragment and not link.query:
                new = ('' if target in entries else 'book.md') + '#section-' + SECTION.fullmatch(target)[1]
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
        sections.append(anchored(''.join(rewritten).strip(), number))
    dest = root / ('book.md' if chapter is None else f'chapter-{chapter:02d}.md')
    front, back = reading_aids(root, entries, texts) if chapter is None else ([], [])
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=root, delete=False) as output:
            temp = Path(output.name)
            output.write('\n\n'.join(front + ['# Contents\n\n' + '\n'.join(toc)] + sections + back) + '\n')
        temp.replace(dest)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status', 'lint', 'build', 'sources', 'quality', 'run', 'estimate', 'doctor', 'init', 'blueprint-diff', 'refresh-plan', 'export', 'figure-a11y', 'recover'])
    parser.add_argument('--book', type=Path, default=Path('ssot-book'), help='Path to the book directory.')
    parser.add_argument('--allow-model-calls', action='store_true', help='Required for run; uses your Claude quota.')
    parser.add_argument('--max-batches', type=int, default=1, help='Maximum model-driven batches per run (not a token cap).')
    parser.add_argument('--timeout', type=int, default=600, help='Maximum seconds per headless batch.')
    parser.add_argument('--chapters', action='store_true', help='With build, also write one Markdown file per chapter.')
    parser.add_argument('--acknowledge-review', action='store_true', help='Resume after personally reviewing a failed headless batch.')
    parser.add_argument('--recover-units', action='store_true', help='Protect each headless unit with a local recovery snapshot.')
    parser.add_argument('--section-checkpoints', action='store_true', help='Protect units and commit passed sections to private local Git history.')
    parser.add_argument('--adaptive-batches', action='store_true', help='With run, size unprotected batches from prior context pressure (not a token cap).')
    parser.add_argument('--confirm-rollback', action='store_true', help='With recover, confirm replacement of unfinished generated files.')
    parser.add_argument('--subject', help='With init, the user-supplied subject or exam.')
    parser.add_argument('--slug', help='With init, set the workspace folder name.')
    parser.add_argument('--region', help='With init, preferred regional scope.')
    parser.add_argument('--exam-version', help='With init, request a particular exam version.')
    parser.add_argument('--language', help='With init, request a writing language.')
    parser.add_argument('--depth', choices=['quick', 'standard', 'deep'], help='With init, preferred depth.')
    parser.add_argument('--figures', choices=['on', 'off'], help='With init, set whether figures are planned.')
    parser.add_argument('--offline', action='store_true', help='With init, use supplied book sources only; Claude itself still needs access.')
    parser.add_argument('--mock-exam', action='store_true', help='With init, request a model-generated mock exam for a certification book.')
    parser.add_argument('--current', type=Path, help='With blueprint-diff, path to a newer blueprint JSON snapshot.')
    parser.add_argument('--format', choices=['html', 'epub', 'pdf'], help='Output format for export.')
    args = parser.parse_args()
    root = args.book.resolve()
    try:
        if args.command == 'recover':
            if not ssot_recovery.pending(root).exists():
                print('No pending unit. Nothing changed.')
                return 0
            if not args.confirm_rollback:
                raise ValueError('Stop any active runner and use recover --confirm-rollback to restore generated files.')
            outcome = ssot_recovery.recover(root)
            saved = json.loads(inside(root, 'state.json').read_text(encoding='utf-8-sig'))
            append_run_event(root, 0, outcome, saved)
            print('Finalized the saved checkpoint.' if outcome == 'finalized' else 'Restored the pre-unit state; run again to retry the unit.')
            return 0
        if args.command == 'figure-a11y':
            issues = figure_accessibility(root)
            if issues:
                print('\n'.join(issues), file=sys.stderr)
                return 1
            print('No SVG accessibility metadata issues found in the supplied figures.')
            return 0
        if args.command == 'export':
            if not args.format:
                raise ValueError('Choose --format html, epub, or pdf.')
            from ssot_export import export
            print(export(root, args.format))
            return 0
        if args.command == 'refresh-plan':
            print(json.dumps(refresh_plan(root), indent=2))
            return 0
        if args.command == 'blueprint-diff':
            if not args.current:
                raise ValueError('Pass --current with an official blueprint snapshot you prepared.')
            print(json.dumps(compare_blueprints(inside(root, 'audit/objective-map.json'), args.current), indent=2))
            return 0
        if args.command == 'init':
            print(init_book(Path.cwd().resolve(), args.subject, args.slug, region=args.region,
                            exam_version=args.exam_version, language=args.language, depth=args.depth, figures=args.figures,
                            offline=True if args.offline else None, mock_exam=True if args.mock_exam else None))
            return 0
        if args.command == 'doctor':
            print(json.dumps(doctor(), indent=2))
            return 0
        if args.command == 'estimate':
            print(json.dumps(planning_estimate(root), indent=2))
            return 0
        if args.command == 'sources':
            print(json.dumps(inventory(root), indent=2))
            return 0
        if args.command == 'quality':
            print(quality(root))
            return 0
        if args.command == 'run':
            if not args.allow_model_calls:
                raise ValueError('run calls Claude. Pass --allow-model-calls only in a workspace you trust.')
            if not 1 <= args.max_batches <= 100 or args.timeout < 1:
                raise ValueError('Specify 1–100 batches and a positive timeout.')
            if root != (Path.cwd() / 'ssot-book').absolute():
                raise ValueError('Run from the trusted workspace containing the standard ssot-book directory.')
            return run_headless(Path.cwd().resolve(), args.max_batches, args.timeout, reviewed=args.acknowledge_review,
                                recover_units=args.recover_units, checkpoints=args.section_checkpoints,
                                adaptive=args.adaptive_batches)
        if args.command == 'status':
            is_pending = ssot_recovery.pending(root).exists()
            try:
                summary = status(root)
            except (OSError, ValueError):
                if not is_pending:
                    raise
                summary = {'stage': None, 'note': 'Live state unreadable; recover the pending unit.'}
            print(json.dumps(dict(summary, pending_unit=is_pending, last_headless_event=last_run_event(root)), indent=2))
            return 0
        entries = manifest(root)
        texts = [inside(root, entry).read_text(encoding='utf-8-sig') for entry in entries]
        issues = lint(root, entries, texts)
        if issues:
            print('\n'.join(issues), file=sys.stderr)
            return 1
        if args.command == 'build':
            groups = chapter_groups(root, entries) if args.chapters else {}
            print(build(root, entries, texts))
            by_entry = dict(zip(entries, texts))
            for chapter, group in groups.items():
                print(build(root, group, [by_entry[entry] for entry in group], chapter, entries))
        else:
            print(f'Checked {len(entries)} sections; no issues found in the supported checks.')
    except KeyboardInterrupt:
        print('Interrupted; inspect the saved checkpoint before resuming.', file=sys.stderr)
        return 130
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f'ssot: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
