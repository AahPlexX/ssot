"""Convert a locally assembled SSOT book with Pandoc. No model calls."""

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


def call(args, **kwargs):
    result = subprocess.run(args, capture_output=True, timeout=120, **kwargs)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace').strip() or 'Document conversion failed.')
    return result.stdout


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
        tree['meta'] = {'title': {'t': 'MetaString', 'c': 'Study book'}}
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
        output = work / f'book.{format_name}'
        args = [pandoc, '-f', 'json', '-s', '-o', str(output)]
        if format_name == 'html':
            args += ['--embed-resources', '--mathml']
        elif format_name == 'pdf':
            engine = shutil.which('xelatex')
            if not engine:
                raise ValueError('Install XeLaTeX before exporting PDF.')
            args += ['--pdf-engine', engine, '--pdf-engine-opt=-no-shell-escape', '-V', 'fontfamily=fontspec', '-V', 'mainfont=DejaVu Serif']
        call(args, input=json.dumps(tree).encode(), cwd=work)
        if not output.is_file() or not output.stat().st_size:
            raise ValueError('Pandoc produced no output.')
        destination = root / output.name
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as staging:
            temporary = Path(staging.name)
        try:
            shutil.copyfile(output, temporary)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination
