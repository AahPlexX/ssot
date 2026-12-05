"""Convert a locally assembled SSOT book with Pandoc. No model calls."""

import base64
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET


MATH_COMMANDS = set('frac sqrt cdot times div pm mp le leq ge geq ne neq approx sum prod int infty '
                    'left right alpha beta gamma delta epsilon theta lambda mu pi rho sigma tau phi '
                    'omega Delta Sigma Omega sin cos tan log ln exp lim mathrm mathbf text overline'.split())
HEADING = re.compile(r'<h([1-6])([^>]*)>(.*?)</h\1>', re.S)
ANCHOR = re.compile(r'<span id="section-(\d{4})"></span>\s*')
TEMPLATE = Path(__file__).resolve().parent / 'templates' / 'reader.html'


def call(args, **kwargs):
    result = subprocess.run(args, capture_output=True, timeout=120, **kwargs)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace').strip() or 'Document conversion failed.')
    return result.stdout


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staging:
        temp = Path(staging.name)
        try:
            staging.write(data)
            staging.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def plain(markup):
    return html.unescape(re.sub(r'<[^>]+>', '', markup)).strip()


def attr(attrs, name):
    match = re.search(name + r'="([^"]*)"', attrs)
    return match.group(1) if match else None


def front_slices(markup):
    """One slice per front-matter heading, keeping any lead-in with the first."""
    headings = list(HEADING.finditer(markup))
    if not headings:
        return [markup.strip()] if markup.strip() else []
    level = min(int(heading.group(1)) for heading in headings)
    starts = [heading.start() for heading in headings if int(heading.group(1)) == level]
    lead = markup[:starts[0]].strip()
    out = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(markup)
        chunk = markup[start:end].strip()
        if index == 0 and lead:
            chunk = lead + '\n' + chunk
        if chunk:
            out.append(chunk)
    return out


def section_slices(body):
    """The first heading opens the section; a later level-1 heading starts new matter."""
    headings = list(HEADING.finditer(body))
    first = headings[0].start() if headings else -1
    starts = [0] + [heading.start() for heading in headings
                    if int(heading.group(1)) == 1 and heading.start() != first]
    out = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(body)
        chunk = body[start:end].strip()
        if chunk:
            out.append(chunk)
    return out


def subs(chunk, heading):
    if heading is None:
        return []
    level = int(heading.group(1)) + 1
    found = []
    for match in HEADING.finditer(chunk):
        ident = attr(match.group(2), 'id')
        if int(match.group(1)) == level and ident:
            found.append(dict(id=ident, label=plain(match.group(3))))
    return found


def section_chunks(fragment):
    """Split at legacy span anchors or at headings that already carry the section id."""
    marks = [(match.start(), match.end(), match.group(1))
             for match in ANCHOR.finditer(fragment)]
    for heading in HEADING.finditer(fragment):
        ident = attr(heading.group(2), 'id') or ''
        if re.fullmatch(r'section-[0-9]{4}', ident):
            marks.append((heading.start(), heading.start(), ident[len('section-'):]))
    if not marks:
        return fragment, []
    marks.sort()
    chunks = []
    for index, (start, body_start, number) in enumerate(marks):
        end = marks[index + 1][0] if index + 1 < len(marks) else len(fragment)
        chunks.append((number, fragment[body_start:end]))
    return fragment[:marks[0][0]], chunks


def reader_parts(fragment):
    # Pandoc wraps a bare anchor in an empty paragraph; unwrap it so the split
    # cannot leave an unclosed <p> in the previous section.
    fragment = re.sub(r'<p>\s*(<span id="section-[0-9]{4}"></span>)\s*</p>', r'\1', fragment)
    front, chunks = section_chunks(fragment)
    parts = []
    if front.strip():
        for chunk in front_slices(front):
            heading = HEADING.search(chunk)
            parts.append(dict(id=(attr(heading.group(2), 'id') if heading else 'part-front'),
                              number=None, label=plain(heading.group(3)) if heading else 'Front matter',
                              html=chunk, subs=subs(chunk, heading)))
    for number, body in chunks:
        for position, chunk in enumerate(section_slices(body)):
            heading = HEADING.search(chunk)
            if position == 0:
                ident = 'section-' + number
            else:
                ident = attr(heading.group(2), 'id') if heading else None
                if not ident:
                    raise ValueError('Every back-matter part needs a heading carrying an id.')
            parts.append(dict(id=ident, number=number if position == 0 else None,
                              label=plain(heading.group(3)) if heading else 'Section ' + number,
                              html=chunk, subs=subs(chunk, heading)))
    return [part for part in parts if part['html'].strip()]


def with_number(part):
    heading = HEADING.search(part['html'])
    if not heading:
        return part['html']
    number = part['number'] or ''
    block = '<div class="part-head"><span class="num">%s</span>%s</div>' % (number, heading.group(0))
    return part['html'][:heading.start()] + block + part['html'][heading.end():]


def navigation(parts):
    rows = []
    for part in parts:
        number = html.escape(part['number'] or '\u00b7')
        label = html.escape(part['label'])
        row = ('<li><a href="#%s"><span class="n">%s</span><span class="t">%s</span></a>'
               % (html.escape(part['id'], quote=True), number, label))
        if part['subs']:
            row += '<ul>'
            for child in part['subs']:
                row += ('<li><a href="#%s"><span class="n"></span><span class="t">%s</span></a></li>'
                        % (html.escape(child['id'], quote=True), html.escape(child['label'])))
            row += '</ul>'
        rows.append(row + '</li>')
    return '\n'.join(rows)


def book_title(root):
    title, lang = 'Study book', 'en'
    path = root / 'state.json'
    if path.is_file():
        try:
            state = json.loads(path.read_text(encoding='utf-8-sig'))
        except ValueError:
            state = None
        if isinstance(state, dict):
            value = state.get('input')
            if isinstance(value, str) and value.strip():
                title = re.sub(r'\s+', ' ', value).strip()[:120]
            language = (state.get('settings') or {}).get('language')
            if isinstance(language, str) and re.fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*', language):
                lang = language
    return title, lang


def reader_html(root, tree, pandoc, work):
    fragment = call([pandoc, '-f', 'json', '-t', 'html5', '--mathml', '--wrap=none'],
                    input=json.dumps(tree).encode()).decode('utf-8')
    mimes = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml'}

    def embed(match):
        path = work / match.group(1)
        if not path.is_file():
            raise ValueError('Prepared figure is missing: ' + match.group(1))
        mime = mimes.get(path.suffix.lower())
        return 'src="data:%s;base64,%s"' % (mime, base64.b64encode(path.read_bytes()).decode('ascii'))

    fragment = re.sub(r'src="(figure-[0-9]+\.(?:png|jpg|jpeg|svg))"', embed, fragment)
    if re.search(r'<(script|iframe|object|embed|form)\b', fragment, re.I) or re.search(r'\son[a-z]+\s*=', fragment, re.I):
        raise ValueError('Unsafe markup reached the reader.')
    parts = reader_parts(fragment)
    if not parts:
        raise ValueError('Nothing to render; assemble the book first.')
    body = '\n'.join('<section class="part" id="%s" data-title="%s">\n%s\n</section>'
                     % (html.escape(part['id'], quote=True), html.escape(part['label'], quote=True), with_number(part))
                     for part in parts)
    template = TEMPLATE.read_text(encoding='utf-8')
    counted = sum(1 for part in parts if part['number'])
    figures = len(re.findall(r'<img\b', fragment))
    summary = ('%d section%s' % (counted, '' if counted == 1 else 's')
               + (' \u00b7 %d figure%s' % (figures, '' if figures == 1 else 's') if figures else ''))
    values = {'%%LANG%%': html.escape(book_title(root)[1], quote=True),
              '%%TITLE%%': html.escape(book_title(root)[0]),
              '%%CRUMB%%': html.escape(parts[0]['label']),
              '%%COUNT%%': summary, '%%NAV%%': navigation(parts), '%%BODY%%': body}
    for token in values:
        if template.count(token) < 1:
            raise ValueError('Reader template is missing a placeholder: ' + token)
    for token, value in values.items():
        template = template.replace(token, value)
    return template.encode('utf-8')


def strip_contents(blocks):
    out, index = [], 0
    while index < len(blocks):
        block = blocks[index]
        if block.get('t') == 'Header' and block['c'][0] == 1:
            words = plain_inlines(block['c'][2]).strip().lower()
            if words == 'contents':
                index += 1
                if index < len(blocks) and blocks[index].get('t') in {'BulletList', 'OrderedList'}:
                    index += 1
                continue
        out.append(block)
        index += 1
    return out


def plain_inlines(node):
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return ''.join(plain_inlines(item) for item in node)
    if isinstance(node, dict):
        return plain_inlines(node.get('c'))
    return ''


def export(root, format_name):
    if format_name not in {'html', 'epub', 'pdf'}:
        raise ValueError('Unsupported export format.')
    pandoc = shutil.which('pandoc')
    if not pandoc:
        raise ValueError('Install Pandoc before exporting.')
    book = root / 'book.md'
    if book.resolve().parent != root:
        raise ValueError('book.md must be inside the book directory.')
    text = book.read_text(encoding='utf-8-sig')
    # Book assembly emits these anchors for cross-references. Preserve them as
    # Markdown spans while disabling arbitrary raw markup and YAML metadata.
    text = re.sub(r'^<a id="(section-\d{4})"></a>$', r'[]{#\1}', text, flags=re.M)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        tree = json.loads(call([pandoc, '--sandbox', '-f', 'markdown-raw_html-raw_tex-raw_attribute-yaml_metadata_block', '-t', 'json'], input=text.encode()))
        tree['meta'] = {'title': {'t': 'MetaString', 'c': book_title(root)[0]}}
        copied = {}

        def sanitize(node):
            if isinstance(node, list):
                for value in node:
                    sanitize(value)
            elif isinstance(node, dict):
                if node.get('t') in {'RawBlock', 'RawInline'}:
                    raise ValueError('Raw markup is not supported in export.')
                if node.get('t') == 'Math':
                    formula = node['c'][1]
                    if (not re.fullmatch(r'[A-Za-z0-9\\ {}_+^=().,<>|*/:\[\]!\-\t]+', formula)
                            or '^^' in formula
                            or re.search(r'\\(?![A-Za-z])', formula)
                            or not set(re.findall(r'\\([A-Za-z]+)', formula)) <= MATH_COMMANDS):
                        raise ValueError('Unsupported formula notation. Use basic mathematical commands only.')
                    depth = 0
                    for character in formula:
                        depth += (character == '{') - (character == '}')
                        if depth < 0:
                            raise ValueError('Unbalanced formula braces.')
                    if depth:
                        raise ValueError('Unbalanced formula braces.')
                if node.get('t') in {'Image', 'Link'}:
                    attrs, _, target = node['c']
                    attrs[2] = []
                    url = urlsplit(target[0])
                    if node['t'] == 'Link':
                        if url.scheme not in {'http', 'https', 'mailto'} and not target[0].startswith('#'):
                            target[0] = '#'
                    else:
                        path = (root / unquote(url.path)).resolve()
                        figures = root / 'figures'
                        if url.scheme or url.netloc or url.query or url.fragment or figures not in path.parents or not path.is_file():
                            raise ValueError(f'Export only embeds local files under figures/: {target[0]}')
                        ext = path.suffix.lower()
                        if ext not in {'.png', '.jpg', '.jpeg', '.svg'}:
                            raise ValueError(f'Unsupported figure format: {ext}')
                        if path not in copied:
                            name = f'figure-{len(copied)+1}{ext}'
                            if ext == '.svg':
                                # Validate the XML and reject executable or
                                # external content before calling a renderer.
                                contents = path.read_bytes()
                                svg_text = contents.decode('utf-8-sig')
                                if '\x00' in svg_text or re.search(r'<!DOCTYPE|<!ENTITY|<\?xml-stylesheet', svg_text, re.I):
                                    raise ValueError(f'Unsafe SVG declaration: {path.name}')
                                try:
                                    svg = ET.fromstring(contents)
                                except ET.ParseError as error:
                                    raise ValueError(f'Invalid SVG {path.name}: {error}') from error
                                if svg.tag != '{http://www.w3.org/2000/svg}svg':
                                    raise ValueError(f'Invalid SVG root: {path.name}')
                                for el in svg.iter():
                                    tag = el.tag.rsplit('}', 1)[-1].lower()
                                    if tag in {'script', 'foreignobject', 'image', 'a'}:
                                        raise ValueError(f'Unsupported SVG element: {tag}')
                                    values = list(el.attrib.values()) + ([el.text or ''] if tag == 'style' else [])
                                    for key, value in el.attrib.items():
                                        key = key.rsplit('}', 1)[-1].lower()
                                        if key.startswith('on') or (key == 'href' and not value.startswith('#')) or key == 'base':
                                            raise ValueError(f'External or active SVG attribute: {key}')
                                    for value in values:
                                        rest = re.sub(r'''url\(\s*['"]?#[\w.:-]+['"]?\s*\)''', '', value, flags=re.I)
                                        if re.search(r'url\s*\(|@|\\|/\*', rest, re.I):
                                            raise ValueError(f'External or unsupported SVG style: {path.name}')
                                renderer = shutil.which('rsvg-convert')
                                if not renderer:
                                    raise ValueError('Install rsvg-convert to export SVG figures.')
                                name = f'figure-{len(copied)+1}.png'
                                (work / name).write_bytes(call([renderer, '--width', '1600', '--keep-aspect-ratio'], input=contents))
                            else:
                                shutil.copyfile(path, work / name)
                            copied[path] = name
                        target[0] = copied[path]
                for value in node.values():
                    sanitize(value)

        sanitize(tree['blocks'])
        destination = root / f'book.{format_name}'
        if format_name == 'html':
            tree['blocks'] = strip_contents(tree['blocks'])
            atomic_write(destination, reader_html(root, tree, pandoc, work))
            return destination
        output = work / f'book.{format_name}'
        args = [pandoc, '-f', 'json', '-s', '-o', str(output)]
        if format_name == 'pdf':
            engine = shutil.which('xelatex')
            if not engine:
                raise ValueError('Install XeLaTeX before exporting PDF.')
            args += ['--pdf-engine', engine, '--pdf-engine-opt=-no-shell-escape', '-V', 'fontfamily=fontspec', '-V', 'mainfont=DejaVu Serif']
        call(args, input=json.dumps(tree).encode(), cwd=work)
        if not output.is_file() or not output.stat().st_size:
            raise ValueError('Pandoc produced no output.')
        atomic_write(destination, output.read_bytes())
        return destination
