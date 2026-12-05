#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera as versões traduzidas de public/home.html.

    python3 scripts/i18n/build.py extract   # lista os textos em scripts/i18n/pt.json
    python3 scripts/i18n/build.py build     # gera public/en.html, fr.html, es.html e it.html

A página em português (public/home.html) é a fonte. As traduções ficam em
scripts/i18n/<idioma>.json, na forma {"texto em português": "tradução"}.
Nos textos, <1>...</1>, <2/> etc. marcam as tags internas (negrito, quebra de
linha...) e precisam aparecer iguais na tradução.
Texto sem tradução continua em português e é listado no fim do build.
Depois de editar o home.html: rode o build e publique também os .html gerados.
"""
import html, json, os, re, sys, urllib.parse
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'public', 'home.html')
DIR = os.path.dirname(os.path.abspath(__file__))
# idioma: (atributo lang, og:locale, locale de números)
LANGS = {'en': ('en', 'en_US', 'en-US'), 'fr': ('fr', 'fr_FR', 'fr-FR'),
         'es': ('es', 'es_ES', 'es-ES'), 'it': ('it', 'it_IT', 'it-IT')}
SITE = 'https://www.bitupita.com'
INLINE = {'b', 'i', 'em', 'strong', 'span', 'small', 'br', 'sup', 'sub', 'a', 'u', 'wbr', 'abbr', 'tspan'}
VOID = {'br', 'img', 'input', 'meta', 'link', 'hr', 'source', 'wbr', 'area', 'base', 'col', 'embed', 'track'}
SKIP = {'script', 'style'}
ATTRS = ('alt', 'aria-label', 'title', 'placeholder', 'data-leg')
META = {'description', 'keywords', 'og:title', 'og:description', 'og:site_name', 'og:image:alt',
        'twitter:title', 'twitter:description'}
# textos que os scripts escrevem na tela: 'lit' = literal inteiro entre aspas, 'sub' = trecho dentro de um literal
SCRIPT = [('lit', 'Dois andares com terraço'), ('lit', 'Térrea de 94 m²'), ('lit', 'Térrea de 60 m²'),
          ('lit', 'Reservado'), ('lit', 'Vendido'), ('lit', 'GUARDERIA'), ('lit', 'MAR'), ('lit', 'RUA PÚBLICA'),
          ('lit', 'Casa '), ('lit', 'térreo'), ('lit', '2º andar'), ('lit', 'terraço'), ('lit', ' · olho na cota '),
          ('sub', 'A vista 3D não carregou neste navegador. O croqui e a tabela trazem as mesmas medidas.'),
          ('sub', 'Este navegador não liberou gráficos 3D aqui. O croqui e a tabela acima trazem as mesmas medidas.'),
          ('sub', 'Entrevista: onde dá para construir em Bitupitá')]
# só números, unidades e símbolos: não precisa de tradutor, só de formato
NUMERIC = re.compile(r'^[\d\s.,×x%+\-–·/()°ºª:~≈<>]*(?:(?:m²|m2|m|km|cm|min|h|R\$|US\$|ha)[\d\s.,×x%+\-–·/()°ºª:~≈<>]*)*$')


def norm(t):
    return re.sub(r'\s+', ' ', t).strip()


class Node:
    __slots__ = ('tag', 'start', 'inner', 'end', 'kids', 'texts', 'attrs')

    def __init__(self, tag, start, inner, attrs):
        self.tag, self.start, self.inner, self.end = tag, start, inner, None
        self.kids, self.texts, self.attrs = [], [], dict(attrs)


class Tree(HTMLParser):
    def __init__(self, src):
        super().__init__(convert_charrefs=False)
        self.src = src
        self.ls = [0] + [m.end() for m in re.finditer('\n', src)]
        self.root = Node('#root', 0, 0, [])
        self.root.end = len(src)
        self.stack = [self.root]
        self.tags = []          # (início, fim, tag, attrs) de cada tag de abertura
        self.feed(src)
        self.close()

    def pos(self):
        l, c = self.getpos()
        return self.ls[l - 1] + c

    def handle_starttag(self, tag, attrs):
        p = self.pos()
        raw = self.get_starttag_text()
        n = Node(tag, p, p + len(raw), attrs)
        self.tags.append((p, p + len(raw), tag, dict(attrs)))
        self.stack[-1].kids.append(n)
        if tag in VOID or raw.endswith('/>'):
            n.end = n.inner
        else:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        p = self.pos()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                for n in self.stack[i:]:
                    n.end = p
                del self.stack[i:]
                return

    def _text(self, length):
        p = self.pos()
        t = self.stack[-1].texts
        if t and t[-1][1] == p:
            t[-1] = (t[-1][0], p + length)
        else:
            t.append((p, p + length))

    def handle_data(self, data):
        self._text(len(data))

    def handle_entityref(self, name):
        p = self.pos()
        self._text(len(name) + (2 if self.src[p + len(name) + 1:p + len(name) + 2] == ';' else 1))

    def handle_charref(self, name):
        p = self.pos()
        self._text(len(name) + (3 if self.src[p + len(name) + 2:p + len(name) + 3] == ';' else 2))


def units(src):
    """Devolve [(início, fim)] dos trechos traduzíveis, sem sobreposição, e a árvore."""
    t = Tree(src)
    out = []

    def has_text(n):
        return any(src[a:b].strip() for a, b in n.texts)

    def all_inline(n):
        return all(k.tag in INLINE and k.attrs.get('translate') != 'no' and all_inline(k) for k in n.kids)

    def walk(n):
        if n.tag in SKIP or n.attrs.get('translate') == 'no':
            return
        if n is not t.root and has_text(n) and all_inline(n):
            out.append((n.inner, n.end))
            return
        for a, b in n.texts:
            if src[a:b].strip():
                out.append((a, b))
        for k in n.kids:
            walk(k)

    walk(t.root)
    return sorted(out), t


TAG = re.compile(r'<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>')


def tokenize(fragment):
    """Troca as tags internas por <1>...</1>, <2/>: devolve (texto, tags de abertura, tags de fechamento)."""
    tags, closers, stack = [], {}, []

    def sub(m):
        close, name, rest = m.group(1), m.group(2).lower(), m.group(3)
        if close:
            i = stack.pop() if stack else 0
            closers[i] = m.group(0)
            return f'</{i}>'
        tags.append(m.group(0))
        i = len(tags)
        if name in VOID or rest.rstrip().endswith('/'):
            return f'<{i}/>'
        stack.append(i)
        return f'<{i}>'

    return TAG.sub(sub, fragment), tags, closers


def untokenize(text, tags, closers):
    def sub(m):
        close, i = m.group(1), int(m.group(2))
        if close:
            return closers.get(i, '')
        return tags[i - 1] if 0 < i <= len(tags) else ''

    return re.sub(r'<(/?)(\d+)(/?)>', sub, text)


def numfmt(lang, s):
    if lang == 'en':
        return re.sub(r'\d[\d.,]*\d', lambda m: m.group(0).translate(str.maketrans('.,', ',.')), s)
    if lang == 'fr':
        return re.sub(r'(?<=\d)\.(?=\d{3}(?!\d))', ' ', s)
    return s


def is_numeric(key):
    return bool(NUMERIC.match(html.unescape(re.sub(r'<[^>]+>', '', key))))


def wa_parts(href):
    m = re.match(r'(https://wa\.me/\d+\?text=)(.*)$', href)
    return (m.group(1), urllib.parse.unquote(m.group(2))) if m else None


def collect(src):
    us, tree = units(src)
    keys = []
    for a, b in us:
        k = norm(tokenize(src[a:b])[0])
        if k and not is_numeric(k):
            keys.append(('texto', k))
    for a, b, tag, attrs in tree.tags:
        for at in ATTRS:
            v = attrs.get(at)
            if v and re.search(r'[A-Za-zÀ-ÿ]{2}', v):
                keys.append(('atributo', norm(v)))
        if tag == 'meta' and (attrs.get('name') in META or attrs.get('property') in META) and attrs.get('content'):
            keys.append(('meta', norm(attrs['content'])))
        if tag == 'a' and attrs.get('href') and wa_parts(attrs['href']):
            keys.append(('whatsapp', wa_parts(attrs['href'])[1]))
    for mode, v in SCRIPT:
        keys.append(('script', v))
    seen, uniq = set(), []
    for kind, k in keys:
        if k not in seen:
            seen.add(k)
            uniq.append({'k': kind, 't': k})
    return uniq


def extract():
    src = open(SRC, encoding='utf-8').read()
    u = collect(src)
    json.dump(u, open(os.path.join(DIR, 'pt.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    from collections import Counter
    print(len(u), 'textos', dict(Counter(x['k'] for x in u)), sum(len(x['t'].split()) for x in u), 'palavras')


def set_attr(raw, name, value):
    esc = html.escape(value, quote=True)
    return re.sub(r'(\s' + re.escape(name) + r'=")[^"]*(")', lambda m: m.group(1) + esc + m.group(2), raw, count=1)


def translate(src, lang, d, missing):
    def tr(key):
        if key in d and d[key].strip():
            return d[key]
        missing.add(key)
        return None

    # 1) textos visíveis
    us, _ = units(src)
    out, last = [], 0
    for a, b in us:
        frag = src[a:b]
        tok, tags, closers = tokenize(frag)
        key = norm(tok)
        if not key:
            continue
        if is_numeric(key):
            new = numfmt(lang, frag)
        else:
            t = tr(key)
            if t is None:
                continue
            new = frag[:len(frag) - len(frag.lstrip())] + untokenize(t, tags, closers) + frag[len(frag.rstrip()):]
        out.append(src[last:a]); out.append(new); last = b
    out.append(src[last:])
    s = ''.join(out)

    # 2) atributos, metadados e links de WhatsApp
    tree = Tree(s)
    out, last = [], 0
    for a, b, tag, attrs in tree.tags:
        raw = new = s[a:b]
        for at in ATTRS:
            v = attrs.get(at)
            if v and re.search(r'[A-Za-zÀ-ÿ]{2}', v):
                t = tr(norm(v))
                if t is not None:
                    new = set_attr(new, at, t)
        if tag == 'meta' and (attrs.get('name') in META or attrs.get('property') in META) and attrs.get('content'):
            t = tr(norm(attrs['content']))
            if t is not None:
                new = set_attr(new, 'content', t)
        if tag == 'a' and attrs.get('href') and wa_parts(attrs['href']):
            base, text = wa_parts(attrs['href'])
            t = tr(text)
            if t is not None:
                new = set_attr(new, 'href', base + urllib.parse.quote(t, safe="!"))
        if tag == 'html':
            new = set_attr(new, 'lang', LANGS[lang][0])
        if tag == 'meta' and attrs.get('property') == 'og:locale':
            new = set_attr(new, 'content', LANGS[lang][1])
        if tag == 'meta' and attrs.get('property') == 'og:url':
            new = set_attr(new, 'content', f'{SITE}/{lang}')
        if tag == 'link' and attrs.get('rel') == 'canonical':
            new = set_attr(new, 'href', f'{SITE}/{lang}')
        if tag == 'a' and attrs.get('hreflang'):          # seletor de idioma
            new = re.sub(r'\s+aria-current="[^"]*"', '', new)
            if attrs['hreflang'] == lang:
                new = new[:-1] + ' aria-current="true">'
        if new != raw:
            out.append(s[last:a]); out.append(new); last = b
    out.append(s[last:])
    s = ''.join(out)
    s = re.sub(r'(<summary[^>]*><span>)[A-Z]{2}(</span>)', lambda m: m.group(1) + lang.upper() + m.group(2), s, count=1)

    # 3) textos escritos pelos scripts e formato de números
    def script(m):
        body = m.group(2)
        for mode, key in SCRIPT:
            t = tr(key)
            if t is None:
                continue
            if mode == 'lit':
                for q in ("'", '"'):
                    body = body.replace(q + key + q, q + t.replace('\\', '\\\\').replace(q, '\\' + q) + q)
            else:
                body = body.replace(key, t.replace("'", '\\u2019'))
        body = body.replace("toLocaleString('pt-BR')", "toLocaleString('%s')" % LANGS[lang][2])
        if lang == 'en':
            body = body.replace(".replace('.',',')", "")
        return m.group(1) + body + m.group(3)

    s = re.sub(r'(<script(?![^>]*\bsrc=)[^>]*>)(.*?)(</script>)', script, s, flags=re.S)
    return s


def check(lang, d, uniq):
    bad = []
    for x in uniq:
        k = x['t']
        if k in d and sorted(re.findall(r'</?\d+/?>', k)) != sorted(re.findall(r'</?\d+/?>', d[k])):
            bad.append(k)
    return bad


def build():
    src = open(SRC, encoding='utf-8').read()
    uniq = collect(src)
    ok = True
    for lang in LANGS:
        path = os.path.join(DIR, lang + '.json')
        d = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
        bad = check(lang, d, uniq)
        missing = set()
        page = translate(src, lang, d, missing)
        open(os.path.join(ROOT, 'public', lang + '.html'), 'w', encoding='utf-8').write(page)
        print(f'{lang}: {len(page)} bytes · sem tradução: {len(missing)} · marcas diferentes: {len(bad)}')
        for k in sorted(missing)[:12]:
            print('   falta:', k[:110])
        for k in bad[:12]:
            print('   marcas:', k[:110])
        ok = ok and not missing and not bad
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    if cmd == 'extract':
        extract()
    else:
        sys.exit(0 if build() else 1)
