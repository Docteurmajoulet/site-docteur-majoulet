#!/usr/bin/env python3
"""Images du sitemap (SEO-IMG-2026-12-06) : chaque <url> déclare les images de contenu de sa page.

Les clichés (fond d'œil, OCT, lampe à fente) sont chargés en loading="lazy" : la déclaration <image:image> aide
Google Images à les associer à leur page sans attendre le rendu. Seul <image:loc> est encore lu par Google
(title, caption, geo_location et license sont abandonnés depuis 2022) : on n'écrit rien d'autre.

Image de contenu = <img> dont le src est sous /img/ et dont l'alt n'est pas vide (les pictogrammes décoratifs,
en alt="", sont exclus). On déclare le src, c'est-à-dire le JPEG de repli servi à tous les navigateurs ; les
variantes AVIF/WebP du <picture> restent découvertes par la page.

    python3 _tests/sitemap_images.py            # contrôle : liste les écarts (code 1 s'il y en a)
    python3 _tests/sitemap_images.py --write    # réécrit les blocs <image:image> (à lancer par tout lot qui ajoute,
                                                # retire ou renomme une image)

Utilisable comme module (check_static.py s'en sert) : diverges(root, xml), sync(xml, root).
"""
import os, re, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://docteurmajoulet.com'
NS = 'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'
URL = re.compile(r'(<url>\s*<loc>\s*' + re.escape(SITE) + r'/([^<\s]*)\s*</loc>)(.*?)(\n?[ \t]*</url>)', re.S)
BLOCK = re.compile(r'\s*<image:image>.*?</image:image>', re.S)
DECLARED = re.compile(r'<image:loc>\s*([^<\s]+)\s*</image:loc>')


class _Imgs(HTMLParser):
    def __init__(self):
        super().__init__(); self.srcs = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        src, alt = a.get('src') or '', (a.get('alt') or '').strip()
        if tag == 'img' and src.startswith('/img/') and alt and src not in self.srcs: self.srcs.append(src)


def page_images(root, slug):
    """URL absolues des images de contenu de la page, dans l'ordre de la page, sans doublon."""
    p = os.path.join(root, (slug or 'index') + '.html')
    if not os.path.exists(p): raise ValueError(f'{slug or "index"}.html : page du sitemap absente du dépôt')
    parser = _Imgs(); parser.feed(open(p, encoding='utf-8').read())
    return [SITE + s for s in parser.srcs]


def diverges(root=ROOT, xml=None):
    """Liste d'écarts (vide si chaque <url> déclare exactement les images de sa page, fichiers présents)."""
    if xml is None:
        p = os.path.join(root, 'sitemap.xml')
        if not os.path.exists(p): return ['sitemap.xml absent']
        xml = open(p, encoding='utf-8').read()
    out, any_img = [], False
    for m in URL.finditer(xml):
        slug, body = m.group(2), m.group(3)
        try: want = page_images(root, slug)
        except ValueError as e: out.append(str(e)); continue
        have = DECLARED.findall(body)
        any_img = any_img or bool(have)
        if have != want:
            miss = [u.replace(SITE, '') for u in want if u not in have]
            extra = [u.replace(SITE, '') for u in have if u not in want]
            detail = '; '.join(x for x in (('manquante(s) : ' + ', '.join(miss)) if miss else '',
                                           ('en trop : ' + ', '.join(extra)) if extra else '') if x) or 'ordre différent de la page'
            out.append(f'sitemap : images de /{slug} ≠ page ({detail})')
        for u in have:
            if u.startswith(SITE + '/') and not os.path.exists(os.path.join(root, u[len(SITE) + 1:])):
                out.append(f'sitemap : image déclarée absente du dépôt {u.replace(SITE, "")}')
    if any_img and NS not in xml: out.append('sitemap : espace de noms image absent de <urlset>')
    return out


def sync(xml, root=ROOT):
    """Le sitemap avec, dans chaque <url>, les blocs <image:image> de sa page (et l'espace de noms si besoin)."""
    def fix(m):
        body = BLOCK.sub('', m.group(3))
        imgs = ''.join(f'\n        <image:image>\n            <image:loc>{u}</image:loc>\n        </image:image>'
                       for u in page_images(root, m.group(2)))
        return m.group(1) + body + imgs + m.group(4)
    new = URL.sub(fix, xml)
    if '<image:image>' in new and NS not in new:
        new = re.sub(r'<urlset\b([^>]*)>', lambda m: f'<urlset{m.group(1)} {NS}>', new, count=1)
    return new


def main():
    p = os.path.join(ROOT, 'sitemap.xml')
    xml = open(p, encoding='utf-8', newline='').read()
    if '--write' in sys.argv[1:]:
        new = sync(xml)
        if new == xml: print('sitemap.xml : images déjà à jour.'); return 0
        tmp = p + '.new'
        with open(tmp, 'w', encoding='utf-8', newline='') as f: f.write(new)
        os.replace(tmp, p)
        print(f'sitemap.xml : {len(DECLARED.findall(new))} image(s) déclarée(s) sur '
              f'{sum(1 for m in URL.finditer(new) if DECLARED.search(m.group(3)))} page(s).'); return 0
    errs = diverges(xml=xml)
    for e in errs: print('  ' + e)
    print('sitemap_images : ' + ('à jour.' if not errs else f'{len(errs)} écart(s) — python3 _tests/sitemap_images.py --write'))
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
