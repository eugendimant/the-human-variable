"""Assemble the single-file offline game (index.html) from src/.
Run: python src/build.py        Check only: python src/build.py --check"""
import base64, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'

def bare(code):
    """JavaScript or CSS without its comments: the pages go to every laptop in the room, the notes stay in src/. Strings, templates and regular expressions are copied as they are."""
    out, i, n, depth, last = [], 0, len(code), [], ''   # depth: open braces inside each ${ } of a template
    def template(i):   # copy a template literal's text from i until its end or the next ${
        while i < n:
            if code[i] == '\\': out.append(code[i:i + 2]); i += 2
            elif code[i] == '`': out.append('`'); return i + 1
            elif code.startswith('${', i): out.append('${'); depth.append(0); return i + 2
            else: out.append(code[i]); i += 1
        return i
    while i < n:
        ch, two = code[i], code[i:i + 2]
        if two == '/*':
            i = code.index('*/', i) + 2; out.append(' '); continue
        if two == '//':
            i = code.find('\n', i); i = n if i < 0 else i; continue
        if ch in '"\'' or (ch == '/' and (not last or last in '(,=:[!&|?{};+-*%<>~^' or re.search(r'\b(return|typeof|case|in|of|delete|void|throw|new|else|do)\s*$', ''.join(out[-12:])))):
            j, cls = i + 1, False
            while cls or code[j] != ch:
                if code[j] == '\\': j += 1
                elif ch == '/' and code[j] in '[]': cls = code[j] == '['
                j += 1
            out.append(code[i:j + 1]); last = ')'; i = j + 1; continue
        if ch == '`': out.append('`'); i = template(i + 1); last = ')' if out[-1] == '`' else '{'; continue
        if depth and ch == '{': depth[-1] += 1
        if depth and ch == '}':
            if depth[-1] == 0: depth.pop(); out.append('}'); i = template(i + 1); last = ')' if out[-1] == '`' else '{'; continue
            depth[-1] -= 1
        out.append(ch); i += 1
        if not ch.isspace(): last = ch
    return re.sub(r'[ \t]+\n', '\n', re.sub(r'\n\s*\n+', '\n', ''.join(out)) if '`' not in code else ''.join(out))

def bare_css(css): return re.sub(r'\n\s*\n+', '\n', re.sub(r'/\*(?!@).*?\*/', '', css, flags=re.S))

def b64(name): return base64.b64encode((SRC / 'fonts' / name).read_bytes()).decode()

def build():
    bank = json.loads((SRC / 'bank.json').read_text(encoding='utf-8'))
    css = bare_css((SRC / 'app.css').read_text(encoding='utf-8'))
    css = (css.replace('/*@FONT_SANS@*/', b64('schibsted-grotesk-latin-wght-normal.woff2'))
              .replace('/*@FONT_SERIF@*/', b64('newsreader-latin-wght-normal.woff2'))
              .replace('/*@FONT_SERIF_I@*/', b64('newsreader-latin-wght-italic.woff2')))
    data = json.dumps(bank, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = (SRC / 'shell.html').read_text(encoding='utf-8').replace('/*@VERSION@*/', (ROOT / 'VERSION').read_text().strip())
    parts = {'/*@CSS@*/': css, '/*@BANK@*/': data,
             '/*@SCORING@*/': bare((SRC / 'scoring.js').read_text(encoding='utf-8')),
             '/*@JS@*/': bare((SRC / 'tie.js').read_text(encoding='utf-8') + (SRC / 'app.js').read_text(encoding='utf-8'))}
    for k, v in parts.items():
        assert html.count(k) == 1, k
        html = html.replace(k, v)
    return html

def build_classroom():
    bank = json.loads((SRC / 'bank.json').read_text(encoding='utf-8'))
    css = bare_css((SRC / 'app.css').read_text(encoding='utf-8') + (SRC / 'classroom.css').read_text(encoding='utf-8'))
    css = (css.replace('/*@FONT_SANS@*/', b64('schibsted-grotesk-latin-wght-normal.woff2'))
              .replace('/*@FONT_SERIF@*/', b64('newsreader-latin-wght-normal.woff2'))
              .replace('/*@FONT_SERIF_I@*/', b64('newsreader-latin-wght-italic.woff2')))
    html = (SRC / 'classroom_shell.html').read_text(encoding='utf-8')
    parts = {'/*@CSS@*/': css, '/*@BANK@*/': json.dumps(bank, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'),
             '/*@QR@*/': (SRC / 'vendor' / 'qrcode.js').read_text(encoding='utf-8'), '/*@JS@*/': bare((SRC / 'tie.js').read_text(encoding='utf-8') + (SRC / 'classroom.js').read_text(encoding='utf-8'))}
    for k, v in parts.items():
        assert html.count(k) == 1, k
        html = html.replace(k, v)
    return html

if __name__ == '__main__':
    outputs = {ROOT / 'index.html': build(), ROOT / 'classroom.html': build_classroom()}
    if '--check' in sys.argv:
        stale = [p.name for p, out in outputs.items() if not p.exists() or p.read_text(encoding='utf-8') != out]
        print('built pages are current' if not stale else f'STALE: {stale}; run python src/build.py'); sys.exit(1 if stale else 0)
    for p, out in outputs.items():
        p.write_text(out, encoding='utf-8'); print(f'Built {p.name} ({len(out)//1024} KB)')
