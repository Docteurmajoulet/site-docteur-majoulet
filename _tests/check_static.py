#!/usr/bin/env python3
"""Contrôles statiques du site docteurmajoulet.com — sans dépendance (python3 ≥ 3.8).

    python3 _tests/check_static.py            # depuis la racine du dépôt (_deploy-site)
    python3 _tests/check_static.py --root .   # ou en précisant la racine

Vérifie en quelques secondes ce qui casse silencieusement entre deux lots :
  - inventaire : pages HTML ↔ sitemap.xml (noindex exclus), robots.txt, manifest et favicons ;
  - par page : lang, charset, viewport, title unique, meta description (longueur), canonical = URL
    « propre », un seul H1, hiérarchie des titres sans saut, Open Graph + Twitter, JSON-LD valide (URLs internes existantes),
    images avec alt + width/height, ids uniques, liens internes résolus (fichier ET ancre #id),
    liens externes en target=_blank avec rel=noopener, aucune URL interne en .html ou en http:// ;
  - sécurité : un seul script inline (celui autorisé par la CSP), dont le hash sha256 est bien celui
    déclaré dans _headers ; aucun autre <script> inline ; nav.js et main.css référencés avec le même
    ?v= sur toutes les pages, fichiers présents ;
  - _redirects : cibles internes et rubriques existantes, règles forcées (« ! ») quand le chemin existe ; sitemap : lastmod valides ; security.txt non expiré ;
  - JSON-LD conforme au vocabulaire schema.org (_tests/schemaorg_vocab.json : @type connus, propriétés dans leur domaine,
    énumérations existantes) ;
  - dates : révision affichée = lastReviewed, mise à jour affichée = dateModified (en <time datetime>), dateModified présent et
    postérieur ou égal, lastmod du sitemap = dateModified (TECH16AL) ; nœuds Physician et MedicalClinic avec leur @id ;
  - règles éditoriales du Dr Majoulet : « baisse brutale » jamais seul (toujours « … de la vision »),
    jamais « OPTAM », jamais « 24/7 ».
Sortie : liste des erreurs (code 1) et des avertissements (code 0).
"""
import argparse, base64, datetime, glob, hashlib, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cabinet, images_partage, faq_jsonld, schemaorg_vocab, llms_pages, llms_full   # TECH6H-2026-09-07, TECH9S-2026-09-12, TECH12AA-2026-09-12, TECH15AE-2026-09-14
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote
import xml.etree.ElementTree as ET
from page_dates import check_visible_dates, check_profile_modified, iso_day
import sitemap_images   # SEO-IMG-2026-12-06

DOMAIN = 'https://docteurmajoulet.com'
NOINDEX_OK_OUTSIDE_SITEMAP = True
DESC_MAX = 165
FONT_RANGES = [tuple(int(x, 16) for x in r.split('-')) * (2 if '-' not in r else 1) for r in '0000,000D,0020-007E,00A0-00AC,00AE-00FF,0102,0131,0152-0153,02BB-02BC,02C6,02DA,02DC,0300-0301,0303-0304,0308-0309,0323,0329,2009,200B,2013-2014,2018-201A,201C-201E,2022,2026,2030,2032-2033,2039-203A,2044,2082,20AC,2122,2191-2193,2212,2215,2248,2264-2265'.split(',')]   # TECH7L-2026-09-07 : points de code du sous-ensemble Montserrat (238 glyphes)


class Page:
    """Extraction légère (regex + HTMLParser) d'une page."""
    def __init__(self, path):
        self.path = path; self.name = os.path.basename(path); self.slug = self.name[:-5]
        with open(path, encoding='utf-8') as source:
            self.txt = source.read()
        self.ids, self.tags, self.headings, self.links, self.imgs, self.scripts = set(), [], [], [], [], []
        self.dup_ids = set()
        p = _Parser(self); p.feed(self.txt)

    def pretty_url(self):
        return DOMAIN + '/' if self.slug == 'index' else f'{DOMAIN}/{self.slug}'

    def meta(self, attr, value):
        m = re.search(r'<meta\s+[^>]*?' + attr + r'="' + re.escape(value) + r'"[^>]*?content="([^"]*)"', self.txt)
        if not m:
            m = re.search(r'<meta\s+[^>]*?content="([^"]*)"[^>]*?' + attr + r'="' + re.escape(value) + r'"', self.txt)
        return html.unescape(m.group(1)) if m else None


class _Parser(HTMLParser):
    def __init__(self, page):
        super().__init__(); self.pg = page; self._script = None; self._heading = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs); pg = self.pg
        if 'id' in a:
            if a['id'] in pg.ids: pg.dup_ids.add(a['id'])
            pg.ids.add(a['id'])
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self._heading = tag; pg.headings.append([tag, ''])
        if tag == 'a' and 'href' in a: pg.links.append(a)
        if tag == 'img': pg.imgs.append(a)
        if tag == 'script':
            self._script = {'attrs': a, 'text': ''}
        if tag == 'link' and a.get('rel') == 'stylesheet': pg.tags.append(('stylesheet', a.get('href', '')))
    def handle_endtag(self, tag):
        if tag == 'script' and self._script is not None:
            self.pg.scripts.append(self._script); self._script = None
        if tag == self._heading: self._heading = None
    def handle_data(self, data):
        if self._script is not None: self._script['text'] += data
        if self._heading and self.pg.headings: self.pg.headings[-1][1] += data


def text_only(t):
    t = re.sub(r'<script[^>]*>.*?</script>', ' ', t, flags=re.S)
    t = re.sub(r'<!--.*?-->', ' ', t, flags=re.S)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', html.unescape(t))


def check_redirects(root, pages):
    """Contrôle les destinations et les rubriques sans tronquer les fragments d’URL."""
    errs = []
    E = lambda message: errs.append(message)
    exists = lambda rel: os.path.exists(os.path.join(root, rel.lstrip('/')))
    # ---- redirections
    redirects = {}
    if exists('_redirects'):
        with open(os.path.join(root, '_redirects'), encoding='utf-8') as source:
            lines = source.readlines()
        for line in lines:
            # Le # d’une destination désigne une rubrique ; seul le début de ligne marque un commentaire.
            line = line.strip()
            if not line or line.startswith('#'): continue
            parts = line.split()
            if len(parts) >= 2:
                redirects.setdefault(parts[0], (parts[1], parts[2] if len(parts) > 2 else '301'))
            if len(parts) >= 2 and parts[1].startswith('/'):
                destination = urlsplit(parts[1])
                target = unquote(destination.path)
                if target != '/' and not (exists(target) or exists(target + '.html') or exists(target.rstrip('/') + '/index.html')):
                    E(f'_redirects : cible inexistante {parts[1]}')
                elif destination.fragment:
                    name = target.lstrip('/') or 'index.html'
                    candidates = (name, name + '.html', name.rstrip('/') + '/index.html')
                    page = next((pages[n] for n in candidates if n in pages), None)
                    if page is not None and unquote(destination.fragment) not in page.ids:
                        E(f'_redirects : rubrique inexistante {parts[1]} (depuis {parts[0]})')
            if len(parts) >= 2 and parts[0].startswith('/'):
                # Netlify sert un fichier existant AVANT d'appliquer une règle non forcée : une règle qui vise un
                # chemin présent dans le dépôt (/_tests/*, /x.html → /x) doit porter un « ! » sur le statut.
                status = parts[2] if len(parts) > 2 else '301'
                base = parts[0].split('*')[0].rstrip('/')
                if base and (exists(base) or exists(base + '/index.html')) and not status.endswith('!'):
                    E(f'_redirects : « {parts[0]} » vise un chemin présent dans le dépôt — Netlify servira le fichier et ignorera la règle (mettre {status}!)')

    # Chaque fichier patient mène directement à son adresse canonique, même s’il existe sur disque.
    # La page d’erreur doit rester disponible telle quelle pour Netlify.
    for name, page in pages.items():
        if name == '404.html': continue
        target = page.pretty_url()[len(DOMAIN):]
        if redirects.get('/' + name) not in ((target, '301!'), (target, '308!')):
            E(f'_redirects : /{name} doit rediriger directement vers {target} (301! ou 308!)')

    return errs


def check(root):
    errs, warns = [], []
    E = lambda s: errs.append(s); W = lambda s: warns.append(s)
    pages = {os.path.basename(p): Page(p) for p in sorted(glob.glob(os.path.join(root, '*.html')))}
    # TECH69AK-2026-11-01 : carte des liens Doctolib (fiche → catégories), cohérente avec les pages et les catégories relevées
    _rdv = json.load(open(os.path.join(root, '_tests', 'doctolib_motifs.json'), encoding='utf-8'))
    for _s, _ids in _rdv['pages'].items():
        if _s + '.html' not in pages: E(f'_tests/doctolib_motifs.json : fiche inconnue « {_s} » (TECH69AK)')
        if not _ids or any(str(_i) not in _rdv['categories'] for _i in _ids): E(f'_tests/doctolib_motifs.json : catégorie inconnue pour « {_s} » (TECH69AK)')
    for _s in _rdv['sans_motif']:
        if _s + '.html' not in pages: E(f'_tests/doctolib_motifs.json : fiche « sans_motif » inconnue « {_s} » (TECH69AK)')
    if not pages: return ['aucune page HTML dans ' + root], []
    exists = lambda rel: os.path.exists(os.path.join(root, rel.lstrip('/')))

    # ---- fichiers de découverte
    sitemap = open(os.path.join(root, 'sitemap.xml'), encoding='utf-8').read() if exists('sitemap.xml') else ''
    if not sitemap: E('sitemap.xml absent')
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', sitemap)
    robots = open(os.path.join(root, 'robots.txt'), encoding='utf-8').read() if exists('robots.txt') else ''
    if 'Sitemap: ' + DOMAIN + '/sitemap.xml' not in robots: E('robots.txt : ligne Sitemap absente ou incorrecte')
    today = datetime.date.today().isoformat()
    for m in re.finditer(r'<lastmod>([^<]+)</lastmod>', sitemap):
        d = m.group(1).strip()
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d) or d > today: E(f'sitemap : lastmod invalide ou futur « {d} »')
    # SEO-IMG-2026-12-06 : chaque <url> déclare les images de contenu (alt non vide, sous /img/) de sa page
    if sitemap:
        for _e in sitemap_images.diverges(root, sitemap): E(_e + ' (python3 _tests/sitemap_images.py --write)')
    if exists('site.webmanifest'):
        try:
            man = json.load(open(os.path.join(root, 'site.webmanifest'), encoding='utf-8'))
            for ic in man.get('icons', []):
                if not exists(ic['src']): E(f"site.webmanifest : icône absente {ic['src']}")
        except Exception as e: E(f'site.webmanifest illisible : {e}')
    else: W('site.webmanifest absent')

    # ---- security.txt (RFC 9116) : présent et non expiré
    if exists('.well-known/security.txt'):
        st = open(os.path.join(root, '.well-known/security.txt'), encoding='utf-8').read()
        m = re.search(r'^Expires:\s*(\d{4}-\d{2}-\d{2})', st, re.M)
        if not m: E('security.txt : champ Expires absent')
        else:
            exp = datetime.date.fromisoformat(m.group(1)); days = (exp - datetime.date.today()).days
            if days < 0: E(f'security.txt : expiré depuis le {m.group(1)}')
            elif days < 30: W(f'security.txt : expire dans {days} jours ({m.group(1)}) — repousser la date')
        if 'Contact:' not in st: E('security.txt : champ Contact absent')
    else: W('.well-known/security.txt absent')

    # ---- en-têtes / CSP
    headers = open(os.path.join(root, '_headers'), encoding='utf-8').read() if exists('_headers') else ''
    csp = re.search(r'^\s*Content-Security-Policy:\s*(.+)$', headers, re.M)
    csp_hashes = set(re.findall(r"'(sha256-[A-Za-z0-9+/=]+)'", csp.group(1))) if csp else set()
    if not csp: E('_headers : Content-Security-Policy absente')
    # ---- TECH19AR-2026-09-15 : Trusted Types imposés par la CSP (require-trusted-types-for 'script' + trusted-types 'none') ;
    # nav.js ne doit confier aucune chaîne à un puits d'exécution (sinon TypeError en production sous cette directive)
    if csp:
        for _d in ("require-trusted-types-for 'script'", "trusted-types 'none'"):
            if _d not in csp.group(1): E(f'_headers : directive CSP « {_d} » absente (Trusted Types non imposés)')
    if exists('nav.js'):
        _js = re.sub(r'/\*.*?\*/|(?<![:\w])//[^\n]*', '', open(os.path.join(root, 'nav.js'), encoding='utf-8').read(), flags=re.S)
        for _sink in (r'\.innerHTML\s*[+]?=', r'\.outerHTML\s*[+]?=', r'\.insertAdjacentHTML\s*\(', r'\.srcdoc\s*=', r'\beval\s*\(', r'\bnew\s+Function\s*\(',
                      r'document\.write(ln)?\s*\(', r'\.setAttribute\s*\(\s*[\'"](srcdoc|onclick|onload)', r'setTimeout\s*\(\s*[\'"]', r'setInterval\s*\(\s*[\'"]'):
            if re.search(_sink, _js): E(f'nav.js : puits d\'exécution « {_sink} » incompatible avec require-trusted-types-for (TypeError en production)')

    # ---- TECH17AN-2026-09-15 : /favicon.ico présent (ICO, au moins 16 et 32 px) ; Permissions-Policy refuse browsing-topics ;
    # le PDF de la grille d'Amsler déclare sa page canonique (Link) et cette page existe ; cache de l'icône déclaré
    if not exists('favicon.ico'): E("favicon.ico absent (répondait 404 : demandé à l'aveugle par des outils et vieux navigateurs)")
    else:
        _ico = open(os.path.join(root, 'favicon.ico'), 'rb').read()
        _n = int.from_bytes(_ico[4:6], 'little') if _ico[:4] == b'\x00\x00\x01\x00' else 0
        _sizes = {(_ico[6 + 16 * i] or 256, _ico[7 + 16 * i] or 256) for i in range(_n)} if len(_ico) >= 6 + 16 * _n else set()
        if not {(16, 16), (32, 32)} <= _sizes: E(f'favicon.ico : attendu un ICO contenant 16 et 32 px, trouvé {sorted(_sizes)}')

    # ---- TECH69AN-2026-11-16 : icône du site = visage du portrait de l'accueil (choix du 16/11, option A), à la place du
    # monogramme « DM ». Google affiche l'icône à côté du nom du site ; il la lit sur l'accueil et recommande plus de 48 px.
    # Chaque page déclare les mêmes icônes, chaque fichier existe et a la taille annoncée ; plus de favicon.svg (le « DM »).
    # Les PNG sont servis « immutable » un an : changer d'image impose de changer de nom de fichier.
    _icones = [l.strip() for l in re.findall(r'^[ \t]*<link rel="(?:icon|apple-touch-icon)"[^>]*>$', open(os.path.join(root, 'index.html'), encoding='utf-8').read(), re.M)]
    _attendu = ['<link rel="icon" type="image/png" sizes="96x96" href="/favicon-portrait-96.png">',
                '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-portrait-32.png">',
                '<link rel="icon" type="image/png" sizes="16x16" href="/favicon-portrait-16.png">',
                '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon-portrait.png">']
    if _icones != _attendu: E(f'index.html : icônes déclarées inattendues {_icones} — TECH69AN')
    for _p in pages:
        _h = open(os.path.join(root, _p), encoding='utf-8').read()
        if [l.strip() for l in re.findall(r'^[ \t]*<link rel="(?:icon|apple-touch-icon)"[^>]*>$', _h, re.M)] != _attendu:
            E(f'{_p} : icônes différentes de celles de l’accueil — TECH69AN')
        if 'favicon.svg' in _h: E(f'{_p} : référence à favicon.svg (ancien monogramme « DM ») — TECH69AN')
    for _l in _attendu + ['href="/apple-touch-icon.png" sizes="180x180"', 'href="/android-chrome-portrait-192.png" sizes="192x192"', 'href="/android-chrome-portrait-512.png" sizes="512x512"']:
        _f = re.search(r'href="(/[^"]+)"', _l).group(1); _t = int(re.search(r'sizes="(\d+)x', _l).group(1))
        if not exists(_f): E(f'icône absente : {_f} — TECH69AN'); continue
        _b = open(os.path.join(root, _f.lstrip('/')), 'rb').read(32)
        if _b[:8] != b'\x89PNG\r\n\x1a\n' or (int.from_bytes(_b[16:20], 'big'), int.from_bytes(_b[20:24], 'big')) != (_t, _t):
            E(f'{_f} : attendu un PNG de {_t} × {_t} px — TECH69AN')
    if exists('favicon.svg'): E('favicon.svg (monogramme « DM ») encore présent — TECH69AN')
    _pp = re.search(r'^\s*Permissions-Policy:\s*(.+)$', headers, re.M)
    if not _pp or 'browsing-topics=()' not in _pp.group(1): E('_headers : Permissions-Policy sans browsing-topics=() (API Topics de Chrome non refusée)')
    if not re.search(r'^/favicon\.ico\n  Cache-Control: public, max-age=\d+\n', headers, re.M): E('_headers : bloc /favicon.ico (Cache-Control) absent')
    _lk = re.search(r'^/grille-amsler\.pdf\n  Link: <https://docteurmajoulet\.com/([a-z0-9-]+)>; rel="canonical"\n', headers, re.M)
    if not _lk: E('_headers : bloc /grille-amsler.pdf (Link rel=canonical vers sa page) absent')
    elif not exists(_lk.group(1) + '.html'): E(f'_headers : /grille-amsler.pdf canonique vers une page inexistante /{_lk.group(1)}')

    errs.extend(check_redirects(root, pages))

    css_versions, js_versions, inline_hashes = {}, {}, {}
    slugs = {p.slug for p in pages.values()}
    for name, pg in pages.items():
        t = pg.txt; is404 = name == '404.html'
        noindex = 'noindex' in (pg.meta('name', 'robots') or '')
        # --- squelette
        # TECH69Y-2026-10-28 : /en est la seule page en anglais (lang="en", chrome commun en lang="fr")
        if name == 'en.html':
            if '<html lang="en">' not in t: E(f'{name} : <html lang="en"> absent (TECH69Y)')
        elif '<html lang="fr">' not in t: E(f'{name} : <html lang="fr"> absent')
        if '<meta charset="UTF-8">' not in t and '<meta charset="utf-8">' not in t: E(f'{name} : charset absent')
        if 'name="viewport"' not in t: E(f'{name} : viewport absent')
        titles = re.findall(r'<title>(.*?)</title>', t, re.S)
        if len(titles) != 1: E(f'{name} : {len(titles)} <title>')
        else:
            # ---- TECH69BC-2026-12-12 : un seul modèle de titre, « Sujet | Dr Alexandre Majoulet[, précision] » (une homonyme médecin est très
            # visible à Paris : le prénom est toujours là), 70 caractères au plus ; le titre de partage est le même.
            _ti = html.unescape(titles[0])
            # quatre titres gardent les mots validés et cherchés par les patients (sigle et nom complet) : Google les affiche en entier, seul le nom est coupé
            _max = 78 if name in ('occlusion-artere-centrale-retine.html', 'decollement-posterieur-vitre.html', 'luxation-cristallin-implant.html', 'flashs-phosphenes-myodesopsies.html') else 70
            if len(_ti) > _max: E(f'{name} : title de {len(_ti)} caractères (> {_max}) — TECH69BC')
            if _ti.count(' | ') != 1 or ' — ' in _ti or ' - ' in _ti or 'Dr Alexandre Majoulet' not in _ti: E(f'{name} : title « {_ti} » hors du modèle « Sujet | Dr Alexandre Majoulet » — TECH69BC')
            for _k, _p in (('property', 'og:title'), ('name', 'twitter:title')):
                if pg.meta(_k, _p) is not None and html.unescape(pg.meta(_k, _p)) != _ti: E(f'{name} : {_p} différent du title — TECH69BC')
        desc = pg.meta('name', 'description')
        if not desc: E(f'{name} : meta description absente')
        elif len(desc) > DESC_MAX: W(f'{name} : meta description de {len(desc)} caractères (> {DESC_MAX})')
        canon = re.findall(r'<link rel="canonical" href="([^"]+)"', t)
        if not is404:
            if len(canon) != 1: E(f'{name} : {len(canon)} canonical')
            elif canon[0] != pg.pretty_url(): E(f'{name} : canonical « {canon[0]} » ≠ {pg.pretty_url()}')
        # --- titres
        h1 = [h for h in pg.headings if h[0] == 'h1']
        if len(h1) != 1: E(f'{name} : {len(h1)} <h1>')
        prev = 0
        for tag, _ in pg.headings:
            lvl = int(tag[1])
            if prev and lvl > prev + 1: E(f'{name} : saut de niveau de titre h{prev} → h{lvl}'); break
            prev = lvl
        # --- indexation
        in_sitemap = pg.pretty_url() in locs
        if noindex and in_sitemap: E(f'{name} : noindex mais présent dans le sitemap')
        if not noindex and not in_sitemap: E(f'{name} : indexable mais absent du sitemap')
        # --- réseaux sociaux
        if not noindex:
            for prop in ('og:title', 'og:description', 'og:image', 'og:url', 'og:type'):
                if pg.meta('property', prop) is None: E(f'{name} : {prop} absent')
            ogu = pg.meta('property', 'og:url')
            if ogu and ogu != pg.pretty_url(): E(f'{name} : og:url « {ogu} » ≠ canonical')
            ogi = pg.meta('property', 'og:image')
            if ogi and ogi.startswith(DOMAIN) and not exists(ogi[len(DOMAIN):]): E(f'{name} : og:image introuvable {ogi}')
            if pg.meta('name', 'twitter:card') is None: E(f'{name} : twitter:card absent')
        # --- JSON-LD (valide, typé, URLs internes existantes)
        for s in pg.scripts:
            if s['attrs'].get('type') == 'application/ld+json':
                try:
                    d = json.loads(s['text'])
                    if '@type' not in json.dumps(d): E(f'{name} : JSON-LD sans @type')
                except Exception as e: E(f'{name} : JSON-LD invalide ({str(e)[:60]})'); continue
                for u in set(re.findall(r'"' + re.escape(DOMAIN) + r'/([^"#?]*)"', s['text'])):
                    if u and not (exists(u) or exists(u + '.html') or exists(u.rstrip('/') + '/index.html')):
                        E(f'{name} : JSON-LD → URL interne inexistante /{u}')
        # --- scripts et CSP
        for s in pg.scripts:
            a = s['attrs']
            if a.get('type') == 'application/ld+json': continue
            if 'src' in a:
                src = a['src'].split('?')[0]
                if not exists(src): E(f"{name} : script introuvable {a['src']}")
                if src.endswith('nav.js'): js_versions.setdefault(a['src'], []).append(name)
                continue
            h = 'sha256-' + base64.b64encode(hashlib.sha256(s['text'].encode('utf-8')).digest()).decode()
            inline_hashes.setdefault(h, []).append(name)
            if h not in csp_hashes: E(f'{name} : script inline non autorisé par la CSP (hash {h[:20]}…)')
        # --- feuilles de style
        for kind, href in pg.tags:
            if not exists(href.split('?')[0]): E(f'{name} : feuille de style introuvable {href}')
            if href.split('?')[0] == '/main.css': css_versions.setdefault(href, []).append(name)
        # --- images
        for im in pg.imgs:
            if 'alt' not in im: E(f"{name} : <img> sans alt ({im.get('src', '')[:50]})")
            if 'width' not in im or 'height' not in im: E(f"{name} : <img> sans width/height ({im.get('src', '')[:50]})")
            src = im.get('src', '')
            if src.startswith('/') or not re.match(r'^(https?:|data:)', src):
                if not exists(src if src.startswith('/') else '/' + src): E(f'{name} : image introuvable {src}')
        # --- ids
        for i in sorted(pg.dup_ids): E(f'{name} : id dupliqué « {i} »')
        # --- TECH19AS-2026-09-15 : (a) toute <section> porte un titre (h1-h6) ou un nom (aria-label / aria-labelledby) — sinon c'est
        #     un <div> (validateur W3C « Section lacks heading ») ; (b) tout <svg> en ligne est décoratif (aria-hidden="true") ou nommé (role)
        _stack = []
        for _m in re.finditer(r'<(/?)section\b([^>]*)>', t):
            if not _m.group(1): _stack.append((_m.group(2), _m.end()))
            elif _stack:
                _attrs, _start = _stack.pop()
                if not re.search(r'<h[1-6]\b', t[_start:_m.start()]) and not re.search(r'aria-label(ledby)?=', _attrs):
                    E(f'{name} : <section{_attrs[:40]}> sans titre ni aria-label (utiliser un <div>)')
        for _m in re.finditer(r'<svg\b[^>]*>', t):
            if 'aria-hidden="true"' not in _m.group(0) and 'role="' not in _m.group(0):
                E(f'{name} : <svg> sans aria-hidden="true" ni role ({_m.group(0)[:60]}…)')
        # --- liens
        for a in pg.links:
            href = a['href'].strip()
            if href.startswith('#'):
                if href != '#' and href[1:] not in pg.ids: E(f'{name} : ancre {href} introuvable dans la page')
                continue
            if href.startswith('mailto:') or href.startswith('tel:') or href.startswith('javascript:'): continue
            if href.startswith('http://' + DOMAIN[8:]) or href.startswith('http://www.' + DOMAIN[8:]): E(f'{name} : lien interne en http:// {href}')
            if href.startswith(DOMAIN): href = href[len(DOMAIN):] or '/'
            if href.startswith('http'):
                if a.get('target') == '_blank' and 'noopener' not in (a.get('rel') or ''): W(f'{name} : lien _blank sans rel=noopener ({href[:50]})')
                continue
            path, _, frag = href.partition('#')
            path = path.split('?')[0]
            if path.endswith('.html') and path != '/404.html': E(f'{name} : lien interne en .html {path} (URL propre attendue)')
            target_slug = pg.slug if path in ('', ) else ('index' if path == '/' else path.lstrip('/').replace('.html', ''))
            if path and target_slug not in slugs:
                if not (exists(path) or exists(path.rstrip('/') + '/index.html')): E(f'{name} : lien interne cassé {href}')
                continue
            if frag and target_slug in slugs:
                tp = pages[target_slug + '.html']
                if frag not in tp.ids: E(f'{name} : ancre #{frag} introuvable sur /{"" if target_slug == "index" else target_slug}')
        # --- dates et entités (TECH4B-2026-09-06) : la date de révision affichée aux patients, le JSON-LD et le sitemap
        #     racontent la même histoire ; les nœuds Physician / MedicalClinic portent leur @id (une seule entité pour Google)
        lds = []
        for s in pg.scripts:
            if s['attrs'].get('type') == 'application/ld+json':
                try: lds.append(json.loads(s['text']))
                except Exception: pass
        def _walk(d, out):
            if isinstance(d, dict):
                out.append(d)
                for v in d.values(): _walk(v, out)
            elif isinstance(d, list):
                for v in d: _walk(v, out)
        nodes = []
        for d in lds: _walk(d, nodes)
        for err in schemaorg_vocab.check(nodes): E(f'{name} : JSON-LD — {err}')   # TECH9S-2026-09-12 : vocabulaire schema.org (types, propriétés, énumérations)
        for nd in nodes:
            _ty = nd.get('@type'); _ty = _ty if isinstance(_ty, list) else [_ty]
            if 'Physician' in _ty and nd.get('@id') != DOMAIN + '/#physician': E(f'{name} : nœud Physician sans @id {DOMAIN}/#physician')
            if nd.get('@type') == 'MedicalClinic' and nd.get('@id') != DOMAIN + '/#cabinet': E(f'{name} : nœud MedicalClinic sans @id {DOMAIN}/#cabinet')
            for err in check_profile_modified(nd): E(f'{name} : {err}')
        pages_nodes = [nd for nd in nodes if any(isinstance(ty, str) and ty.endswith('Page')
                       for ty in (nd.get('@type') if isinstance(nd.get('@type'), list) else [nd.get('@type')]))
                       and ('lastReviewed' in nd or 'dateModified' in nd)]
        for nd in pages_nodes:
            lr, dm = nd.get('lastReviewed'), nd.get('dateModified')
            if lr and not dm: E(f'{name} : JSON-LD lastReviewed sans dateModified')
            try:
                dm_day = iso_day(dm) if dm else None
                lr_day = iso_day(lr) if lr else None
            except ValueError:
                E(f'{name} : dateModified ou lastReviewed invalide')
                continue
            if lr_day and dm_day and dm_day < lr_day: E(f'{name} : dateModified {dm} antérieur à lastReviewed {lr}')
            for err in check_visible_dates(t, nd): E(f'{name} : {err}')
            lm = re.search(r'<loc>\s*' + re.escape(pg.pretty_url()) + r'\s*</loc>\s*<lastmod>([^<]+)</lastmod>', sitemap)
            # TECH16AL-2026-09-14 : lastmod = dateModified (une seule date par page ; « postérieur ou égal » depuis le tour 4 laissait
            # 31 pages avec une date de sitemap sans rapport avec la date affichée)
            # Les ProfilePage portent aussi l'heure ; le sitemap et le texte conservent le même jour.
            if dm_day and lm and lm.group(1).strip() != dm_day: E(f'{name} : lastmod du sitemap {lm.group(1).strip()} ≠ dateModified {dm} (python3 _tests/sitemap_dates.py --write)')
        # --- règles éditoriales
        body = text_only(t)
        for m in re.finditer(r'baisse brutale', body, re.I):
            suite = body[m.end():m.end() + 80]
            suite = re.split(r'[.;!?]', suite)[0]          # même phrase seulement
            # TECH68B-2026-10-24 : « de la vision » exigé (le simple mot « vision » laissait passer « baisse brutale de vision », /urgences, 20/09)
            if not re.search(r'\bde la vision\b', suite, re.I):
                ctx = body[max(0, m.start() - 30):m.end() + 40]
                E(f'{name} : « baisse brutale » sans « … de la vision » dans la phrase → …{ctx}…')
        # TECH69V-2026-10-27 : les tournures inversées échappaient à la garde ci-dessus (« baisse visuelle brutale »,
        # « baisse de vision brutale », « baisse visuelle centrale brutale » : 4 fiches le 27/10). Formulation imposée.
        for m in re.finditer(r'\bbaisses? (?:de (?:la )?vision|visuelles?)(?: centrales?)? brutales?\b', body, re.I):
            E(f'{name} : « {m.group(0)} » → « baisse brutale de la vision » (formulation imposée, TECH69V)')
        # TECH69V (suite, 22/11) : même règle dans le titre et les descriptions, que Google et les réseaux affichent
        # (« BAV (baisse d'acuité visuelle) brutale » avait échappé à la garde, qui ne lisait que le corps de la page).
        _meta69v = ' '.join(html.unescape(x) for x in re.findall(r'<title>(.*?)</title>|<meta (?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)" content="([^"]*)"', t) for x in x if x)
        for m in re.finditer(r'\bbaisses? (?:de (?:la )?vision|visuelles?|d.acuité visuelle)(?: centrales?)? brutales?\b|\bbaisse brutale(?! de la vision)', _meta69v, re.I):
            E(f'{name} : « {m.group(0)} » dans le titre ou une description → « baisse brutale de la vision » (TECH69V)')
        if re.search(r'\bOPTAM\b', body): E(f'{name} : mention de l’OPTAM (interdite sur le site)')
        # TECH69AJ-2026-10-29 : horaires du cabinet, du lundi au jeudi 9 h-20 h, vendredi et samedi 9 h-18 h (rappel du Dr Majoulet,
        # 29/10). L’ancienne forme abrégée était restée dans le menu mobile, les encadrés d’urgence et /urgences après la correction de midi.
        if re.search(r'\blun, mer, jeu\b|\bmar, ven, sam\b', t):
            E(f'{name} : anciens horaires du cabinet (« lun, mer, jeu … mar, ven, sam ») → du lundi au jeudi 9 h-20 h, vendredi et samedi 9 h-18 h (TECH69AJ)')
        # TECH69AK-2026-11-01 : rendez-vous au bon motif (maquette du 01/11, carte à valider). Chaque lien Doctolib de la page suit
        # _tests/doctolib_motifs.json : honoraires → profil ; menu et en-tête → début de la prise de rendez-vous ; guide de /contact
        # (data-rdv-guide) → une catégorie connue ; fiches « sans_motif » ou hors carte → début ; « Créneau urgence » → motif
        # « Urgence » ; autres boutons → les catégories de la fiche. Relecture du 01/11 : l'ancienne garde laissait passer une
        # catégorie fausse mais connue, ou deux boutons différents sur une même fiche.
        _slug, _deb = name[:-5], _rdv['debut'].replace('&', '&amp;')
        for _m in re.finditer(r'(<a [^>]*href="' + re.escape(_rdv['profil']) + r'(?:/booking\?[^"]*)?"[^>]*>)(.*?)</a>', t, re.S):
            _a, _txt = _m.group(1), _m.group(2)
            _h = re.search(r'href="([^"]*)"', _a).group(1)
            _lib = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', _txt))).strip()[:40]
            if 'data-rdv-guide' in _a:
                _c = re.fullmatch(re.escape(_deb) + r'&amp;visit_motive_category_ids%5B%5D=(\d+)', _h)
                if not _c or _c.group(1) not in _rdv['categories']: E(f'{name} : lien « {_lib} » du guide hors des catégories Doctolib connues (TECH69AK)')
                continue
            if re.search(r'honoraires|fiche Doctolib', _txt + t[max(0, _m.start() - 200):_m.start()]): _att = _rdv['profil']
            elif re.search(r'class="[^"]*\b(?:drawer-rdv|nav-cta)\b', _a): _att = _deb
            elif _slug in _rdv['sans_motif'] or _slug not in _rdv['pages']: _att = _deb
            elif 'Créneau urgence' in _txt: _att = _deb + f"&amp;vmids%5B%5D={_rdv['motif_urgence']}"
            else: _att = _deb + ''.join(f'&amp;visit_motive_category_ids%5B%5D={i}' for i in _rdv['pages'][_slug])
            if _h != _att: E(f'{name} : lien Doctolib « {_lib} » → « …{_h[len(_rdv["profil"]):][-70:]} », attendu « …{_att[len(_rdv["profil"]):][-70:]} » (carte _tests/doctolib_motifs.json, TECH69AK)')
        # TECH69AO-2026-11-21 : encadrés d’alerte à deux niveaux (décision du Dr Majoulet du 21/11). « Appeler le cabinet » seul en tête,
        # avant « voile noir → le jour même » ; le bouton Doctolib « Créneau urgence » (motif Urgence, premier créneau en ligne souvent
        # à plusieurs jours) suit le dernier niveau, « sous 24 à 48 h », jamais avant le niveau du jour même.
        for _bx in re.finditer(r'<div class="alert-urgence alert-urgence--niveaux"[^>]*>(.*?)</div>', t, re.S):
            _b = _bx.group(1)
            _n1, _nz = _b.find('class="alert-niveau"'), _b.rfind('class="alert-niveau"')
            _tel, _rv = _b.find('btn-alert-tel'), _b.find('btn-alert-rdv')
            if _n1 == -1: continue
            if _tel == -1 or _tel > _n1: E(f'{name} : encadré d’alerte à niveaux sans « Appeler le cabinet » en tête (TECH69AO)')
            if _rv != -1 and _rv < _nz: E(f'{name} : bouton Doctolib de l’encadré d’alerte placé avant le niveau « sous 24 à 48 h » — il le suit (TECH69AO)')
        if re.search(r'\b24\s*/\s*7\b', body): E(f'{name} : « 24/7 » (le cabinet n’est pas ouvert 24/7)')
        # TECH6H-2026-09-07 : la FAQ structurée (JSON-LD FAQPage) est exactement la FAQ visible (.qr-block, questions en <h3>)
        for err in faq_jsonld.diverges(t): E(f'{name} : FAQ structurée ≠ FAQ visible — {err} (python3 _tests/faq_jsonld.py --write)')
        for m in re.finditer(r'"(preparation|howPerformed|followup)":', t):
            E(f'{name} : JSON-LD MedicalProcedure.{m.group(1)} — texte médical invisible et non relu (à retirer)'); break
        # TECH6J-2026-09-07 : micro-typographie — ordinaux en exposant (1<sup>er</sup>, 2<sup>e</sup>), micro « µ » (U+00B5), « ISO 7 »
        texts = ' '.join(x for x in re.split(r'(<script.*?</script>|<[^>]+>)', body, flags=re.S) if not x.startswith('<'))
        mo = re.search(r'\b\d+(?:er|ère|ème|eme|nde?|re)\b|\bParis(?:\u00a0| )\(?\d{1,2}e\b', texts)
        if mo: E(f'{name} : ordinal sans exposant « {mo.group(0)} » (écrire 1<sup>er</sup>, 2<sup>e</sup>)')
        if '\u03bc' in texts: E(f'{name} : « μ » grec (U+03BC) au lieu du micro « µ » (U+00B5)')
        if re.search(r'\bISO\d', texts): E(f'{name} : « ISO » collé à son chiffre (écrire ISO\u00a07)')
        # TECH7L-2026-09-07 : tout caractère visible existe dans le sous-ensemble Montserrat (sinon police de secours du système)
        for ch in set(texts):
            cp = ord(ch)
            if cp > 32 and not any(lo <= cp <= hi for lo, hi in FONT_RANGES):
                E(f'{name} : caractère « {ch} » (U+{cp:04X}) absent de la police du site — texte, pictogramme SVG ou glyphe à ajouter au sous-ensemble'); break
        # TECH5G-2026-09-06 : un texte français marqué lang="en" (ponctuation française « \u00a0: », mots « de la », « des »…)
        for m in re.finditer(r'<(?!html\b)(\w+)[^>]*\slang="en"[^>]*>(.*?)</\1>', t, re.S):   # TECH69Y : <html lang="en"> de /en exclu
            frag = re.sub(r'<[^>]+>', '', html.unescape(m.group(2)))
            if re.search(r'\u00a0[:;?!]|\b(de la|des|les|une|revue|étude)\b', frag):
                E(f'{name} : texte français marqué lang="en" → {frag.strip()[:70]}')
    # ---- TECH7M-2026-09-07 : chrome commun identique sur toutes les pages (bandeau, en-tête, lien d'évitement ; barre fixe
    # présente sauf pages légales) et fil d'Ariane visible = BreadcrumbList
    def _block(t, start, end):
        m = re.search(start, t)
        if not m: return None
        e = re.search(end, t[m.start():])
        # TECH69Y-2026-10-28 : lang="fr" posé sur le chrome de /en seulement ; pied de page sans sa date (accueil)
        return re.sub(r'<p class="footer-meta">.*?</p> ?', '', re.sub(r'\s+', ' ', t[m.start():m.start() + e.end()])).replace(' aria-current="page"', '').replace(' aria-current="true"', '').replace(' lang="fr"', '') if e else None   # TECH18AP-2026-09-15 : le bouton de la rubrique courante porte aria-current="true"
    chrome = {}
    for name, pg in pages.items():
        t = pg.txt
        for key, start, end in (('lien d’évitement', r'<a[^>]*class="skip-link"', r'</a>'), ('bandeau', r'<div class="topbar[^"]*"', r'</div>\s*</div>'),
                                ('en-tête', r'<header class="site-header"', r'</header>'), ('barre fixe', r'<nav class="sticky-rdv"', r'</nav>'),
                                ('pied de page', r'<footer class="site-footer"', r'</footer>')):   # TECH69Y : pied de page identique (le lien « In English » oublié sur /confidentialite le 28/10)
            b = _block(t, start, end)
            if b is None:
                if key == 'barre fixe' and name in ('confidentialite.html', 'mentions-legales.html'): continue
                E(f'{name} : {key} absent'); continue
            # TECH69D-2026-10-25 : sur /urgences, « Urgences 24h/24 » remplace le rendez-vous (décision C5) — barre vérifiée à part
            if key == 'barre fixe' and name == 'urgences-ophtalmologiques.html':
                if 'href="tel:+33184191166"' not in b or 'class="sticky-urgences" href="#ou-consulter-en-urgence-en-ile-de-france"' not in b:
                    E(f'{name} : barre fixe des urgences incomplète (téléphone du cabinet + « Urgences 24h/24 ») — TECH69D')
                continue
            # TECH69AK-2026-11-01 : le bouton Doctolib de la barre fixe mène à la catégorie de la fiche — seule différence admise
            if key == 'barre fixe': b = re.sub(r'&amp;visit_motive_category_ids%5B%5D=\d+', '', b)
            chrome.setdefault(key, {}).setdefault(b, []).append(name)
        bc = re.search(r'<nav class="breadcrumb-mini"[^>]*>(.*?)</nav>', t, re.S)
        if bc:
            vis = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip() for x in re.split(r'&nbsp;›&nbsp;|›', bc.group(1))]
            vis = [v for v in vis if v]
            names = None
            for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
                for m in re.finditer(r'"@type":\s*"BreadcrumbList".*?"itemListElement":\s*\[(.*?)\]', s, re.S):
                    names = [re.sub(r'\s+', ' ', html.unescape(x)).strip() for x in re.findall(r'"name":\s*"([^"]*)"', m.group(1))]
            if names is not None and names != vis: E(f'{name} : fil d’Ariane visible {vis} ≠ BreadcrumbList {names}')
    for key, variants in chrome.items():
        if len(variants) > 1:
            major = max(variants.values(), key=len)
            for v, names in variants.items():
                if names is not major: E(f'{key} différent du reste du site sur : ' + ', '.join(names))
    # ---- TECH8N-2026-09-07 : hygiène du <head>, énumérations schema.org, CSS compatible des anciens navigateurs
    for name, pg in pages.items():
        t = pg.txt
        k = t.count('name="theme-color"')
        if k != 1: E(f'{name} : {k} meta theme-color (attendu : 1)')
        # (TECH9S-2026-09-12 : la garde « URL schema.org » du tour 8 est remplacée par le contrôle du vocabulaire, plus haut)
    css_txt = open(os.path.join(root, 'main.css'), encoding='utf-8').read()
    # TECH69R-2026-10-26 : accolades équilibrées (hors commentaires et chaînes). Le 26/10, la fusion de deux blocs ajoutés
    # en fin de fichier a perdu le « } » d'un @media print : tout ce qui suivait ne s'appliquait plus qu'à l'impression.
    _nu = re.sub(r"/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'", '', css_txt, flags=re.S)
    _prof = 0
    for _l, _ligne in enumerate(_nu.split('\n'), 1):
        _prof += _ligne.count('{') - _ligne.count('}')
        if _prof < 0: E(f'main.css : « }} » sans bloc ouvert, ligne {_l} — TECH69R'); break
    if _prof > 0: E(f"main.css : {_prof} bloc(s) jamais fermé(s) — les règles suivantes ne s'appliquent qu'à l'intérieur du bloc ouvert (TECH69R)")
    # TECH69X-2026-10-27 : aucun marqueur de conflit git dans un fichier publié. Le 27/10, une répétition de fusion arrêtée
    # sur un conflit a été commitée avec ses marqueurs (branche locale, jamais poussée) : aucune garde ne l'a vu.
    for _f in sorted(glob.glob(os.path.join(root, '*'))):
        if not os.path.isfile(_f) or not re.search(r'\.(html|css|js|txt|xml|json|webmanifest)$|/_(redirects|headers)$', _f): continue
        _t = open(_f, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'^(?:<{7}|>{7}|\|{7})(?: |$)|^={7}$', _t, re.M):
            E(f'{os.path.basename(_f)}:{_t.count(chr(10), 0, m.start()) + 1} : marqueur de conflit git « {m.group(0).strip()} » — TECH69X'); break
    # TECH69AD-2026-10-28 : les honoraires de la chirurgie de la rétine (décision du Dr Majoulet du 28/10) sont recopiés sur plusieurs
    # fiches, texte et FAQ balisée : partout les mêmes montants, la même date « Montants au … », et l'anesthésiste et la clinique à part.
    _hon = {}
    for name, pg in pages.items():
        for m in re.finditer(r'dépassement d’honoraires est de\s+(?:<strong>)?([\d\s ]+|[\d&nbsp;]+)(?:&nbsp;| )€', pg.txt):
            fin = pg.txt[m.start():m.start() + 1200]
            a = re.search(r'opération de la rétine seule\s+et\s+de\s+(?:<strong>)?([\d&nbsp;  ]+?)(?:&nbsp;| )€', fin)
            d = re.search(r'Montants au ([^.]+)\.', fin)
            norm = lambda s: re.sub(r'&nbsp;| |\s', '', s or '')
            cle = (norm(m.group(1)), norm(a.group(1)) if a else None, norm(d.group(1)) if d else None, 'facturés à part' in fin)
            _hon.setdefault(cle, []).append(name)
    if len(_hon) > 1:
        E('honoraires de la chirurgie de la rétine différents selon les fiches : ' + ' ; '.join(f'{k} sur {sorted(set(v))}' for k, v in _hon.items()) + ' — TECH69AD')
    for k, v in _hon.items():
        if None in k[:3] or not k[3]:
            E(f'honoraires de la rétine incomplets {k} sur {sorted(set(v))} : montant combiné, date « Montants au … » et « facturés à part » attendus — TECH69AD')
    # ---- TECH69BD-2026-12-12 : honoraires, dates des montants, horaires, téléphone et adresse du cabinet : une source, _tests/cabinet.json
    # (le site n'a pas d'étape de build). Toute valeur différente, tout montant en euros non déclaré, est une erreur.
    for _e in cabinet.controle(root)[0]: E(f'{_e} — TECH69BD (source : _tests/cabinet.json ; recopie : python3 _tests/cabinet.py --write)')
    # TECH69AB-2026-10-28 : chaque <article> porte un intertitre à son propre niveau, pas seulement dans des <section>
    # imbriquées (avertissement « Article lacks heading » du W3C, qui ne tourne qu'en CI : /en le 28/10).
    for name, pg in pages.items():
        for m in re.finditer(r'<article\b[^>]*>(.*?)</article>', pg.txt, re.S):
            corps = re.sub(r'<(section|aside|nav)\b.*?</\1>', '', m.group(1), flags=re.S)
            if not re.search(r'<h[1-6]\b', corps):
                E(f'{name}:{pg.txt.count(chr(10), 0, m.start()) + 1} : <article> sans intertitre à son niveau (W3C « Article lacks heading ») — TECH69AB')
    # TECH69AA-2026-10-28 : aucune entité HTML (&nbsp;, &gt;…) dans un JSON-LD. Le contenu d'un <script> n'est pas décodé :
    # Google et les assistants liraient « &nbsp; » en toutes lettres. Trouvé le 28/10 sur /cataracte (FAQ) et /dechirure (« &gt; 50 ans »).
    for name, pg in pages.items():
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', pg.txt, re.S):
            e = re.search(r'&(?:[a-zA-Z]+|#[0-9]+|#x[0-9a-fA-F]+);', m.group(1))
            if e: E(f'{name}:{pg.txt.count(chr(10), 0, m.start(1) + e.start()) + 1} : entité HTML « {e.group(0)} » dans un JSON-LD (écrire le caractère lui-même) — TECH69AA')
    # TECH69AF-2026-10-28 : les textes réservés aux lecteurs d'écran (« (nouvelle fenêtre) » des liens externes) ne sont pas
    # recopiés dans les données structurées : faq_jsonld.py retire les span.sr-only (relecture du 28/10 ; en ligne sur 3 pages).
    for name, pg in pages.items():
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', pg.txt, re.S):
            if 'nouvelle fenêtre' in m.group(1):
                E(f'{name} : « nouvelle fenêtre » dans un JSON-LD (texte réservé aux lecteurs d’écran) — TECH69AF')
    # TECH69U-2026-10-26 : deux refus du validateur W3C, qui ne tourne qu'en CI (Java absent en local) — le 26/10, les
    # carrousels sont partis en ligne avec un aria-label sur un div sans rôle et un aria-hidden doublant hidden.
    for name, pg in pages.items():
        for m in re.finditer(r'<(div|span)\b([^>]*)>', pg.txt):
            if re.search(r'\saria-label(?:ledby)?=', m.group(2)) and not re.search(r'\srole=', m.group(2)):
                E(f'{name}:{pg.txt.count(chr(10), 0, m.start()) + 1} : aria-label sur un <{m.group(1)}> sans role (refusé par le W3C : ajouter un role, ou nommer autrement) — TECH69U')
        for m in re.finditer(r'<[a-zA-Z][^>]*>', pg.txt):
            if re.search(r'\shidden(?=[\s>/])', m.group(0)) and 'aria-hidden=' in m.group(0):
                E(f'{name}:{pg.txt.count(chr(10), 0, m.start()) + 1} : aria-hidden en plus de hidden (redondant, signalé par le W3C) — TECH69U')
    for m in re.finditer(r'([^{}]*:focus(?::not\(:focus-visible\))?)\s*\{([^}]*)\}', css_txt):
        sel, body = m.group(1).strip(), m.group(2)
        if re.search(r'outline:\s*(none|0)\b', body) and ':not(:focus-visible)' not in sel and 'main[tabindex="-1"]' not in sel:
            E(f'main.css : « {sel[-60:]} » supprime l\'anneau de focus sans :not(:focus-visible) — sans anneau sur les navigateurs sans :focus-visible')
    for m in re.finditer(r'\n\s*backdrop-filter:', css_txt):
        before = css_txt[max(0, m.start() - 200):m.start()]
        if '-webkit-backdrop-filter' not in before: E('main.css : backdrop-filter sans -webkit-backdrop-filter juste avant (Safari/iOS < 18)')
    for m in re.finditer(r'\n\s*mask-image:', css_txt):   # TECH10U-2026-09-12
        before = css_txt[max(0, m.start() - 300):m.start()]
        if '-webkit-mask-image' not in before: E('main.css : mask-image sans -webkit-mask-image juste avant (Safari/iOS < 15.4)')
    # ---- TECH8P-2026-09-07 : toute règle :hover est dans un @media (hover: …) — sinon le survol colle au toucher
    css_p = re.sub(r'/\*.*?\*/', lambda m: ' ' * len(m.group(0)), css_txt, flags=re.S)
    depth_stack = []; pos = 0
    for m in re.finditer(r'([^{};]*)([{};])', css_p, re.S):
        chunk, tok = m.group(1), m.group(2)
        if tok == '{':
            head = chunk.strip()
            if head.startswith('@'): depth_stack.append(head)
            else:
                depth_stack.append('')
                if ':hover' in head and 'html:not(.js)' not in head and not any('hover' in a for a in depth_stack):
                    E(f'main.css : règle :hover hors @media (hover: hover) — « {head[-70:]} » (le survol collerait au toucher)')
        elif tok == '}':
            if depth_stack: depth_stack.pop()
    # ---- TECH9R-2026-09-12 : mode sombre forcé refusé (color-scheme « only light »), aperçus de partage complets, focus jamais masqué
    def _jpeg_size(path):
        with open(path, 'rb') as f: data = f.read()
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF: return None
            marker = data[i + 1]; ln = int.from_bytes(data[i + 2:i + 4], 'big')
            if marker in (0xC0, 0xC1, 0xC2): return int.from_bytes(data[i + 7:i + 9], 'big'), int.from_bytes(data[i + 5:i + 7], 'big')
            i += 2 + ln
        return None
    og_real = _jpeg_size(os.path.join(root, 'og-image.jpg')) if exists('og-image.jpg') else None
    for name, pg in pages.items():
        t = pg.txt
        k = t.count('<meta name="color-scheme" content="only light">')
        if k != 1: E(f'{name} : {k} meta color-scheme « only light » (attendu : 1 — sinon Android Chrome assombrit le site de force)')
        if 'noindex' in (pg.meta('name', 'robots') or ''): continue
        if 'max-image-preview:large' not in (pg.meta('name', 'robots') or ''): E(f'{name} : meta robots sans max-image-preview:large')
        for prop in ('og:site_name', 'og:image:alt', 'og:image:width', 'og:image:height'):
            if pg.meta('property', prop) is None: E(f'{name} : {prop} absent')
        w, h = pg.meta('property', 'og:image:width'), pg.meta('property', 'og:image:height')
        if og_real and w and h and (w, h) != tuple(str(x) for x in og_real): E(f'{name} : og:image:width/height {w}×{h} ≠ dimensions réelles de og-image.jpg {og_real[0]}×{og_real[1]}')
    if not re.search(r'\bhtml\s*\{[^}]*scroll-padding-top:\s*[\d.]+(?:px|r?em)', css_txt): E('main.css : pas de règle html { scroll-padding-top: … } (focus et ancres masqués par l\'en-tête sticky)')
    if re.search(r'\[id\]\)?\s*\{[^}]*scroll-margin-top', css_txt): E('main.css : scroll-margin-top sur [id] — doublonne scroll-padding-top (ancres 192 px trop bas)')
    for m in re.finditer(r'@media[^{]*', css_txt):
        if re.search(r'\((?:min|max)-(?:width|height):\s*[\d.]+px', m.group(0)): E(f'main.css : point de rupture en px « {m.group(0).strip()[:70]} » (écrire en em : suit la taille de police du navigateur)')
    # ---- TECH9T-2026-09-12 : apostrophe typographique (’, U+2019) et pourcentage insécable (« 80 % », U+00A0) dans tout texte lisible :
    #      texte visible, attributs alt/title/content/aria-label/data-label/data-map-title, chaînes JSON-LD — jamais les URL
    _ATTRS = ('alt', 'title', 'content', 'aria-label', 'aria-description', 'data-label', 'data-map-title', 'placeholder')
    for name, pg in pages.items():
        found = []
        for i, seg in enumerate(re.split(r'(<script\b[^>]*>.*?</script>|<!--.*?-->|<[^>]+>)', pg.txt, flags=re.S)):
            if i % 2 == 0: cands = [seg] if '://' not in seg else []
            elif seg.startswith('<script'):
                if 'application/ld+json' not in seg.split('>', 1)[0]: continue
                cands = [v for v in re.findall(r'"((?:[^"\\]|\\.)*)"', seg) if '://' not in v]
            elif seg.startswith('<!--'): continue
            else: cands = [v for a, v in re.findall(r'([\w:-]+)="([^"]*)"', seg) if a.lower() in _ATTRS and '://' not in v]
            for v in cands:
                if "'" in v or '&#39;' in v or '&apos;' in v: found.append('apostrophe droite « ' + v.strip()[:50] + ' »')
                m = re.search(r'\d%', v)
                if m: found.append('« % » collé à son chiffre « ' + v[max(0, m.start() - 12):m.end() + 6].strip() + ' »')
            if len(found) >= 3: break
        for f_ in found[:3]: E(f'{name} : {f_} (écrire ’ U+2019 et une insécable U+00A0 avant % — TECH9T)')
    # ---- TECH10V-2026-09-12 : iOS (détection des numéros coupée, text-size-adjust) et préférence « réduire la transparence »
    for name, pg in pages.items():
        k = pg.txt.count('<meta name="format-detection" content="telephone=no">')
        if k != 1: E(f'{name} : {k} meta format-detection telephone=no (attendu : 1 — sinon iOS transforme RPPS, ORCID et dates en liens téléphone)')
    if not re.search(r'-webkit-text-size-adjust:\s*100%;\s*text-size-adjust:\s*100%', css_txt): E('main.css : text-size-adjust: 100% (préfixé -webkit-) absent (gonflement du texte en paysage sur iOS)')
    _rt = re.search(r'@media \(prefers-reduced-transparency: reduce\)\s*\{(.*?)\n\}', css_txt, re.S)
    if not _rt or 'header.site-header' not in _rt.group(1) or '.sticky-rdv' not in _rt.group(1) or 'backdrop-filter: none' not in _rt.group(1):
        E('main.css : bloc prefers-reduced-transparency incomplet (en-tête et barre fixe opaques, sans backdrop-filter)')
    # ---- TECH22BJ-2026-09-17 (remplace la garde TECH19AS) : plus de padding mobile de 60px 0 sur les sections de contenu des familles
    # m2/m3 (182 px entre sections sur téléphone) — anciennes règles absentes, règle explicite « padding: 0 » en fin de feuille
    for _old in (':where(body.m2) section {\n    padding: 60px 0;', ':where(body.m3) section {\n    padding: 60px 0;', 'article.pathology-content > div.page-section {\n    padding: 60px 0;'):
        if _old in css_txt: E(f'main.css : règle mobile « {_old.splitlines()[0]} padding: 60px 0 » de retour (182 px entre sections sur téléphone) — TECH22BJ')
    if '@media (max-width: 30em) {\n:where(body.m2, body.m3) article.pathology-content > :is(section.page-section, section:not([class]), div.page-section) {\n    padding: 0;\n}\n}' not in css_txt:
        E('main.css : règle TECH22BJ (padding 0 des sections de contenu m2/m3 sous 30 em) absente ou modifiée')
    # ---- TECH17AM-2026-09-15 : mode « contraste élevé » (forced-colors) — le bloc @media existe une fois et repeint ce que le
    # navigateur efface : barres du bouton de menu (ButtonText), bordure du CTA .btn-rdv, puces (CanvasText), flèches en masque (LinkText)
    _fc = re.findall(r'@media \(forced-colors: active\) \{\n(.*?)\n\}\n', css_txt, re.S)   # le bloc multi-lignes (celui de .map-facade-btn tient sur une ligne)
    if len(_fc) != 1: E(f'main.css : bloc multi-lignes « @media (forced-colors: active) » attendu une fois, trouvé {len(_fc)} (bouton de menu invisible en contraste élevé)')
    else:
        for _rule in ('.btn-alert-tel, .sticky-rdv a, .btn-rdv {\n        border: 2px solid currentColor;\n    }',
                      'header.site-header button.mobile-toggle span {\n        forced-color-adjust: none;\n        background-color: ButtonText;\n    }',
                      '.toc-list a::before,\n    article.pathology-content .enbref li::before,\n    article.pathology-content .travaux-list li::before {\n        forced-color-adjust: none;\n        background-color: CanvasText;\n    }',
                      '.mega-col .mega-title a::after,\n    .mega-list a.external::after,\n    .associes-line a.external::after,\n    :where(body.v9) a.pillar-card .read-more::after {\n        forced-color-adjust: none;\n        background-color: LinkText;\n    }'):
            if _rule not in _fc[0]: E('main.css : règle du bloc forced-colors absente ou modifiée : ' + _rule.split('{')[0].replace('\n', ' ').strip())
    # ---- TECH15AF-2026-09-14 : sous 48 em, le titre des fiches suit l'écran (24 px à 320, 35 px dès 768) ; paragraphes de l'alerte du hub ≤ 62ch
    if 'header.page-header h1 {\n        font-size: clamp(1.5rem, 1rem + 2.5vw, 2.2rem);\n    }' not in css_txt:
        E('main.css : règle mobile « header.page-header h1 { font-size: clamp(1.5rem, 1rem + 2.5vw, 2.2rem) } » absente (titres de 29 px sur 6 lignes à 320 px)')
    if 'body.page-pathologies .hub-alert p {\n    max-width: 62ch;\n}' not in css_txt:
        E('main.css : règle « body.page-pathologies .hub-alert p { max-width: 62ch } » absente (139 caractères par ligne à 1 366 px)')
    # ---- TECH12Y-2026-09-12 : une seule police Montserrat, variable (300-700), présente, préchargée une fois par page ; aucune
    # référence aux anciens fichiers statiques ; aucun fichier orphelin dans fonts/ (prod_check.py contrôle les polices de main.css)
    _faces = re.findall(r"@font-face \{ font-family: 'Montserrat'; [^}]*\}", css_txt)
    _urls = [m.group(1) for f in _faces for m in [re.search(r"url\('(/fonts/[^']+)'\)", f)] if m]
    if len(_faces) != 1 or 'font-weight: 300 700;' not in _faces[0] or len(_urls) != 1 or not re.fullmatch(r'/fonts/montserrat-wght-\d+\.woff2', _urls[0]):
        E(f'main.css : attendu une seule @font-face Montserrat variable (font-weight: 300 700, /fonts/montserrat-wght-N.woff2) — trouvé {len(_faces)} face(s) : {_urls}')
    else:
        _f = os.path.join(root, _urls[0].lstrip('/'))
        if not os.path.exists(_f): E(f'main.css : police déclarée absente du dépôt : {_urls[0]}')
        elif not (30000 <= os.path.getsize(_f) <= 60000) or open(_f, 'rb').read(4) != b'wOF2': E(f'{_urls[0]} : fichier inattendu (attendu : WOFF2 de 30 à 60 Ko)')
        for name, pg in pages.items():
            _pre = re.findall(r'<link rel="preload" as="font"[^>]*href="([^"]+)"', pg.txt)
            if _pre != _urls: E(f'{name} : préchargement de police attendu une seule fois ({_urls[0]}), trouvé {_pre}')
    for name, pg in pages.items():
        if re.search(r'montserrat-\d{3}(?:-\d)?\.woff2', pg.txt): E(f'{name} : référence à une ancienne police statique montserrat-NNN.woff2')
    if re.search(r'montserrat-\d{3}(?:-\d)?\.woff2', css_txt): E('main.css : référence à une ancienne police statique montserrat-NNN.woff2')
    _orph = sorted(f for f in os.listdir(os.path.join(root, 'fonts')) if '/fonts/' + f not in _urls) if os.path.isdir(os.path.join(root, 'fonts')) else []
    if _orph: E('fonts/ : fichier(s) non déclaré(s) dans main.css, à retirer : ' + ', '.join(_orph))
    # ---- TECH12Z-2026-09-12 : anticipation du clic — speculationrules.json (une règle prefetch « moderate » sur les liens du
    # document, jamais de prerender), en-tête Speculation-Rules dans le bloc /* de _headers, Content-Type du fichier, et aucun
    # <script type="speculationrules"> inline (il changerait le hash CSP)
    _sr = os.path.join(root, 'speculationrules.json')
    if not os.path.exists(_sr): E('speculationrules.json absent (anticipation du clic)')
    else:
        try:
            _r = json.load(open(_sr, encoding='utf-8'))
            if set(_r) != {'prefetch'} or len(_r['prefetch']) != 1: E('speculationrules.json : attendu une seule clé « prefetch » avec une seule règle (jamais de prerender)')
            else:
                _p = _r['prefetch'][0]
                if _p.get('source') != 'document' or _p.get('eagerness') != 'moderate' or 'where' not in _p: E('speculationrules.json : la règle doit être source « document », eagerness « moderate », avec une clause « where »')
        except ValueError as ex: E(f'speculationrules.json : JSON invalide ({ex})')
    _blk = re.search(r'^/\*\n((?:(?:[ \t]+[^\n]*)?\n)+)', headers, re.M)   # le bloc /* : lignes indentées ou vides, jusqu'à la prochaine ligne non indentée
    if not _blk or not re.search(r'^[ \t]+Speculation-Rules: "/speculationrules\.json"[ \t]*$', _blk.group(1), re.M): E('_headers : en-tête Speculation-Rules: "/speculationrules.json" absent du bloc /*')
    if not re.search(r'^/speculationrules\.json\n(?:[ \t]+.*\n)*?[ \t]+Content-Type: application/speculationrules\+json[ \t]*$', headers, re.M): E('_headers : Content-Type application/speculationrules+json manquant pour /speculationrules.json')
    for name, pg in pages.items():
        if 'speculationrules' in pg.txt: E(f'{name} : « speculationrules » dans la page (les règles passent par l\'en-tête HTTP, jamais par un script inline)')
    # ---- TECH12AA-2026-09-12 : llms.txt au format llmstxt.org — H1 en première ligne, résumé en citation, liens Markdown (aucune
    # URL nue du site ni de Doctolib), carte des pages générée par _tests/llms_pages.py (toutes les pages, aucune en trop), date.
    # TECH16AK-2026-09-14 : le fichier ENTIER est généré (JSON-LD de la home, page /publications, pages) — tout lot qui change le
    # JSON-LD de la home, /publications, un H1, une description ou la liste des pages relance llms_pages.py --write
    if not exists('llms.txt'): E('llms.txt absent')
    else:
        _lt = open(os.path.join(root, 'llms.txt'), encoding='utf-8').read()
        if not _lt.startswith('# '): E('llms.txt : la première ligne doit être le titre H1 (« # … »)')
        if not re.search(r'^> \S', _lt, re.M): E('llms.txt : résumé en citation (« > … ») absent')
        if not re.search(r'\[[^\]]+\]\(https://[^)]+\)', _lt): E('llms.txt : aucun lien Markdown [texte](url) — Lighthouse « navigation agentique » échoue')
        for _u in re.findall(r'(?<![(<])https?://(?:www\.)?(?:docteurmajoulet\.com|doctolib\.fr)[^\s)>]*', _lt): E(f'llms.txt : URL nue « {_u} » (écrire un lien Markdown [texte](url))'); break
        for _e in llms_pages.diverges(_lt, root): E(_e + ' (python3 _tests/llms_pages.py --write)')
        if not re.search(r'^Dernière mise à jour : \d{4}-\d{2}-\d{2}$', _lt, re.M): E('llms.txt : ligne « Dernière mise à jour : AAAA-MM-JJ » absente')
    # ---- TECH15AE-2026-09-14 : llms-full.txt = texte intégral des pages, généré par _tests/llms_full.py (aucune phrase rédigée à
    # part) ; il doit correspondre aux pages du dépôt — tout lot qui modifie le texte d'une page relance llms_full.py --write
    if not exists('llms-full.txt'): E('llms-full.txt absent')
    else:
        _lf = open(os.path.join(root, 'llms-full.txt'), encoding='utf-8').read()
        if not _lf.startswith('# '): E('llms-full.txt : la première ligne doit être le titre H1 (« # … »)')
        for _e in llms_full.diverges(_lf, root): E(_e + ' (python3 _tests/llms_full.py --write)')
    # ---- TECH13AB-2026-09-12 : nœud Physician complet et identique sur chaque page (Google lit chaque page seule : sans
    # telephone / address / image, la fiche n'est pas éligible au résultat enrichi « établissement ») ; aucun « about » en chaîne JSON
    _ref = None
    for _s in pages['index.html'].scripts:
        if _s['attrs'].get('type') == 'application/ld+json':
            try: _d = json.loads(_s['text'])
            except Exception: continue
            if isinstance(_d, dict) and _d.get('@id') == DOMAIN + '/#physician' and 'telephone' in _d: _ref = _d
    if not _ref: E('index.html : nœud Physician complet (telephone) introuvable')
    else:
        if _ref.get('priceRange') != 'Secteur 2': E('index.html : nœud Physician sans priceRange « Secteur 2 »')
        for name, pg in pages.items():
            if name in ('404.html', 'mentions-legales.html', 'confidentialite.html'): continue
            _nodes, _found = [], 0
            for _s in pg.scripts:
                if _s['attrs'].get('type') != 'application/ld+json': continue
                try: _d = json.loads(_s['text'])
                except Exception: continue
                def _w(x):
                    if isinstance(x, dict):
                        if x.get('@id') == DOMAIN + '/#physician' and '@type' in x: _nodes.append(x)
                        for _k, _v in x.items():
                            if _k == 'about' and isinstance(_v, str) and _v.lstrip().startswith('{'): E(f'{name} : JSON-LD « about » est une chaîne contenant du JSON (écrire un objet)')
                            _w(_v)
                    elif isinstance(x, list):
                        for _v in x: _w(_v)
                _w(_d)
            if name != 'index.html' and not _nodes: E(f'{name} : aucun nœud Physician {DOMAIN}/#physician')
            for _nd in _nodes:
                if name == 'index.html' and 'telephone' not in _nd: continue
                for _k in ('telephone', 'address', 'image', 'url', 'jobTitle', 'honorificPrefix', 'medicalSpecialty'):
                    if _nd.get(_k) != _ref.get(_k): E(f'{name} : nœud Physician — « {_k} » absent ou différent du nœud de la home'); break
                if _nd.get('priceRange') != 'Secteur 2' or _nd.get('@type') != ['Physician', 'Person']: E(f'{name} : nœud Physician — priceRange « Secteur 2 » et @type ["Physician", "Person"] attendus')
    # ---- TECH13AC-2026-09-12 : page courante annoncée dans le menu principal — exactement un aria-current="page" dès que le
    # menu contient un lien vers la page, sur ce lien (sans ancre) ; jamais deux
    for name, pg in pages.items():
        if name == '404.html': continue
        _nav = re.search(r'<nav\b[^>]*class="[^"]*\bmain-nav\b[^"]*"[^>]*>.*?</nav>', pg.txt, re.S)
        if not _nav: E(f'{name} : menu principal (nav.main-nav) introuvable'); continue
        _slug = '/' if name == 'index.html' else '/' + name[:-5]
        _self = re.findall(r'<a\b[^>]*\bhref="' + re.escape(_slug) + r'(?:#[^"]*)?"[^>]*>', _nav.group(0))
        _cur = re.findall(r'<a\b[^>]*\baria-current="page"[^>]*>', _nav.group(0))
        if len(_cur) > 1: E(f'{name} : {len(_cur)} liens aria-current="page" dans le menu (un seul attendu)')
        elif _self and not _cur: E(f'{name} : le menu mène à la page ({len(_self)} lien(s)) sans aria-current="page"')
        elif _cur:
            _h = re.search(r'href="([^"]*)"', _cur[0])
            if not _h or _h.group(1) != _slug: E(f'{name} : aria-current="page" sur un lien vers « {_h.group(1) if _h else "?"} » (attendu {_slug}, sans ancre)')
    # ---- TECH15AG-2026-09-14 : le cabinet est une seule fiche pour Google — le worksFor du Physician (seul nœud du cabinet sur les
    # fiches) porte name, image, url, telephone, priceRange et address identiques au nœud MedicalClinic complet de la home (même @id :
    # deux valeurs = « champ en double », champ absent = « manquant » au test des résultats enrichis) ; la Clinique Jouvenet est adressée
    _clinic = None
    for _s in pages['index.html'].scripts:
        if _s['attrs'].get('type') == 'application/ld+json':
            try: _d = json.loads(_s['text'])
            except Exception: continue
            if isinstance(_d, dict) and _d.get('@type') == 'MedicalClinic' and _d.get('@id') == DOMAIN + '/#cabinet' and 'openingHoursSpecification' in _d: _clinic = _d
    if not _clinic: E('index.html : nœud MedicalClinic complet (@id …/#cabinet, horaires) introuvable')
    else:
        for name, pg in pages.items():
            if name in ('404.html', 'mentions-legales.html', 'confidentialite.html'): continue
            for _s in pg.scripts:
                if _s['attrs'].get('type') != 'application/ld+json': continue
                try: _d = json.loads(_s['text'])
                except Exception: continue
                def _w(x):
                    if isinstance(x, dict):
                        if x.get('@id') == DOMAIN + '/#physician' and 'telephone' in x:
                            _wf = x.get('worksFor')
                            if not isinstance(_wf, dict) or _wf.get('@id') != DOMAIN + '/#cabinet': E(f'{name} : nœud Physician — worksFor absent ou sans @id …/#cabinet')
                            else:
                                for _k in ('name', 'image', 'url', 'telephone', 'priceRange', 'address'):
                                    if _wf.get(_k) != _clinic.get(_k): E(f'{name} : worksFor du Physician — « {_k} » absent ou différent du nœud MedicalClinic de la home (une seule fiche cabinet pour Google)'); break
                        if x.get('@type') == 'Hospital' and x.get('name') == 'Clinique Jouvenet' and not (isinstance(x.get('address'), dict) and x['address'].get('streetAddress')):
                            E(f'{name} : Hospital « Clinique Jouvenet » sans streetAddress')
                        for _v in x.values(): _w(_v)
                    elif isinstance(x, list):
                        for _v in x: _w(_v)
                _w(_d)
    # ---- TECH15AH-2026-09-14 : les horaires du praticien (ceux de sa fiche Google, place_id ChIJJ2pdc01gamsRjxCY0-gYVWg) sont sur le
    # nœud Physician de chaque page, identiques à la home, avec hasMap et l'identifiant GooglePlaceID de SA fiche ; le MedicalClinic
    # garde les horaires du cabinet (distincts par nature) et ne porte pas le place_id du praticien
    _refp = None
    for _s in pages['index.html'].scripts:
        if _s['attrs'].get('type') == 'application/ld+json':
            try: _d = json.loads(_s['text'])
            except Exception: continue
            if isinstance(_d, dict) and _d.get('@id') == DOMAIN + '/#physician' and 'telephone' in _d: _refp = _d
            if isinstance(_d, dict) and _d.get('@type') == 'MedicalClinic' and 'openingHoursSpecification' in _d:
                if 'place_id:' in json.dumps(_d) or any(isinstance(_i, dict) and _i.get('propertyID') == 'GooglePlaceID' for _i in (_d.get('identifier') if isinstance(_d.get('identifier'), list) else [_d.get('identifier')])):
                    E('index.html : le MedicalClinic (cabinet) porte le place_id du praticien — la fiche Google est celle du Dr Majoulet, pas du cabinet')
                if not _d.get('openingHoursSpecification'): E('index.html : MedicalClinic sans horaires du cabinet')
    if not _refp or not _refp.get('openingHoursSpecification') or 'place_id:' not in str(_refp.get('hasMap', '')):
        E('index.html : nœud Physician sans openingHoursSpecification (horaires du praticien = fiche Google) ou sans hasMap vers sa fiche')
    else:
        _gp = [_i for _i in (_refp.get('identifier') if isinstance(_refp.get('identifier'), list) else [_refp.get('identifier')]) if isinstance(_i, dict) and _i.get('propertyID') == 'GooglePlaceID']
        if not _gp: E('index.html : nœud Physician sans identifiant GooglePlaceID')
        for name, pg in pages.items():
            if name in ('404.html', 'mentions-legales.html', 'confidentialite.html'): continue
            for _s in pg.scripts:
                if _s['attrs'].get('type') != 'application/ld+json': continue
                try: _d = json.loads(_s['text'])
                except Exception: continue
                def _w(x):
                    if isinstance(x, dict):
                        if x.get('@id') == DOMAIN + '/#physician' and 'telephone' in x:
                            _idf = x.get('identifier') if isinstance(x.get('identifier'), list) else [x.get('identifier')]
                            if x.get('openingHoursSpecification') != _refp['openingHoursSpecification'] or x.get('hasMap') != _refp['hasMap'] or not any(_i in _idf for _i in _gp):
                                E(f'{name} : nœud Physician — horaires du praticien, hasMap ou GooglePlaceID absents ou différents de la home')
                        for _v in x.values(): _w(_v)
                    elif isinstance(x, list):
                        for _v in x: _w(_v)
                _w(_d)
    # ---- TECH69AC-2026-10-28 : TECH15AH étendue à toutes les pages — aucun nœud …/#cabinet (about de la page locale, de /en, de
    # /contact…) ne porte le place_id ni l'identifiant GooglePlaceID du praticien (audit des données structurées du 28/10)
    for name, pg in pages.items():
        for _s in pg.scripts:
            if _s['attrs'].get('type') != 'application/ld+json': continue
            try: _d = json.loads(_s['text'])
            except Exception: continue
            def _c(x):
                if isinstance(x, dict):
                    if x.get('@id') == DOMAIN + '/#cabinet' and ('place_id:' in json.dumps(x) or 'GooglePlaceID' in json.dumps(x)):
                        E(f'{name} : un nœud MedicalClinic (#cabinet) porte le place_id du praticien — la fiche Google est celle du Dr Majoulet — TECH69AC')
                    for _v in x.values(): _c(_v)
                elif isinstance(x, list):
                    for _v in x: _c(_v)
            _c(_d)
    # ---- TECH15AI-2026-09-14 : tout nœud portant l'@id …/#cabinet (worksFor, about, occupationLocation…) dit la même chose que le
    # nœud MedicalClinic complet de la home pour name / url / telephone / address quand il les déclare (sinon Google : « champ en double »)
    _cab = None
    for _s in pages['index.html'].scripts:
        if _s['attrs'].get('type') == 'application/ld+json':
            try: _d = json.loads(_s['text'])
            except Exception: continue
            if isinstance(_d, dict) and _d.get('@type') == 'MedicalClinic' and _d.get('@id') == DOMAIN + '/#cabinet' and 'openingHoursSpecification' in _d: _cab = _d
    if _cab:
        for name, pg in pages.items():
            for _s in pg.scripts:
                if _s['attrs'].get('type') != 'application/ld+json': continue
                try: _d = json.loads(_s['text'])
                except Exception: continue
                def _w(x):
                    if isinstance(x, dict):
                        if x.get('@id') == DOMAIN + '/#cabinet':
                            for _k in ('name', 'url', 'telephone', 'address'):
                                if _k in x and x[_k] != _cab.get(_k): E(f'{name} : nœud …/#cabinet — « {_k} » différent du nœud MedicalClinic de la home (Google : champ en double)'); break
                        for _v in x.values(): _w(_v)
                    elif isinstance(x, list):
                        for _v in x: _w(_v)
                _w(_d)
    # ---- TECH18AO-2026-09-15 : anneau de focus sur les fonds sombres — le bloc existe une fois, en fin de feuille, et aucune règle
    # postérieure ne redonne au CTA .btn-rdv un contour d'une autre couleur (c'est ce que faisait la règle TECH5F avant ce lot)
    _ao = [m.start() for m in re.finditer(r'\.cta-block \.btn-rdv:focus-visible,\n\.hub-cta :focus-visible,\n:where\(body\.page-publications\) \.external-links :focus-visible,\n:where\(body\.page-index\) #contact :focus-visible:not\(\.btn-doctolib\) \{\n    outline-color: var\(--sable-light\);\n\}', css_txt)]
    if len(_ao) != 1: E(f'main.css : bloc TECH18AO (contour de focus sable clair sur .cta-block .btn-rdv, .hub-cta, .external-links, #contact) attendu une fois, trouvé {len(_ao)}')
    else:
        _after = re.sub(r'/\*.*?\*/', '', css_txt[_ao[0] + 40:], flags=re.S)
        for _m in re.finditer(r'([^{}]*\.btn-rdv:focus-visible[^{}]*)\{([^}]*)\}', _after):
            if 'outline' in _m.group(2) and '.cta-block .btn-rdv' not in _m.group(1): E('main.css : règle « ' + ' '.join(_m.group(1).split())[:70] + ' » après le bloc TECH18AO — elle repasserait le contour du CTA en ardoise sur fond ardoise')

    # ---- TECH18AP-2026-09-15 : rubrique courante — quand le lien aria-current="page" du menu est dans un panneau (id mega-X), le bouton
    # qui commande ce panneau (aria-controls="mega-X") porte aria-current="true", et lui seul ; sinon aucun aria-current="true"
    for name, pg in pages.items():
        if name == '404.html': continue
        _nav = re.search(r'<nav\b[^>]*class="[^"]*\bmain-nav\b[^"]*"[^>]*>.*?</nav>', pg.txt, re.S)
        if not _nav: continue
        _t = _nav.group(0)
        _cur = re.search(r'<a\b[^>]*\baria-current="page"[^>]*>', _t)
        _panel = None
        if _cur:
            _items = [m.start() for m in re.finditer(r'<li class="nav-item', _t) if m.start() < _cur.start()]
            _pm = re.search(r'<div class="mega-panel[^"]*" id="(mega-[a-z-]+)">', _t[_items[-1]:_cur.start()]) if _items else None
            if _pm: _panel = _pm.group(1)
        _true = re.findall(r'<button\b[^>]*\baria-current="true"[^>]*>', _t)
        _any = re.findall(r'aria-current="true"', _t)
        if _panel:
            if len(_true) != 1 or len(_any) != 1: E(f'{name} : {len(_any)} aria-current="true" dans le menu (attendu un seul, sur le bouton de la rubrique {_panel})')
            elif f'aria-controls="{_panel}"' not in _true[0]: E(f'{name} : aria-current="true" sur un bouton qui ne commande pas le panneau {_panel} de la page courante')
        elif _any: E(f'{name} : aria-current="true" dans le menu alors que la page n\'est dans aucun panneau')
    # TECH69AQ-2026-11-21 (remplace TECH24BO) : le CTA du hero est un bouton simple, sans pastille ; la classe .btn-primary reste dans
    # .hero-buttons (nav.js s'en sert pour masquer la barre fixe tant que le CTA est à l'écran) et le libellé ne change pas
    _hb = re.search(r'<div class="hero-buttons">(.*?)</div>', pages['index.html'].txt, re.S)
    _cta = re.search(r'<a [^>]*class="btn-primary"[^>]*>(.*?)</a>', _hb.group(1), re.S) if _hb else None
    if not _cta: E('index.html : CTA « Prendre rendez-vous » du hero introuvable (a.btn-primary dans .hero-buttons) — TECH69AQ')
    elif _cta.group(1) != 'Prendre rendez-vous<span class="sr-only"> (nouvelle fenêtre)</span>': E('index.html : libellé du CTA du hero modifié (« Prendre rendez-vous » + mention de nouvelle fenêtre, sans pictogramme) — TECH69AQ')

    # ---- TECH20AU-2026-09-16 : lignes de lecture ≤ 42 em hors corps de fiche — le bloc existe une fois, en fin de feuille, avec sa règle
    _au = css_txt.count('TECH20AU-2026-09-16')
    if _au != 1: E(f'main.css : bloc TECH20AU (lignes de lecture ≤ 42 em) attendu une fois, trouvé {_au}')
    elif not re.search(r'body\.page-publications \.pub-summary,\n(?:[^{]*\n)*?\.associes-line \{\n    max-width: 42em;\n\}', css_txt[css_txt.index('TECH20AU-2026-09-16'):]):
        E('main.css : règle « max-width: 42em » du bloc TECH20AU absente ou modifiée (lignes de 100 à 137 caractères sur /publications, le hub et les blocs « À propos »)')
    # ---- TECH20AV-2026-09-16 : encadrés sans liseré gauche épais — le bloc existe une fois, en fin de feuille, avec sa règle
    _av = css_txt.count('TECH20AV-2026-09-16')
    if _av != 1: E(f'main.css : bloc TECH20AV (encadrés sans liseré épais) attendu une fois, trouvé {_av}')
    elif 'body.page-publications .press-card {\n    border: 1px solid var(--border);\n}' not in css_txt[css_txt.index('TECH20AV-2026-09-16'):]:
        E('main.css : règle « border: 1px solid var(--border) » du bloc TECH20AV absente ou modifiée (liserés de 3-4 px sur .parcours-list, .expert-highlight, .info-box, .intro-block, .press-card)')
    # ---- TECH20AW-2026-09-16 : transitions sans propriété de mise en page — bloc présent une fois ; plus aucune transition de gap ni
    # de padding-left dans la feuille (le glissement des liens du méga-menu et des liens fléchés se fait par transform)
    _aw = css_txt.count('TECH20AW-2026-09-16')
    if _aw < 4: E(f'main.css : marqueur TECH20AW attendu 4 fois (bloc + 3 déclarations réécrites ; la 4e, .specialty-card .sc-more, est partie avec la purge TECH67BY), trouvé {_aw}')
    for _bad in ('transition: gap', 'padding-left 0.15s', 'transition: padding', 'transition: margin', 'transition: width', 'transition: height'):
        if _bad in css_txt: E(f'main.css : « {_bad} » — transition d’une propriété de mise en page (reflow à chaque survol)')
    # ---- TECH20AX-2026-09-16 : colonne de lecture des fiches sur téléphone — le bloc existe une fois avec ses trois règles clés
    _ax = css_txt.count('TECH20AX-2026-09-16')
    if _ax != 1: E(f'main.css : bloc TECH20AX (colonne de lecture mobile) attendu une fois, trouvé {_ax}')
    else:
        _axt = css_txt[css_txt.index('TECH20AX-2026-09-16'):]
        for _rule in ('article.pathology-content .alert-urgence:not(.alert-urgence--niveaux) {\n    padding: 54px 18px 18px;\n}', ':where(body.v1) .container {\n    padding-inline: 16px;\n}', 'body.page-pathologies :is(section.hub-symptoms, section.hub-group) {\n    padding-block: 20px;\n}'):
            if _rule not in _axt: E('main.css : règle du bloc TECH20AX absente ou modifiée : ' + _rule.split('{')[0].strip())
    # ---- TECH20AZ-2026-09-16 : la barre fixe (nav.sticky-rdv) précède <main> dans le DOM sur toute page qui en a une ; bloc CSS présent
    for name, pg in pages.items():
        _i = pg.txt.find('<nav class="sticky-rdv"')
        if _i >= 0 and _i > pg.txt.find('<main id="main-content"'): E(f'{name} : la barre fixe (nav.sticky-rdv) est après <main> — la remettre avant (ordre de tabulation)')
    if 'body.hero-cta-visible .sticky-rdv {\n    visibility: hidden;\n    transition: transform 0.25s ease, visibility 0s linear 0.25s;\n}' not in css_txt:
        E('main.css : règle TECH20AZ « body.hero-cta-visible .sticky-rdv { visibility: hidden … } » absente (barre hors écran mais focalisable sur la home)')
    # ---- TECH20BC-2026-09-16 : IndexNow — un seul fichier de clé <32 hex>.txt à la racine, contenu = la clé, hors sitemap et hors
    # robots ; script _tests/indexnow_submit.py et workflow .github/workflows/indexnow.yml présents et cohérents
    _keys = [os.path.basename(f) for f in glob.glob(os.path.join(root, '*.txt')) if re.fullmatch(r'[0-9a-f]{32}\.txt', os.path.basename(f))]
    if len(_keys) != 1: E(f'IndexNow : {len(_keys)} fichier(s) de clé <32 hex>.txt à la racine (un seul attendu)')
    else:
        with open(os.path.join(root, _keys[0]), encoding='utf-8') as _f: _kc = _f.read()
        if _kc.strip() != _keys[0][:-4] or _kc != _keys[0][:-4] + '\n': E(f'{_keys[0]} : le contenu doit être la clé suivie d’un saut de ligne')
        if _keys[0] in sitemap: E(f'sitemap.xml : le fichier de clé IndexNow {_keys[0]} n’a rien à faire dans le sitemap')
        for _p in ('_tests/indexnow_submit.py', '.github/workflows/indexnow.yml'):
            if not exists(_p): E(f'IndexNow : {_p} absent')
        if exists('.github/workflows/indexnow.yml'):
            with open(os.path.join(root, '.github/workflows/indexnow.yml'), encoding='utf-8') as _f: _wf = _f.read()
            for _s in ('_tests/indexnow_submit.py --before', '_tests/indexnow_submit.py --all', "paths: ['*.html']"):
                if _s not in _wf: E(f'.github/workflows/indexnow.yml : « {_s} » absent')
    # ---- TECH20BA-2026-09-16 : hub — titre « Commencer par vos symptômes » au rang des rubriques, grille DMLA en deux colonnes
    _ba = css_txt.count('TECH20BA-2026-09-16')
    if _ba != 1: E(f'main.css : bloc TECH20BA (hub : entrée par symptômes) attendu une fois, trouvé {_ba}')
    elif 'body.page-pathologies .hub-grid--4 {\n    grid-template-columns: repeat(auto-fill, minmax(min(400px, 100%), 1fr));\n}' not in css_txt[css_txt.index('TECH20BA-2026-09-16'):]:
        E('main.css : règle « .hub-grid--4 … minmax(min(400px, 100%), 1fr) » du bloc TECH20BA absente ou modifiée')
    # ---- TECH21BD-2026-09-16 : toute alerte qui prescrit une consultation rapide offre un moyen d'agir (lien tel: ou bloc p.alert-actions) ;
    # les neuf fiches du lot portent le bloc complet (téléphone + « Urgences : conduite à tenir »)
    _BD_PAGES = ['cataracte', 'chirurgie-retine', 'dmla-seche', 'dmla', 'grille-amsler', 'hemorragie-intravitreenne', 'myopie-forte', 'neovaisseaux-choroidiens-myope-fort', 'secheresse-oculaire']
    _bd_urg = ('urgence', 'rapide', 'sans délai', '24', '48', 'jour même')
    for name, pg in pages.items():
        _t = pg.txt; _pos = 0
        while True:
            _m = re.search(r'<div class="alert-urgence[^"]*"[^>]*>', _t[_pos:])
            if not _m: break
            _i = _pos + _m.end(); _d = 1
            while _d:
                _j = _t.find('<div', _i); _k = _t.find('</div>', _i)
                if _k == -1: _i = len(_t); break
                if _j != -1 and _j < _k: _d += 1; _i = _j + 4
                else: _d -= 1; _i = _k + 6
            _blk = _t[_pos + _m.start():_i]; _pos = _i
            _txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', _blk)).replace('&nbsp;', ' ').lower()
            if 'consult' in _txt and any(w in _txt for w in _bd_urg) and 'tel:' not in _blk and 'class="alert-actions"' not in _blk:
                E(f'{name} : encadré d’alerte qui prescrit une consultation rapide sans moyen d’agir (ni lien tel:, ni p.alert-actions) — TECH21BD')
        if pg.slug in _BD_PAGES:
            # TECH69AP : l'encadré peut porter data-ferme="urgences" (un signe à examiner le jour même)
            _mbd = re.search(r'<div class="alert-urgence"(?: data-ferme="urgences")?>', _t)
            _s, _e = (_mbd.start() if _mbd else -1), 0
            if _s < 0: E(f'{name} : encadré <div class="alert-urgence"> attendu (lot BD)')
            elif not ('class="alert-actions"' in _t[_s:] and 'href="tel:+33184191166"' in _t[_s:] and 'href="/urgences-ophtalmologiques">Urgences' in _t[_s:]):
                E(f'{name} : bloc p.alert-actions du lot BD incomplet (téléphone du cabinet + « Urgences : conduite à tenir »)')
    # ---- TECH21BE-2026-09-16 : portrait du hero — trois sources réservées aux écrans ≤ 860 px (AVIF, WebP, JPEG ; 400 et 800 px), fichiers présents,
    # deux préchargements complémentaires (≤ 860 px : 400/800 ; ≥ 860,02 px : 400/800/1080) dont les candidats égalent ceux des sources
    _ix = pages.get('index.html')
    if _ix:
        _srcs = re.findall(r'<source media="\(max-width: 860px\)"([^>]*)>', _ix.txt)
        if len(_srcs) != 3: E(f'index.html : {len(_srcs)} <source media="(max-width: 860px)"> dans le <picture> du portrait (3 attendues : AVIF, WebP, JPEG)')
        for _a in _srcs:
            _set = re.search(r'srcset="([^"]+)"', _a).group(1) if re.search(r'srcset="([^"]+)"', _a) else ''
            if [c.split()[1] for c in _set.split(',')] != ['400w', '800w']: E(f'index.html : source mobile du portrait avec des candidats inattendus « {_set} » (400w et 800w attendus)')
            if 'sizes="100vw"' not in _a: E('index.html : source mobile du portrait sans sizes="100vw"')
            for _c in _set.split(','):
                if not exists(_c.split()[0].lstrip('/')): E(f'index.html : candidat du portrait introuvable {_c.split()[0]}')
        _pre = re.findall(r'<link rel="preload" as="image"[^>]*>', _ix.txt)
        _pm = {re.search(r'media="([^"]+)"', p).group(1) if re.search(r'media="([^"]+)"', p) else None: p for p in _pre}
        if set(_pm) != {'(max-width: 860px)', '(min-width: 860.02px)'}: E(f'index.html : préchargements du portrait attendus avec media ≤ 860 px et ≥ 860,02 px, trouvés {sorted(map(str, _pm))}')
        else:
            _m1 = re.search(r'imagesrcset="([^"]+)"', _pm['(max-width: 860px)']); _m2 = re.search(r'imagesrcset="([^"]+)"', _pm['(min-width: 860.02px)'])
            if not _m1 or [c.split()[1] for c in _m1.group(1).split(',')] != ['400w', '800w'] or 'imagesizes="100vw"' not in _pm['(max-width: 860px)']:
                E('index.html : préchargement mobile du portrait ≠ source mobile (400w, 800w, 100vw)')
            _avif = re.search(r'<source type="image/avif" srcset="([^"]+)"', _ix.txt)
            if not _m2 or not _avif or _m2.group(1) != _avif.group(1) or 'imagesizes="560px"' not in _pm['(min-width: 860.02px)']:
                E('index.html : préchargement large du portrait ≠ source AVIF large (mêmes candidats, 560px)')
    # ---- TECH21BF-2026-09-16 : text-wrap — le bloc existe une fois, en fin de feuille, avec ses deux règles
    _bf = css_txt.count('TECH21BF-2026-09-16')
    if _bf != 1: E(f'main.css : bloc TECH21BF (text-wrap) attendu une fois, trouvé {_bf}')
    else:
        _bft = css_txt[css_txt.index('TECH21BF-2026-09-16'):]
        if 'h1, h2, h3, h4 {\n    text-wrap: balance;\n}' not in _bft: E('main.css : règle « h1, h2, h3, h4 { text-wrap: balance } » du bloc TECH21BF absente ou modifiée')
        if 'main p, main li, main dd {\n    text-wrap: pretty;\n}' not in _bft: E('main.css : règle « main p, main li, main dd { text-wrap: pretty } » du bloc TECH21BF absente ou modifiée')
    # ---- TECH21BG-2026-09-16 : nom accessible des boutons Doctolib — tout span.btn-more commence par un espace ; la marge est annulée
    for name, pg in pages.items():
        _bad = len(re.findall(r'<span class="btn-more">[^\s<]', pg.txt))
        if _bad: E(f'{name} : {_bad} <span class="btn-more"> sans espace en tête (nom accessible « rendez-voussur Doctolib ») — TECH21BG')
    # ---- TECH70O-2026-12-31 : même règle pour « Appeler le cabinet » et la rangée de liens .cta-links. L'écart visible vient du CSS ; sans espace
    # dans le HTML, les robots, les assistants et la copie du texte lisent « Appelerle cabinet » et « horairesVenir de Paris »
    for name, pg in pages.items():
        _bad = len(re.findall(r'[^\s>]<span class="lbl-more">[^\s<]', pg.txt))
        if _bad: E(f'{name} : {_bad} <span class="lbl-more"> collé au mot précédent (« Appelerle cabinet ») — TECH70O')
        _bad = sum(x.count('</a><a') for x in re.findall(r'<p class="[^"]*\bcta-links\b[^"]*">(.*?)</p>', pg.txt, re.S))
        if _bad: E(f'{name} : {_bad} lien(s) de la rangée .cta-links collés l’un à l’autre, sans espace dans le HTML — TECH70O')
    _bg = css_txt.count('TECH21BG-2026-09-16')
    if _bg != 1: E(f'main.css : bloc TECH21BG (nom accessible des boutons Doctolib) attendu une fois, trouvé {_bg}')
    else:
        _bgt = css_txt[css_txt.index('TECH21BG-2026-09-16'):]
        if 'article.pathology-content .cta-block .btn-more {\n    margin-left: 0;\n}' not in _bgt: E('main.css : règle « .cta-block .btn-more { margin-left: 0 } » du bloc TECH21BG absente ou modifiée')
        if 'body.page-pathologies .hub-cta .btn-rdv .btn-more {\n    margin-left: 4px;\n}' not in _bgt: E('main.css : règle « .hub-cta .btn-rdv .btn-more { margin-left: 4px } » du bloc TECH21BG absente ou modifiée')
    # ---- TECH21BH-2026-09-16 : les .key-facts sans .key-fact sont en flux normal (règle en fin de feuille) ; aucun lien de sommaire (.toc-list)
    # ne contient d'élément en ligne hors d'un <span> englobant (le lien est un conteneur flex : l'élément se détacherait)
    _bh = css_txt.count('TECH21BH-2026-09-16')
    if _bh != 1: E(f'main.css : bloc TECH21BH (blocs h3 + p hors de la grille des chiffres clés) attendu une fois, trouvé {_bh}')
    else:
        _bht = css_txt[css_txt.index('TECH21BH-2026-09-16'):]
        for _r, _l in (('.key-facts:not(:has(.key-fact)) {\n    display: block;\n}', 'display: block'), ('div.key-facts:not(:has(.key-fact)) {\n    margin: 0;\n}', 'margin: 0'), ('.key-facts:not(:has(.key-fact)) :is(p, li) {\n    max-width: 42em;\n}', 'max-width: 42em')):
            if _r not in _bht: E(f'main.css : règle « .key-facts:not(:has(.key-fact)) … {_l} » du bloc TECH21BH absente ou modifiée')
    for name, pg in pages.items():
        _toc = re.search(r'<ol class="toc-list">(.*?)</ol>', pg.txt, re.S)
        if _toc:
            for _a in re.findall(r'<a href="#[^"]*">(.*?)</a>', _toc.group(1), re.S):
                if '<' in _a and not (_a.startswith('<span>') and _a.endswith('</span>') and _a.count('<span>') == 1):
                    E(f'{name} : entrée de sommaire avec un élément en ligne hors <span> englobant (le lien est flex : l’élément se détache) « {_a[:60]} » — TECH21BH')
    # ---- TECH22BI-2026-09-17 : l'attente IndexNow accepte la version la plus récente de la page sur origin/main (pushs en rafale :
    # Netlify ne sert jamais un commit intermédiaire — runs #2 et #5 du 16/09 en échec)
    _ix = open(os.path.join(root, '_tests/indexnow_submit.py'), encoding='utf-8').read() if exists('_tests/indexnow_submit.py') else ''
    if 'TECH22BI-2026-09-17' not in _ix or 'def latest_blob(' not in _ix or "f'{remote}/{branch}:' + html_name" not in _ix or 'want = {local} | ({latest} if latest else set())' not in _ix:
        E('_tests/indexnow_submit.py : attente robuste aux pushs en rafale (latest_blob, origin/main, TECH22BI) absente ou modifiée')
    # ---- TECH22BK-2026-09-17 : plus de carte « fiche à venir » (les fiches existent) ; toute .pillar-card munie d'un « En savoir plus »
    # est un lien vers une page du site ; plus de règle .pillar-card.soft ; aucun nœud page en inLanguage "fr" (fr-FR partout ; les
    # articles de /publications gardent leur langue)
    if re.search(r'\.pillar-card\.soft\b', re.sub(r'/\*.*?\*/', '', css_txt, flags=re.S)): E('main.css : règle .pillar-card.soft de retour (cartes inertes) — TECH22BK')
    for name, pg in pages.items():
        if re.search(r'fiche à venir|Bientôt en ligne|pillar-card soft', pg.txt, re.I): E(f'{name} : carte « fiche à venir » / « Bientôt en ligne » (les fiches implants existent) — TECH22BK')
        for _m in re.finditer(r'<(a|div) class="pillar-card( [^"]*)?"([^>]*)>(.*?)</\1>', pg.txt, re.S):
            if 'read-more' not in _m.group(4): continue
            _h = re.search(r'href="([^"]+)"', _m.group(3))
            if _m.group(1) != 'a' or not _h: E(f'{name} : .pillar-card avec « En savoir plus » qui n’est pas un lien (<{_m.group(1)}>) — TECH22BK'); continue
            _t = _h.group(1).split('#')[0]
            if _t and not (_t.startswith('/') and exists(_t.lstrip('/') + '.html')): E(f'{name} : .pillar-card vers une page inexistante « {_h.group(1)} » — TECH22BK')
        if re.search(r'^  "inLanguage": "fr",?$', pg.txt, re.M): E(f'{name} : nœud page en "inLanguage": "fr" (attendu "fr-FR" comme les autres pages) — TECH22BK')
    # ---- TECH22BL-2026-09-17 : les cartes pilier (a.pillar-card) ne sont pas soulignées — règle en fin de feuille
    if ':where(body.v9) a.pillar-card {\n    text-decoration: none;\n}' not in css_txt:
        E('main.css : règle « :where(body.v9) a.pillar-card { text-decoration: none } » absente (cartes de /chirurgie-retine soulignées sur toute leur surface) — TECH22BL')
    # ---- TECH22BM-2026-09-17 : la règle « paysage bas » (barre fixe masquée, scroll-padding-bottom 0) ne vise que les écrans tactiles ;
    # un ordinateur zoomé à 200 % (683 × 450) garde sa barre de rendez-vous
    _mq = re.findall(r'@media \(max-width: 64em\) and \(max-height: 30em\) and \(orientation: landscape\)([^{]*)\{', css_txt)
    if len(_mq) < 3 or sum('(pointer: coarse)' in q for q in _mq) != 2 or sum('(pointer: fine)' in q for q in _mq) != 1:
        E(f'main.css : media queries « paysage bas » attendues : 2 avec (pointer: coarse) et 1 avec (pointer: fine), trouvé {[q.strip() for q in _mq]} — TECH22BM')
    # ---- TECH22BN-2026-09-17 : /cataracte lie, dans <main>, la page de l'opération et la fiche cataracte secondaire (maillage du silo)
    if 'cataracte.html' in pages:
        _main = re.search(r'<main\b.*?</main>', pages['cataracte.html'].txt, re.S)
        _body = _main.group(0) if _main else ''
        for _t in ('/chirurgie-cataracte', '/cataracte-secondaire-laser-yag'):
            if not re.search(r'<a [^>]*href="' + re.escape(_t) + r'"', _body): E(f'cataracte.html : aucun lien vers {_t} dans <main> (maillage du silo cataracte) — TECH22BN')
    # ---- TECH69AQ-2026-11-21 : l'accueil au dessin du reste du site (demande du Dr Majoulet du 21/11 : « qu'elle ne fasse pas trop IA »).
    # Remplace les gardes TECH24BO à BS de la facture « cadre double ». (a) Le bloc CSS existe une fois, sans !important, sans seconde
    # police, sans transition de mise en page, sans cuivre écrit en dur. (b) Les marques du gabarit ne reviennent pas : aucune classe
    # hv-* (cadre double, étiquette en pilule, flèche dans un rond, coche) ni majuscules forcées dans le bloc. (c) Accès rapide : deux
    # entrées-liens et l'encadré d'alerte des fiches, avec ses deux boutons, sans cuivre. (d) Spécialités : six lignes-liens dans l'ordre,
    # pictogrammes du graphiste (jamais de SVG dessiné à la place) ; la photo du microscope reste une section à part, hors de tout lien.
    # (e) Points clés : quatre repères, sans pictogramme. (f) Trois en-têtes de section (sur-titre, h2, chapô) aux textes d'avant ;
    # le récit du parcours reste un texte continu.
    _ix = pages['index.html'].txt
    _b23 = re.search(r'ACCUEIL-2026-11-21 \(TECH69AQ\).*?(?=\n/\* TECH24BT|\Z)', css_txt, re.S)
    if css_txt.count('ACCUEIL-2026-11-21 (TECH69AQ)') != 1 or not _b23: E('main.css : bloc ACCUEIL-2026-11-21 (TECH69AQ) absent ou en double')
    else:
        _b = re.sub(r'/\*.*?\*/', '', _b23.group(0), flags=re.S)
        if '!important' in _b: E('main.css : !important dans le bloc de l’accueil — TECH69AQ')
        if 'font-family' in _b: E('main.css : font-family dans le bloc de l’accueil (une seule famille : Montserrat, héritée) — TECH69AQ')
        for _t in re.findall(r'transition:([^;]+);', _b):
            if re.search(r'\b(all|width|height|padding|margin|gap|top|left|right|bottom)\b', _t): E(f'main.css : transition de mise en page dans le bloc de l’accueil « {_t.strip()[:60]} » — TECH69AQ')
        if re.search(r'#9C4B2E|#82391F', _b, re.I): E('main.css : cuivre RDV écrit en dur dans le bloc de l’accueil (var(--cuivre-rdv), réservé au rendez-vous) — TECH69AQ')
        if re.search(r'text-transform:\s*uppercase|letter-spacing:\s*0\.[1-9]', _b): E('main.css : majuscules ou lettres espacées dans le bloc de l’accueil (casse normale, comme le reste du site) — TECH69AQ')
    _hv = sorted(set(re.findall(r'\bhv-[\w-]+', _ix + css_txt)))
    if _hv: E(f'accueil : classes du gabarit « cadre double » encore présentes ({", ".join(_hv[:6])}) — TECH69AQ')
    # TECH70H-2026-12-27 (demande du Dr Majoulet : « la homepage doit être une présentation de ma pratique et un moyen de se rassurer avant une prise
    # de rendez-vous ») : le médecin d'abord. Ordre dicté le 28/12 : portrait et titres, sa pratique, les spécialités, consultation et chirurgie, son
    # parcours et ses diplômes ; puis le bloc, les symptômes et l'urgence, le cabinet. Pas de consignes de soins sur l'accueil (« absolument rien à voir
    # sur une homepage »). La scène « Que voyez-vous ? » reste sur /pathologies ; l'accueil n'en garde qu'un lien.
    if 'Vous rentrez chez vous' in _ix or 'premiere-consultation' in _ix: E('index.html : consignes de soins sur l’accueil (suites, première consultation) — TECH70H')
    _ord = [_ix.find(x) for x in ('id="presentation"', 'class="accueil-pratique"', 'id="specialites"', 'class="accueil-lieux"', 'id="parcours"', 'class="section-espace"', 'class="accueil-gene"', 'id="contact"')]
    if -1 in _ord or _ord != sorted(_ord): E(f'index.html : sections dans un autre ordre que portrait, pratique, spécialités, consultation et chirurgie, parcours, bloc, symptômes, cabinet ({_ord}) — TECH70H')
    # 28/12 : le croquis de la devanture, dans « Ma pratique », est annoncé comme un dessin par son texte de remplacement ; sans légende (demande du Dr Majoulet)
    if not re.search(r'<section class="accueil-pratique".*?<figure class="accueil-croquis">\s*<picture>.*?alt="Croquis [^"]+".*?</picture>\s*</figure>.*?</section>', _ix, re.S): E('index.html : croquis du cabinet absent de « Ma pratique », légendé, ou sans texte de remplacement « Croquis… » — TECH70H')
    if '<vue-patient' in _ix or 'charger.js' in _ix: E('index.html : simulateur sur l’accueil (il présente le médecin ; la scène est sur /pathologies) — TECH70H')
    for _x in ('Je vous accueille au <a href="/ophtalmologue-boulogne-billancourt">cabinet de Boulogne-Billancourt</a> pour des <strong>consultations spécialisées rétine et cataracte</strong>, comme pour le suivi ophtalmologique habituel (les examens complémentaires peuvent être faits le jour même).', 'J’opère la rétine et la cataracte à la <a href="/chirurgien-retine-paris"><strong>Clinique Jouvenet</strong>, à&nbsp;Paris&nbsp;16</a>.', 'Co-fondateur du Cabinet Ophtalife, <strong>Praticien Contractuel à l’hôpital des Quinze-Vingts</strong> (CHNO, service du Pr&nbsp;Baudouin), ancien interne et assistant des Hôpitaux de Paris, certifié FEBO (Board européen) et titulaire du DIU de chirurgie vitréo-rétinienne.', 'Pour une cataracte ou une membrane de la rétine, la décision d’opérer repose sur <strong>votre gêne</strong>, associée à l’examen clinique.'):
        if _x not in _ix: E(f'index.html : paragraphe de présentation modifié ou absent (« {_x[:50]}… ») — TECH70H')
    if re.search(r'\.hero-photo[^{}]*\{[^}]*object-fit:\s*cover', css_txt[css_txt.find('TECH70H-2026-12-27'):]) or 'aspect-ratio: 800 / 919;' not in css_txt: E('main.css : le portrait de l’accueil doit rester entier (proportions du fichier, jamais rogné) — TECH70H')
    if re.search(r'\.ma-pratique-portrait\s*\{[^}]*(object-fit|border-radius:\s*50%)', css_txt): E('main.css : le portrait de « Ma pratique » doit rester entier (ni rond, ni rogné) — TECH70H')
    _acc = re.search(r'<section class="accueil-pratique".*?</section>.*?<section class="accueil-gene" aria-label="Symptômes et urgences">.*?</section>', _ix, re.S)
    if not _acc: E('index.html : sections .accueil-pratique et .accueil-gene introuvables — TECH69AQ')
    else:
        _a = ''.join(re.findall(r'<section class="accueil-(?:pratique|lieux|gene)".*?</section>', _acc.group(0), re.S))
        if re.findall(r'<a class="accueil-entree" href="([^"]+)">', _a) != ['/pathologies#que-voyez-vous']: E('index.html : une seule entrée-lien .accueil-entree attendue : « Que voyez-vous ? » — TECH69AQ')
        if not re.search(r'<div class="alert-urgence accueil-urgence" data-ferme="urgences">.*?<p class="alert-actions">\s*<a class="btn-alert-tel" href="tel:\+33184191166">.*?</a>\s*<a class="btn-alert-rdv" href="/urgences-ophtalmologiques">', _a, re.S):
            E('index.html : encadré d’alerte de l’accueil sans ses deux boutons (appel du cabinet, « Urgences : conduite à tenir ») — TECH69AQ')
        if 'btn-rdv"' in _a or 'btn-doctolib' in _a or 'doctolib.fr' in _a: E('index.html : rendez-vous en ligne dans l’accès rapide (ambre et cuivre ne se côtoient pas) — TECH69AQ')
    _sp = re.search(r'<section id="specialites"[^>]*>(.*?)</section>', _ix, re.S)
    if not _sp: E('index.html : section #specialites introuvable — TECH69AQ')
    else:
        _cards = re.findall(r'<a data-zone="(?:retine|macula|vitre|cristallin|nerf|oeil)" class="accueil-ligne" href="(/[a-z-]+)">(.*?)</a>', _sp.group(1), re.S)
        if [h for h, _ in _cards] != ['/chirurgie-retine', '/dmla', '/injection-intravitreenne', '/chirurgie-cataracte', '/glaucome', '/suivi-corrections-optiques']: E(f'index.html : lignes des spécialités inattendues ({[h for h, _ in _cards]}) — TECH69AQ')
        for _h, _c in _cards:
            _ic = re.search(r'<div class="specialty-icon">(.*?)</div>', _c, re.S)
            if not _ic or '<svg' in _ic.group(1) or not re.search(r'<img src="[A-Za-z-]+-120\.webp" alt="" width="40" height="40"', _ic.group(1)): E(f'index.html : ligne {_h} sans pictogramme du graphiste (image *-120.webp décorative, jamais de SVG dessiné à la place) — TECH69AQ')
            if re.search(r'<img[^>]+(chirurgie-|hero)', _c): E(f'index.html : photo dans la ligne {_h} — les photos restent hors des liens — TECH69AQ')
            if not re.search(r'<h3>[^<]+</h3>\s*<p>[^<]+(?:<br>[^<]+)?</p>\s*<span class="accueil-suite">En savoir plus <svg class="ico"[^>]*aria-hidden="true"', _c): E(f'index.html : ligne {_h} sans intitulé, description et « En savoir plus » — TECH69AQ')
        if 'class="section-espace"' in _sp.group(1): E('index.html : la photo du microscope est dans la section des spécialités — elle reste une section à part — TECH69AQ')
    _ph = re.search(r'<section id="parcours".*?</section>\s*<!-- ===== PHOTO CHIRURGIE ===== -->\s*<div class="section-espace">(.*?)\n</div>', _ix, re.S)
    if not _ph or _ix.count('class="section-espace"') != 1 or _ph.group(1).count('<img ') != 1 or 'class="img-bloc"' not in _ph.group(1) or re.search(r'<a\b', _ph.group(1)): E('index.html : la photo du microscope doit rester une section à part (.section-espace, une image .img-bloc, hors lien), juste après le parcours — TECH69AQ')
    # Consultation et chirurgie (28/12) : deux lieux, chacun son lien, et les quatre points demandés par le Dr Majoulet
    _lx = re.search(r'<section class="accueil-lieux".*?</section>', _ix, re.S); _lx = _lx.group(0) if _lx else ''
    if re.findall(r'<div class="accueil-lieu">\s*<h3><a href="([^"]+)">', _lx) != ['/ophtalmologue-boulogne-billancourt', '/chirurgie-retine']: E('index.html : consultation puis chirurgie attendues dans .accueil-lieux — TECH69AQ')
    for _x in ('OCT sur place', 'en salle dédiée', 'Clinique Jouvenet, à&nbsp;Paris&nbsp;16', '<strong>Secteur 2 conventionné</strong>'):
        if _x not in _lx: E(f'index.html : « {_x} » absent du bloc consultation et chirurgie — TECH69AQ')
    for _sid, _eb, _h2 in (('specialites', 'Consultation &amp; chirurgie', 'Spécialités'), ('parcours', '', 'Formation &amp; expérience'), ('contact', '', 'Informations pratiques')):
        if not re.search(r'<section id="' + _sid + r'" class="accueil-section">\s*<div class="container">\s*<div class="accueil-tete[^"]*">\s*' + (r'<p class="accueil-surtitre">' + re.escape(_eb) + r'</p>\s*' if _eb else '') + r'<h2>' + re.escape(_h2) + r'</h2>\s*<p class="accueil-chapo">[^<]+</p>', _ix): E(f'index.html : en-tête de #{_sid} (sur-titre « {_eb} », h2, chapô) attendu — TECH69AQ')
    if 'class="section-header"' in _ix: E('index.html : ancien en-tête centré .section-header encore présent — TECH69AQ')
    if len(re.findall(r'<p>', re.search(r'<div class="parcours-recit">(.*?)</div>', _ix, re.S).group(1))) < 4: E('index.html : le récit du parcours doit rester un texte continu d’au moins quatre paragraphes — TECH69AQ')
    # ---- TECH67BV-2026-09-21 : libellés centrés — .btn-rdv (flex) centre son contenu, les boutons d'alerte centrent leurs lignes
    _css67bv = re.sub(r'/\*.*?\*/', '', css_txt, flags=re.S)
    if not re.search(r'(?m)^\.btn-rdv\s*\{[^}]*justify-content:\s*center', _css67bv): E('main.css : règle « .btn-rdv { justify-content: center } » absente (libellé plaqué à gauche sur téléphone) — TECH67BV')
    if not re.search(r'(?m)^\.alert-urgence \.alert-actions a\s*\{[^}]*text-align:\s*center', _css67bv): E('main.css : règle « .alert-urgence .alert-actions a { text-align: center } » absente — TECH67BV')
    # ---- TECH67BW-2026-09-21 : aucun sélecteur d'attribut à valeur textuelle de main.css ne reste sans correspondance dans les pages
    #      (le 12/09, l'apostrophe typographique a changé data-label="Ce que c'est" en « c’est » : la règle qui masquait ce libellé
    #      sur téléphone ne visait plus rien — /secheresse-oculaire, tableau des paliers)
    _css67bw = re.sub(r'/\*.*?\*/', '', css_txt, flags=re.S)
    _all67bw = '\n'.join(pg.txt for pg in pages.values())
    for _attr, _val in sorted(set(re.findall(r'\[((?:data|aria)-[a-z-]+)="([^"\]]*)"\]', _css67bw))):
        if _attr in ('aria-expanded', 'aria-current', 'aria-hidden', 'aria-selected', 'aria-pressed'): continue   # états posés par nav.js
        if f'{_attr}="{_val}"' not in _all67bw: E(f'main.css : sélecteur [{_attr}="{_val}"] sans aucune correspondance dans les pages — TECH67BW')
    if 'table.paliers th + td[data-label]::before { content: none; }' not in _css67bw: E('main.css : règle structurelle du tableau des paliers absente — TECH67BW')
    # ---- TECH67BX-2026-09-21 : workflows GitHub — exécuteur figé (ubuntu-latest change d'image sans prévenir : Ubuntu 26 à partir du
    #      19/10/2026) ; actions officielles épinglées par empreinte, en version Node 24 (≥ v5 — état posé par bc89028 le 21/09)
    for _wfp in sorted(glob.glob(os.path.join(root, '.github', 'workflows', '*.yml'))):
        with open(_wfp, encoding='utf-8') as _f: _wf67 = _f.read()
        _wfn = os.path.basename(_wfp)
        for _act, _ref, _ver in re.findall(r'uses:\s*actions/([a-z-]+)@(\S+)(?:\s*#\s*v(\d+))?', _wf67):
            if not re.fullmatch(r'[0-9a-f]{40}', _ref): E(f'.github/workflows/{_wfn} : actions/{_act}@{_ref} n’est pas épinglée par empreinte (40 caractères + commentaire « # vN ») — TECH67BX')
            elif not _ver or int(_ver) < 5: E(f'.github/workflows/{_wfn} : actions/{_act} sans commentaire de version ou antérieure à la v5 (Node 20, retiré des exécuteurs) — TECH67BX')
        if re.search(r'runs-on:\s*ubuntu-latest', _wf67): E(f'.github/workflows/{_wfn} : exécuteur « ubuntu-latest » non figé — TECH67BX')
    # ---- TECH67BY-2026-09-21 : aucune classe morte dans main.css — toute classe d'un sélecteur existe dans l'attribut class d'une page,
    #      dans nav.js ou dans le script en ligne (classes posées par script : js, menu-open, is-open…) ; purge du 21/09 : 15 classes de la
    #      home d'avant le tour 24 (.trust-card, .usp, .specialty-card, .hero-chips…) et du bloc « à venir » de /publications, 10 Ko
    _css67by = re.sub(r'/\*.*?\*/', '', css_txt, flags=re.S)
    _prev67 = None
    while _prev67 != _css67by: _prev67 = _css67by; _css67by = re.sub(r'\{[^{}]*\}', ';', _css67by)   # ne restent que les sélecteurs et les préludes @
    _cls_css67 = set(re.findall(r'\.(-?[_a-zA-Z][\w-]*)', _css67by))
    _cls_html67 = set()
    for pg in pages.values():
        for _m in re.findall(r'\bclass="([^"]*)"', pg.txt): _cls_html67.update(_m.split())
        for _m in re.findall(r'<script\b[^>]*>(.*?)</script>', pg.txt, re.S): _cls_html67.update(re.findall(r'[\w-]+', _m))
    for _js67 in ('nav.js', 'ecoute.js', 'simulateurs/regard.js', 'simulateurs/charger.js'):   # ecoute.js : lecteur de « Écouter la page » (TECH70C) ; regard.js : « Que voyez-vous ? » (TECH70H)
        with open(os.path.join(root, _js67), encoding='utf-8') as _f: _cls_html67.update(re.findall(r'[\w-]+', _f.read()))
    for _c in sorted(_cls_css67 - _cls_html67): E(f'main.css : classe « .{_c} » absente des pages, de nav.js et d’ecoute.js (règle morte à retirer, ou faute de frappe) — TECH67BY')
    # ---- TECH67BZ-2026-09-21 : bloc « rendez-vous » des fiches — un paragraphe .cta-alt de plusieurs liens est une rangée .cta-links (sans <br> ni
    #      séparateur : chaque lien a sa zone de 44 px), et le numéro de téléphone reste la dernière ligne du bloc
    def _div_inner67(txt, start):
        depth, i = 0, start
        for m in re.finditer(r'<(/?)div\b', txt[start:]):
            depth += -1 if m.group(1) else 1
            if depth == 0: return txt[start:start + m.start()]
        return txt[start:]
    for name, pg in pages.items():
        for _m in re.finditer(r'<div class="cta-block[^"]*"', pg.txt):
            _blk = _div_inner67(pg.txt, _m.start())
            _alts = re.findall(r'<p class="(cta-alt[^"]*)">(.*?)</p>', _blk, re.S)
            for _cls, _inner in _alts:
                _n = len(re.findall(r'<a\b', _inner))
                if _n > 1 and 'cta-links' not in _cls.split(): E(f'{name} : paragraphe .cta-alt de {_n} liens sans la classe cta-links (zones de toucher superposées) — TECH67BZ')
                if 'cta-links' in _cls.split() and ('<br' in _inner or '·' in _inner): E(f'{name} : rangée .cta-links avec <br> ou séparateur « · » — TECH67BZ')
            _tel = [i for i, (_c, _i) in enumerate(_alts) if 'href="tel:' in _i]
            if _tel and _tel[-1] != len(_alts) - 1: E(f'{name} : dans le bloc rendez-vous, la ligne du téléphone n’est pas la dernière — TECH67BZ')
    _css67bz = re.sub(r'/\*.*?\*/', '', css_txt, flags=re.S)
    if not re.search(r'article\.pathology-content \.cta-block \.cta-links\s*\{[^}]*flex-wrap:\s*wrap', _css67bz): E('main.css : règle .cta-links (rangée qui passe à la ligne) absente — TECH67BZ')
    # ---- TECH69AP-2026-11-21 : le numéro du cabinet ne s'affiche qu'aux heures d'ouverture (demande du Dr Majoulet, 21/11).
    # main.css masque, cabinet fermé, tout lien tel: du cabinet et tout [data-tel-cabinet]. Pour qu'aucune phrase ne reste bancale :
    # (a) un lien d'appel sans classe (numéro écrit dans une phrase) est toujours dans un élément [data-tel-cabinet] ;
    # (b) hors d'un lien d'appel, le numéro n'est écrit que dans un élément [data-tel-cabinet] (pied des frises : masqué à l'écran cabinet
    #     fermé, gardé à l'impression) — les mentions légales exceptées (identification de l'éditeur) ;
    # (c) les numéros des urgences 24h/24 que nav.js affiche à la place sont ceux du bloc [data-urgences-ferme] de /urgences,
    #     qui porte aussi la consigne du 15.
    _num69ap = r'84(?:&nbsp;|\s| )19(?:&nbsp;|\s| )11(?:&nbsp;|\s| )66'
    for name, pg in pages.items():
        _b = pg.txt[pg.txt.find('<body'):]
        _b = re.sub(r'<script\b.*?</script>', '', _b, flags=re.S)
        _hors = re.sub(r'<(span|p)\b[^>]*\bdata-tel-cabinet\b[^>]*>.*?</\1>', '', _b, flags=re.S)
        _nus = re.findall(r'<a href="tel:\+33184191166">', _hors)
        if _nus: E(f'{name} : {len(_nus)} numéro(s) du cabinet dans une phrase, hors de tout élément [data-tel-cabinet] (il resterait une phrase bancale cabinet fermé) — TECH69AP')
        _texte = re.sub(r'<a\b[^>]*href="tel:\+33184191166"[^>]*>.*?</a>', '', _hors, flags=re.S)
        _texte = re.sub(r'\baria-label="[^"]*"', '', _texte)
        if name != 'mentions-legales.html' and re.search(_num69ap, _texte): E(f'{name} : numéro du cabinet écrit hors d’un lien d’appel et hors de tout élément [data-tel-cabinet] (il resterait affiché cabinet fermé) — TECH69AP')
    if not re.search(r'@media screen\s*\{\s*body\.cabinet-ferme a\[href="tel:\+33184191166"\],\s*body\.cabinet-ferme \[data-tel-cabinet\],\s*body\.cabinet-ferme \[data-si-ouvert\]\s*\{\s*display:\s*none !important;', css_txt):
        E('main.css : règle « cabinet fermé » absente (liens d’appel du cabinet, [data-tel-cabinet] et [data-si-ouvert] masqués à l’écran) — TECH69AP')
    _u69ap = pages.get('urgences-ophtalmologiques.html')
    if _u69ap and exists('nav.js'):
        _m = re.search(r'<div data-urgences-ferme hidden>(.*?)</div>', _u69ap.txt, re.S)
        _page = re.findall(r'href="tel:(\+?\d+)"', _m.group(1)) if _m else []
        _nav = open(os.path.join(root, 'nav.js'), encoding='utf-8').read()
        _liste = re.search(r'var URGENCES_PARIS = \[(.*?)\];', _nav, re.S)
        _js = re.findall(r"'(\+33\d{9})'", _liste.group(1)) if _liste else []
        if not _js or _js != [n for n in _page if n != '15']: E(f'nav.js : urgences 24h/24 affichées cabinet fermé ({_js}) différentes de celles de /urgences-ophtalmologiques ({_page}) — TECH69AP')
        if '15' not in _page or "lienTel('15', '15'," not in _nav: E('cabinet fermé : la consigne du 15 manque dans /urgences-ophtalmologiques ou dans nav.js — TECH69AP')
    # (d) Quel encadré d'alerte reçoit quoi, cabinet fermé (relecture du 21/11 : le 15 n'a pas sa place sous un encadré « sous 24-48 h ») :
    #     data-ferme="urgences" sur les encadrés qui portent un signe à examiner le jour même ; data-ferme="rothschild" sur l'OACR
    #     (la Fondation Rothschild seule, sans le 15 : règle du Dr Majoulet) ; rien sur les encadrés « sous 24-48 h ». La liste fait foi.
    # TECH70K-2026-12-28 : « Pluie de points noirs, voile rouge ou noir : examen le jour même » (décision du Dr Majoulet du 28/12 : « Oui, le jour même, partout »).
    # Une phrase qui donne 24-48 h ne cite donc plus la pluie de points noirs, le voile rouge ni les filaments rouges, sauf pour les écarter (« sans pluie de points noirs »).
    for name, pg in pages.items():
        _tx = re.sub(r'<(script|style|svg)\b.*?</\1>', ' ', pg.txt, flags=re.S)
        _tx = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'</?(?:p|li|td|tr|div|h[1-6]|ul|ol|br|figcaption)\b[^>]*>', '\x01', _tx)))
        for _ph in _tx.split('\x01'):
            _ph = re.sub(r'\s+', ' ', _ph)
            for _s in re.split(r'(?<=[.!?])\s', _ph):
                if re.search(r'24\s*(?:-|à)\s*48', _s) and re.search(r'(?<!sans )(?:pluie|nuée) (?:soudaine )?de|voile rouge|filaments rouges|brouillard rouge', _s, re.I) and 'jour même' not in _s: E(f'{name} : pluie de points noirs ou voile rouge « sous 24-48 h » — c’est le jour même (TECH70K) : {_s[:90]}')
                # TECH70L-2026-12-28 : œil rouge et douloureux avec vision qui baisse ou lumière insupportable : le jour même, partout (décision du 28/12) ;
                # la crise de glaucome (halos, nausées) garde « sous 6 heures ».
                if re.search(r'24\s*(?:-|à)\s*(?:48|72)|<\s*24|dans la journée', _s) and re.search(r'rouge(?! peu douloureux).{0,40}doulou|uvéite|kératite|sclérite|lumière.{0,12}insupportable', _s, re.I): E(f'{name} : œil rouge et douloureux sous 24-48 h ou « dans la journée » — c’est le jour même (TECH70L) : {_s[:90]}')
                # TECH70P-2026-12-31, réponses du Dr Majoulet du 31/12 : halos avec œil rouge, sous 6 heures partout ; sans maladie connue, un contrôle tous les 2 ans dès 40 ans,
                # puis chaque année à partir de 50 ans ; après dilatation, vision floue 1 à 3 heures ; métier de nuit : implant monofocal ; après une cataracte, coque la nuit une semaine.
                if re.search(r'halos', _s, re.I) and 'œil rouge' in _s.lower() and 'jour même' in _s and '6 h' not in _s: E(f'{name} : halos avec œil rouge « le jour même » — c’est sous 6 heures (TECH70P) : {_s[:90]}')
                if re.search(r'tous les 1 à 2 ans|(?:après|dès|à partir de) (?:50-)?(?:55|60) ans', _s, re.I) and re.search(r'fond d’œil|dépistage|contrôle|tous les ans|chaque année', _s): E(f'{name} : rythme des contrôles (tous les 2 ans dès 40 ans, chaque année à partir de 50 ans) — TECH70P : {_s[:90]}')
                if re.search(r'\b3\s*(?:-|à)\s*[46] heures', _s) and re.search(r'dilat|condui[srt]|floue', _s): E(f'{name} : durée après dilatation (1 à 3 heures) — TECH70P : {_s[:90]}')
                if re.search(r'EDOF.{0,30}préférable|coque.{0,40}(?:premi(?:er|ère)s? (?:jours|nuits)|5 à 7 nuits)', _s, re.I): E(f'{name} : implant pour un métier de nuit (monofocal) ou coque après une cataracte (une semaine) — TECH70P : {_s[:90]}')
    _FERME69AP = {'baisse-brutale-vision': 'urgences', 'dechirure-retine-corps-flottants': 'urgences', 'decollement-posterieur-vitre': 'urgences',
                  'decollement-retine': 'urgences', 'flashs-phosphenes-myodesopsies': 'urgences', '404': 'urgences', 'pathologies': 'urgences',
                  'cataracte': 'urgences', 'myopie-forte': 'urgences', 'luxation-cristallin-implant': 'urgences', 'chirurgie-retine': 'urgences',
                  'neovaisseaux-choroidiens-myope-fort': 'urgences', 'rupture-membrane-bruch': 'urgences', 'hemorragie-prepapillaire': 'urgences', 'hemorragie-intravitreenne': 'urgences', 'episclerite': 'urgences', 'daltonisme': 'urgences', 'secheresse-oculaire': 'urgences', 'index': 'urgences', 'apres-operation': 'urgences', 'vitrectomie': 'urgences',
                  'trou-maculaire': 'urgences', 'membrane-epiretinienne': 'urgences', 'chirurgie-cataracte': 'urgences', 'implants-monofocaux': 'urgences', 'implants-toriques': 'urgences', 'implants-multifocaux': 'urgences',
                  'occlusion-artere-centrale-retine': 'rothschild'}
    for name, pg in pages.items():
        _vus = re.findall(r'<(?:div|section) class="alert-urgence[^"]*" data-ferme="([a-z]+)"', pg.txt)
        _slug = name[:-5]
        _att = _FERME69AP.get(_slug)
        if _slug == 'index' and 'class="alert-urgence' not in pg.txt: _att = None   # accueil d'avant la refonte : pas d'encadré d'alerte
        if _vus != ([_att] if _att else []): E(f'{name} : data-ferme des encadrés d’alerte = {_vus}, attendu {[_att] if _att else []} (un seul encadré par page, selon la liste) — TECH69AP')
        if re.search(r'\bdata-ferme="(?!urgences"|rothschild")', pg.txt): E(f'{name} : valeur de data-ferme inconnue de nav.js — TECH69AP')
    if exists('nav.js'):
        _nav2 = open(os.path.join(root, 'nav.js'), encoding='utf-8').read()
        if ".alert-urgence[data-ferme]" not in _nav2 or "mode === 'rothschild'" not in _nav2: E('nav.js : le bloc « cabinet fermé » ne suit plus data-ferme (urgences ou rothschild) — TECH69AP')
        # ---- TECH69AT-2026-12-01 : cabinet fermé, le site le dit — « Cabinet actuellement fermé » (demande du Dr Majoulet, 01/12 :
        # « préciser cabinet actuellement fermé »). Le numéro ne disparaît plus sans explication : la mention le remplace dans le bandeau
        # et dans le menu mobile de chaque page, et ouvre le bloc des urgences 24h/24 (nav.js, /urgences). Masquée par l'attribut hidden
        # tant que nav.js n'a pas constaté la fermeture : sans JavaScript, le numéro et les horaires restent seuls.
        # TECH69BA-2026-12-12 : la mention n'est plus écrite dans les pages (Google l'affichait dans ses résultats, à toute heure, et les
        # robots qui n'exécutent pas JavaScript la lisaient comme un fait). nav.js la pose dans des éléments vides [data-mention-ferme],
        # qui portent data-nosnippet dès le HTML (attribut valable sur div, span et section seulement) ou dont le parent le porte.
        if "var CABINET_FERME = 'Cabinet actuellement fermé';" not in _nav2 or "fort.textContent = CABINET_FERME + '.';" not in _nav2: E('nav.js : le bloc des urgences 24h/24 ne commence plus par « Cabinet actuellement fermé. » — TECH69AT')
        if "bloc.setAttribute('data-nosnippet', '')" not in _nav2: E('nav.js : bloc des urgences 24h/24 créé sans data-nosnippet (Google citerait « Cabinet actuellement fermé » à toute heure) — TECH69BA')
        # de 1000 à 1059 px, la mention du bandeau est masquée : plus longue que le numéro, elle renverrait le message d'urgence sur deux lignes
        if not re.search(r'@media \(min-width: 62\.5em\) and \(max-width: 66\.1875em\)\s*\{\s*\.topbar-info \[data-si-ferme\]\s*\{\s*display:\s*none !important;', css_txt): E('main.css : mention « Cabinet actuellement fermé » du bandeau non masquée de 1000 à 1059 px (message d’urgence sur deux lignes) — TECH69AT')
        for name, pg in pages.items():
            if '</span><span data-si-ferme data-nosnippet data-mention-ferme="bandeau" hidden></span>37 rue' not in pg.txt: E(f'{name} : bandeau sans l’emplacement de la mention « Cabinet actuellement fermé » à la place du numéro — TECH69AT')
            if '<p class="drawer-horaires"><span data-si-ferme data-nosnippet data-mention-ferme="menu" hidden></span><span data-si-ouvert>Cabinet ouvert</span> du lundi' not in pg.txt: E(f'{name} : menu mobile sans l’emplacement de la mention « Cabinet actuellement fermé » devant les horaires — TECH69AT')
            if re.search(r'actuellement\s+ferm(?:é|&eacute;)', pg.txt): E(f'{name} : « actuellement fermé » écrit dans la page (Google et les assistants le citeraient à toute heure) — nav.js le pose, TECH69BA')
            for _m in re.finditer(r'<(\w+)\b[^>]*\bdata-nosnippet\b', pg.txt):
                if _m.group(1) not in ('div', 'span', 'section'): E(f'{name} : data-nosnippet sur <{_m.group(1)}> (ignoré par Google : div, span ou section seulement) — TECH69BA')
            for _m in re.finditer(r'(<span data-nosnippet>)?<(\w+)([^>]*)\bdata-mention-ferme="([a-z]+)"([^>]*)>([^<]*)</', pg.txt):
                if not _m.group(1) and 'data-nosnippet' not in _m.group(3) + _m.group(5): E(f'{name} : [data-mention-ferme="{_m.group(4)}"] sans data-nosnippet — TECH69BA')
                if _m.group(6).strip(): E(f'{name} : [data-mention-ferme="{_m.group(4)}"] non vide dans le HTML — TECH69BA')
                if not re.search(r'\b' + _m.group(4) + r': CABINET_FERME', _nav2): E(f'nav.js : texte de la mention « {_m.group(4)} » absent — TECH69BA')
            if re.search(r'Cabinet fermé\s*\.', re.sub(r'<script\b.*?</script>', '', pg.txt, flags=re.S)): E(f'{name} : « Cabinet fermé. » sans « actuellement » — TECH69AT')
    # ---- TECH69BB-2026-12-12 : le texte d'un schéma n'est écrit qu'une fois dans la page. Le <title> et le <desc> du SVG répétaient la
    # légende (Google les lisait à la suite, au milieu des étiquettes). Un schéma décrit par sa <figcaption> est décoratif (aria-hidden) ;
    # si la légende ne dit pas tout, la description reste en attribut (role="img" + aria-label), jamais en texte.
    for name, pg in pages.items():
        for _m in re.finditer(r'<svg class="schema-svg"[^>]*>', pg.txt):
            _bloc = pg.txt[_m.start():pg.txt.find('</svg>', _m.end()) + 6]
            if re.search(r'<(?:title|desc)\b', _bloc): E(f'{name} : schéma avec <title> ou <desc> (texte en double avec la légende) — TECH69BB')
            if 'aria-hidden="true"' in _m.group(0):
                if not re.match(r'\s*<figcaption\b[^>]*>\s*\S', pg.txt[_m.start() + len(_bloc):]): E(f'{name} : schéma masqué aux lecteurs d’écran sans légende juste après — TECH69BB')
            elif not re.search(r'role="img"[^>]*aria-label="[^"]{20,}"', _m.group(0)): E(f'{name} : schéma ni décoratif (aria-hidden) ni décrit (role="img" + aria-label) — TECH69BB')
    # ---- TECH70R-2026-12-31 : schémas affichés en image, avec le filigrane du cabinet (_tests/schemas_images.py), pour Google Images. Chacun
    # garde son original vectoriel, une description, le chargement différé et sa légende.
    for name, pg in pages.items():
        for _m in re.finditer(r'<img [^>]*src="/img/schema-([^"]*)"[^>]*>', pg.txt):
            _o = re.fullmatch(r'([a-z0-9-]+)-\d+\.jpg', _m.group(1))
            if not _o or not os.path.isfile(os.path.join(root, '_tests/schemas', _o.group(1) + '.svg')): E(f'{name} : schéma en image sans original dans _tests/schemas/ ({_m.group(1)}) — TECH70R')
            if 'class="schema-svg"' not in _m.group(0) or 'loading="lazy"' not in _m.group(0) or not re.search(r'alt="[^"]{20,}"', _m.group(0)): E(f'{name} : schéma en image sans classe, description ou chargement différé ({_m.group(1)}) — TECH70R')
            if not re.match(r'\s*</picture>\s*<figcaption\b[^>]*>\s*\S', pg.txt[_m.end():]): E(f'{name} : schéma en image sans légende juste après ({_m.group(1)}) — TECH70R')
    # ---- TECH70A-2026-12-26 : après une opération, la même consigne sur toutes les fiches de chirurgie. Neuf fiches ne donnaient aucun
    # signe d'alerte ; chacune porte la phrase ci-dessous, mot pour mot, et renvoie à /apres-operation. Le protoxyde d'azote est contre-indiqué
    # tant qu'il reste du gaz ET au moins 3 mois après l'opération (résumé des caractéristiques du produit, ANSM) : jamais l'un sans l'autre.
    _SIGNES70A = ("<strong>Après l’opération, faites-vous examiner immédiatement</strong> si vous avez une douleur forte, qui augmente ou que le paracétamol "
                  "ne calme pas, une baisse brutale de la vision ou une vision moins bonne que le lendemain de l’opération, une rougeur qui apparaît ou qui "
                  "augmente, du pus, un voile noir, des éclairs ou de nouvelles mouches volantes.")
    for _slug in ('vitrectomie', 'trou-maculaire', 'decollement-retine', 'membrane-epiretinienne', 'chirurgie-retine', 'chirurgie-cataracte', 'cataracte',
                  'luxation-cristallin-implant', 'implants-monofocaux', 'implants-toriques', 'implants-multifocaux'):
        _t = pages[_slug + '.html'].txt if _slug + '.html' in pages else ''
        if _t.count(_SIGNES70A) != 1: E(f'{_slug} : signes d’alerte après l’opération absents ou modifiés (même phrase sur toutes les fiches) — TECH70A')
        elif not re.search(r'href="(?:tel:\+33184191166|/urgences-ophtalmologiques)"', _t[_t.index(_SIGNES70A):][:2600]): E(f'{_slug} : signes d’alerte sans dire où aller (cabinet, urgences) — TECH70A')
        if not re.search(r'<(?:article|main)\b.*href="/apres-operation[#"]', _t, re.S): E(f'{_slug} : plus de lien vers /apres-operation dans la fiche — TECH70A')
    # chaque consigne sur le protoxyde d'azote (fiches, carte, simulateur) donne les deux conditions
    _sources70A = [(n, re.sub(r'<script\b.*?</script>', '', pg.txt, flags=re.S)) for n, pg in pages.items()]
    if exists('simulateurs/bulle.js'): _sources70A.append(('simulateurs/bulle.js', open(os.path.join(root, 'simulateurs/bulle.js'), encoding='utf-8').read()))
    for name, _corps in _sources70A:
        _lu = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', _corps).replace('&nbsp;', ' '))
        for _m in re.finditer(r'(?:(?:[Pp]as de|ni) protoxyde d’azote|protoxyde d’azote(?: \([^)]*\))? est contre-indiqué)', _lu):
            if 'au moins 3 mois' not in _lu[_m.start():_m.end() + 150]: E(f'{name} : consigne sur le protoxyde d’azote sans « au moins 3 mois » — TECH70A')
            if not re.search(r'gaz|bulle', _lu[max(0, _m.start() - 230):_m.end() + 150]): E(f'{name} : consigne sur le protoxyde d’azote sans « tant qu’il reste du gaz » — TECH70A')
    if 'apres-operation.html' in pages:
        _t = pages['apres-operation.html'].txt
        for _x in ('class="carte-gaz"', 'data-imprimer-frise', 'tant qu’il reste du gaz, et au moins 3&nbsp;mois après l’opération</strong> <span lang="en">No nitrous oxide (N₂O, “gas and air”) while gas remains, and for at least 3&nbsp;months', 'id="normal-ou-pas"', 'id="reprendre-vos-activites"', 'id="la-bulle-de-gaz"'):
            if _x not in _t: E(f'apres-operation : « {_x} » absent (carte à imprimer, tableaux, bulle de gaz) — TECH70A')
        if re.search(r'<(?:input|form|textarea)\b', _t): E('apres-operation : champ de saisie dans la page (la carte se remplit à la main : aucune donnée de santé collectée) — TECH70A')
    # ---- TECH69BI-2026-12-12 : simulateurs (implants, vision). Chargés en différé par simulateurs/charger.js, sous la même CSP que le reste
    # (aucun puits d'exécution, aucun <style>) ; même ?v= que nav.js ; flou calculé, jamais ctx.filter (ignoré par Safari : toutes les
    # distances paraîtraient nettes) ; conduites à tenir conformes aux règles du site.
    _SIM = {'cataracte': 'iol', 'implants-monofocaux': 'iol', 'implants-multifocaux': 'iol', 'dmla': 'dmla', 'membrane-epiretinienne': 'mer', 'trou-maculaire': 'trou_maculaire',
            'decollement-posterieur-vitre': 'dpv', 'flashs-phosphenes-myodesopsies': 'dpv', 'decollement-retine': 'decollement', 'retinopathie-diabetique': 'diabete', 'pathologies': '', 'apres-operation': 'bulle'}   # /pathologies porte aussi <vue-patient> (TECH70H)
    for name, pg in pages.items():
        _vus = re.findall(r'<(iol-simulator|retinal-vision-simulator|gas-bubble-simulator|vue-patient)(?: pathology="([a-z_]+)")?', pg.txt); _att = _SIM.get(name[:-5])
        if _att is None:
            if _vus or 'simulateurs/charger.js' in pg.txt: E(f'{name} : simulateur non prévu — TECH69BI')
            continue
        if name == 'pathologies.html':
            if [v[0] for v in _vus] != ['vue-patient', 'retinal-vision-simulator']: E(f'{name} : « Que voyez-vous ? » puis la simulation de la vision attendus, trouvé {_vus} — TECH70H')
            _vus = _vus[1:]
        if len(_vus) != 1 or (_att == 'iol') != (_vus[0][0] == 'iol-simulator') or (_att == 'bulle') != (_vus[0][0] == 'gas-bubble-simulator') or (_att not in ('iol', 'bulle') and _vus[0][1] != _att): E(f'{name} : simulateur attendu « {_att or "toutes les maladies"} », trouvé {_vus} — TECH69BI')
        _v = re.search(r'/nav\.js\?v=([^"]+)"', pg.txt)
        if not _v or f'<script type="module" src="/simulateurs/charger.js?v={_v.group(1)}"></script>' not in pg.txt: E(f'{name} : charger.js absent ou d’une autre version que nav.js — TECH69BI')
    for _f in ('charger.js', 'outils.js', 'implants.js', 'vision.js', 'bulle.js', 'regard.js'):
        if not exists('simulateurs/' + _f): E(f'simulateurs/{_f} absent — TECH69BI'); continue
        _s = re.sub(r'/\*.*?\*/|(?<![:\w])//[^\n]*', '', open(os.path.join(root, 'simulateurs', _f), encoding='utf-8').read(), flags=re.S)
        for _sink in (r'\.innerHTML', r'\.outerHTML', r'insertAdjacentHTML', r'\bsrcdoc\b', r'\beval\s*\(', r'new\s+Function', r'document\.write', r"createElement\('style'\)", r'\.filter\s*=', r'\.style\b'):
            if re.search(_sink, _s): E(f'simulateurs/{_f} : « {_sink} » interdit (CSP, Trusted Types ou flou ignoré par Safari) — TECH69BI')
        for _mot in ('24/7', 'meilleur', 'optimal', 'garanti', '€'):
            if _mot in _s: E(f'simulateurs/{_f} : « {_mot} » (déontologie, ou montant hors de cabinet.json) — TECH69BI')
    if exists('simulateurs/vision.js'):
        _s = open(os.path.join(root, 'simulateurs/vision.js'), encoding='utf-8').read()
        for _m, _d in (('dmla', '24-48 h'), ('mer', '24-48 h'), ('trou_maculaire', '24-48 h'), ('dpv', '24-48 h'), ('dpv', 'le jour même'), ('decollement', 'le jour même'), ('diabete', 'le jour même')):
            _b = re.search(r'\n    ' + _m + r': \{(.*?)\n    \}', _s, re.S)
            if not _b or _d not in re.search(r"conduite: '(.*?)',", _b.group(1)).group(1): E(f'simulateurs/vision.js : conduite à tenir « {_m} » sans « {_d} » — TECH69BI')
    if not re.search(r'^/simulateurs/\*\n  Cache-Control: public, max-age=31536000, immutable', headers, re.M): E('_headers : cache de /simulateurs/* absent — TECH69BI')
    # ---- TECH69BH-2026-12-12 : fin de fiche dans le même ordre partout (auteur et révision médicale, rendez-vous, pour aller plus loin) et
    # mêmes intitulés, sur le modèle de /dmla et /episclerite. Contact, /le-dr-majoulet et les deux pages de lieu ne sont pas des fiches.
    for name, pg in pages.items():
        if 'class="pathology-content' not in pg.txt or name in ('contact.html', 'le-dr-majoulet.html', 'ophtalmologue-boulogne-billancourt.html', 'chirurgien-retine-paris.html'): continue
        _art = pg.txt[pg.txt.find('class="pathology-content'):]
        _pos = [_art.find(x) for x in ('class="eeat-block', 'class="cta-block', 'class="related-pathologies')]
        if -1 not in _pos and _pos != sorted(_pos): E(f'{name} : fin de fiche dans un autre ordre que « auteur, rendez-vous, pour aller plus loin » — TECH69BH')
        for _m in re.finditer(r'<h[23][^>]*>\s*(L’essentiel en 30(?:&nbsp;| )secondes|Questions fréquentes des patients|Pages liées|Pages associées|À propos de cette (?:page|fiche))\s*</h[23]>', _art):
            E(f'{name} : intertitre « {html.unescape(_m.group(1))} » hors du gabarit commun — TECH69BH')
    # ---- TECH69BE-2026-12-12 : les deux entrées par symptôme (menu de chaque page, « Que voyez-vous ? » de /pathologies) commencent par les signes à examiner le jour même,
    # « baisse brutale de la vision » comprise : sans elle, un patient n'y trouvait que la baisse progressive, et partait vers la cataracte.
    for name, pg in pages.items():
        _p = re.search(r'id="mega-symptomes">(.*?)</ul>', pg.txt, re.S)
        _un = re.search(r'<li><a href="([^"]+)">(.*?)</a></li>', _p.group(1), re.S) if _p else None
        if not _un or _un.group(1) != '/urgences-ophtalmologiques' or not all(x in _un.group(2) for x in ('Voile noir', 'baisse brutale de la vision', 'le jour même')): E(f'{name} : le menu « Symptômes » ne commence pas par « Voile noir, rideau, baisse brutale de la vision : le jour même » → /urgences-ophtalmologiques — TECH69BE')
    _s = re.search(r'<section class="vue" aria-labelledby="que-voyez-vous">(.*?)</section>', pages['pathologies.html'].txt, re.S)
    if not _s or not re.search(r'<ul role="list">\s*<li data-vue="decollement"[^>]*><a href="/urgences-ophtalmologiques"><span class="signe">[^<]*Voile noir[^<]*baisse brutale de la vision</span>', _s.group(1)): E('pathologies.html : « Que voyez-vous ? » ne commence pas par « Voile noir, rideau ou baisse brutale de la vision » — TECH69BE')
    # ---- TECH69BG-2026-12-12 : une image de partage par page (titre, accroche, schéma de la fiche, signature) ; l'accueil et /le-dr-majoulet
    # gardent le portrait. Le nom du fichier suit le contenu : un schéma ou un titre modifié demande une nouvelle image.
    for _e in images_partage.controle(root): E(f'{_e} — TECH69BG (python3 _tests/images_partage.py --write)')
    for _f in glob.glob(os.path.join(root, 'img/partage/*.jpg')):
        if _jpeg_size(_f) != (1200, 630): E(f'img/partage/{os.path.basename(_f)} : 1200 × 630 attendu — TECH69BG')
    # ---- TECH69BF-2026-12-12 : confort de lecture (A, A+, A++, contraste) : une barre par page, quatre boutons, le choix relu par le script
    # du <head> (trois classes admises) avant le premier affichage, et les classes correspondantes dans main.css.
    for name, pg in pages.items():
        _b = re.findall(r'<div class="confort(?: confort--clair)?(?: confort--menu)?" role="group" aria-label="[^"]+">(.*?)</div>', pg.txt, re.S)
        if len(_b) != 2 or 'confort--menu' not in pg.txt or any(re.findall(r'data-texte="(\d)"', x) != ['1', '2', '3'] or 'data-contraste' not in x for x in _b): E(f'{name} : barre « Confort de lecture » absente ou incomplète — TECH69BF')
        if "localStorage.getItem('confort')" not in pg.txt or '/^(texte-2|texte-3|contraste)$/' not in pg.txt: E(f'{name} : le script du <head> ne repose plus le confort de lecture (flash au chargement) — TECH69BF')
    for _c in ('html.texte-2 {', 'html.texte-3 {', 'html.contraste {'):
        if _c not in css_txt: E(f'main.css : règle « {_c.strip(" {")} » absente — TECH69BF')
    if 'Confort de lecture' not in pages['confidentialite.html'].txt: E('confidentialite.html : le choix gardé dans le navigateur (confort de lecture) n’est plus mentionné — TECH69BF')
    # ---- TECH70C-2026-12-26 : « Écouter la page » sur chaque fiche en français (ecoute.js), même version que nav.js ; voix de l'appareil seulement,
    #      sinon Chrome et Edge peuvent envoyer le texte à Google ou à Microsoft (localService) ; lecteur éprouvé par ecoute.mjs.
    #      Pas sur /urgences-ophtalmologiques : sur téléphone, le bouton repousse les numéros 24h/24 hors du premier écran (TECH69AM).
    _js = open(os.path.join(root, 'ecoute.js'), encoding='utf-8').read() if exists('ecoute.js') else ''
    for _x in ('v.localService &&', "addEventListener('pagehide'", 'prefers-reduced-motion'):
        if _x not in _js: E(f'ecoute.js : « {_x} » absent — TECH70C')
    if re.search(r'innerHTML|insertAdjacentHTML|\.style\b|fetch\(|XMLHttpRequest|sendBeacon', _js): E('ecoute.js : écriture de HTML, style en ligne ou envoi de données — TECH70C')
    for name, pg in pages.items():
        _v = re.search(r'src="/nav\.js\?v=(\w+)"', pg.txt)
        _attendu = '<article class="pathology-content">' in pg.txt and name not in ('en.html', 'urgences-ophtalmologiques.html')
        if (pg.txt.count('data-ecouter') == 1 and _v and pg.txt.count(f'<script type="module" src="/ecoute.js?v={_v.group(1)}"></script>') == 1) != _attendu:
            E(f'{name} : bouton « Écouter la page » ' + ('absent, en double ou script d’une autre version' if _attendu else 'non prévu ici') + ' — TECH70C')
    if 'Écouter la page' not in pages['confidentialite.html'].txt: E('confidentialite.html : « Écouter la page » n’est plus expliqué — TECH70C')
    # TECH69AR-2026-11-22 : sur téléphone, les tableaux des fiches s'empilent (table.empile) ; chaque cellule après la première porte
    # le nom de sa colonne (data-label), sans quoi la valeur s'afficherait sans son intitulé. Les paliers de /secheresse-oculaire gardent leur règle.
    for _n, _pg in pages.items():
        if _n in ('confidentialite.html', 'mentions-legales.html'): continue
        for _tab in re.finditer(r'<table([^>]*)>(.*?)</table>', _pg.txt, re.S):
            _cls = re.search(r'class="([^"]*)"', _tab.group(1))
            _cls = _cls.group(1).split() if _cls else []
            if 'paliers' in _cls: continue
            if 'empile' not in _cls: E(f'{_n} : tableau sans la classe empile (illisible sur téléphone) — TECH69AR'); continue
            _th = re.search(r'<thead>(.*?)</thead>', _tab.group(2), re.S)
            _cols = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<th[^>]*>(.*?)</th>', _th.group(1), re.S)] if _th else []
            for _tr in re.findall(r'<tr>(.*?)</tr>', _tab.group(2).split('</thead>')[-1], re.S):
                if re.findall(r'<td(?: data-label="([^"]*)")?>', _tr) != [''] + _cols[1:]:
                    E(f'{_n} : ligne de tableau dont les data-label ne suivent pas les colonnes {_cols} — TECH69AR'); break
    if 'FINITIONS-FICHES-2026-11-22 (TECH69AR)' not in css_txt or 'table.empile td[data-label]::before' not in css_txt: E('main.css : bloc TECH69AR (tableaux empilés sur téléphone) absent — TECH69AR')
    # TECH69AS-2026-11-22 (maquette du gabarit des fiches, révisée après la relecture indépendante) : « En bref » à quatre réponses,
    # trois questions puis « Ce que je fais » ; un seul « Ma pratique » par fiche (section.ma-pratique#ma-pratique), qui ne contient
    # que la liste validée (pas de volet, pas de « Principes techniques ») ; volets bien formés (titre en premier) ; sur les fiches
    # au gabarit, les sections repliées du second étage viennent après la FAQ et gardent leur h2 et leur ancre.
    for _n, _pg in pages.items():
        _t = _pg.txt
        for _eb in re.findall(r'<aside class="enbref enbref--reponses"[^>]*>(.*?)</aside>', _t, re.S):
            _dts = [html.unescape(d) for d in re.findall(r'<dt>(.*?)</dt>', _eb, re.S)]
            if len(_dts) != 4 or not all(d.endswith('\u00a0?') for d in _dts[:3]) or not _dts[3].startswith('Ce que je fais'):
                E(f'{_n} : « En bref » aux libellés {_dts} (trois questions puis « Ce que je fais ») — TECH69AS')
            if len(re.findall(r'<dd>', _eb)) != 4: E(f'{_n} : « En bref » sans une réponse par question — TECH69AS')
        _mp = re.findall(r'<section class="ma-pratique".*?</section>', _t, re.S)
        if len(_mp) > 1: E(f'{_n} : {len(_mp)} blocs « Ma pratique » (un seul par fiche) — TECH69AS')
        if _mp:
            if not re.search(r'<section class="ma-pratique" id="ma-pratique" aria-labelledby="ma-pratique-titre">\s*<h3 class="ma-pratique-titre" id="ma-pratique-titre"><svg[^>]*aria-hidden="true"[^>]*>.*?</svg>Ma pratique</h3>', _t, re.S):
                E(f'{_n} : bloc « Ma pratique » mal formé (section#ma-pratique, titre h3 précédé du trait décoratif masqué) — TECH69AS')
            if 'class="volet"' in _mp[0] or 'Principes techniques' in _mp[0]: E(f'{_n} : « Ma pratique » contient autre chose que la liste validée — TECH69AS')
            if re.search(r'forme-box--chir">\s*<h3[^>]*>Ma pratique</h3>', _t): E(f'{_n} : ancien encadré « Ma pratique » resté à côté du nouveau — TECH69AS')
        if _t.count('<div class="volet">') != len(re.findall(r'<div class="volet">\s*<h[234] class="volet-titre"[^>]*>[^<]', _t)):
            E(f'{_n} : volet dont le premier élément n’est pas son titre (.volet-titre) — TECH69AS')
        _faq = re.search(r'<h2 id="(questions-frequentes[a-z-]*)"', _t)
        for _v in re.finditer(r'<div class="volet">\s*<h2 class="volet-titre" id="([^"]+)"', _t):
            if not _faq or _v.start() < _faq.start(): E(f'{_n} : section repliée #{_v.group(1)} avant la FAQ (le second étage vient après) — TECH69AS')
    if 'GABARIT-FICHES-2026-11-22 (TECH69AS)' not in css_txt: E('main.css : bloc TECH69AS (gabarit des fiches) absent — TECH69AS')
    if exists('nav.js') and "querySelectorAll('.volet')" not in open(os.path.join(root, 'nav.js'), encoding='utf-8').read(): E('nav.js : volets TECH69AS absents — TECH69AS')
    # ---- TECH69AU-2026-12-01 : page « Chirurgien de la rétine à Paris » (priorité donnée à Paris par le Dr Majoulet, 01/12).
    # Ses réponses du 01/12 : à la Clinique Jouvenet il opère et ne consulte pas ; le cabinet est à Boulogne (métro Marcel
    # Sembat et Boulogne-Jean Jaurès). Les Quinze-Vingts ne sont plus présentés comme lieu de consultation (TECH69AX). La page ne doit jamais
    # laisser croire que le cabinet est dans Paris, ni qu'il consulte à la clinique.
    _paris = pages.get('chirurgien-retine-paris.html')
    if _paris:
        for _phrase in ('Il n’y a pas de consultation à la clinique.', 'Il ne consulte pas à la Clinique Jouvenet.',
                        'à Boulogne-Billancourt, commune voisine du 16<sup>e</sup> arrondissement'):
            if _phrase not in _paris.txt: E(f'chirurgien-retine-paris.html : phrase validée absente (« {_phrase} ») — TECH69AU')
    # ---- TECH70F-2026-12-26 : audit SEO du 26/12. L'accueil est la page que Google montre sur « ophtalmologue boulogne billancourt » : son titre
    # porte le nom complet de la ville (il existe aussi Boulogne-sur-Mer), et la page de Boulogne porte celui du cabinet pour ne pas lui faire concurrence.
    # La page Paris garde le tableau des opérations, tiré des fiches : si une durée ou une position change sur une fiche, la changer aussi ici.
    if 'index.html' in pages and '<title>Dr Alexandre Majoulet | Ophtalmologue à Boulogne-Billancourt</title>' not in pages['index.html'].txt: E('index.html : titre sans « Ophtalmologue à Boulogne-Billancourt » — TECH70F')
    if 'ophtalmologue-boulogne-billancourt.html' in pages and '<title>Cabinet Ophtalife à Boulogne-Billancourt | ' not in pages['ophtalmologue-boulogne-billancourt.html'].txt: E('ophtalmologue-boulogne-billancourt.html : titre qui concurrence l’accueil — TECH70F')
    if _paris:
        _tab = re.search(r'(?s)<table[^>]*aria-labelledby="les-operations-de-la-retine".*?</table>', _paris.txt)
        for _fait, _fiche, _source in (('en général 45&nbsp;minutes', 'decollement-retine.html', r'en général 45(?:&nbsp;| )minutes'), ('en général 48&nbsp;heures', 'decollement-retine.html', r'en général 48(?:&nbsp;| )heures'),
                                       ('environ 40&nbsp;minutes', 'trou-maculaire.html', r'environ 40(?:&nbsp;| )minutes'), ('Pendant 48&nbsp;heures, face vers le bas', 'trou-maculaire.html', r'48(?:&nbsp;| )heures'),
                                       ('30 à 45&nbsp;minutes', 'membrane-epiretinienne.html', r'30 à 45(?:&nbsp;| )minutes'), ('tous les 6&nbsp;mois', 'membrane-epiretinienne.html', r'tous les 6(?:&nbsp;| )mois')):
            if not _tab or _fait not in _tab.group(0): E(f'chirurgien-retine-paris.html : tableau des opérations sans « {_fait} » — TECH70F')
            if _fiche in pages and not re.search(_source, pages[_fiche].txt): E(f'{_fiche} : « {_fait} » n’y est plus, alors que la page Paris le donne — TECH70F')
    for name, pg in pages.items():
        if re.search(r'consult\w*\s+(?:aussi\s+)?à la (?:<strong>)?Clinique Jouvenet', re.sub(r'ne consulte pas à la Clinique Jouvenet', '', pg.txt)):
            E(f'{name} : la page dit qu’il consulte à la Clinique Jouvenet (il y opère, il n’y consulte pas) — TECH69AU')
    # ---- TECH69AX-2026-12-07 : aucune page n'oriente vers une consultation aux Quinze-Vingts (décision du Dr Majoulet, 07/12 :
    # « éviter de mener vers une consultation au 15-20 », pour ne pas perdre de patients). Restent cités : son poste de praticien
    # contractuel (parcours, bloc auteur) et les urgences 24h/24 des Quinze-Vingts.
    for name, pg in pages.items():
        if re.search(r'consult\w*\s+(?:aussi\s+)?aux?\s+(?:<strong>)?(?:CHNO des\s+)?Quinze-Vingts|Consultation à Paris 12'
                     r'|consultations à Boulogne-Billancourt et aux Quinze-Vingts|rendez-vous se prend auprès de|sees patients at the Quinze', pg.txt):
            E(f'{name} : la page oriente vers une consultation aux Quinze-Vingts (décision du 07/12) — TECH69AX')
    # ---- TECH69AW-2026-12-03 : images cliniques (OCT, fonds d'œil). Le 03/12, un compte rendu PDF déposé par le Dr Majoulet portait
    # dans son titre caché le nom et un identifiant du patient : rien de ce qui est publié ne doit garder de métadonnées.
    # (a) aucune image du dossier img/ (JPEG, WebP), où vont les images cliniques, ne porte de bloc EXIF, XMP, IPTC, ICC ni de
    #     commentaire (les affiches de video/ gardent des blocs d'encodeur sans donnée de personne : hors du champ) ;
    # (b) aucun PDF publié hors de la liste : grille-amsler.pdf (fabriqué pour le site, titre et auteur au nom du Dr Majoulet) ;
    # (c) chaque image clinique est dans une figure .schema-cliche, avec un texte de remplacement, une légende et un chargement différé.
    import struct as _st69aw
    def _meta69aw(_b, _jpeg):
        _t, _i = [], (2 if _jpeg else 12)
        while _i + 4 <= len(_b):
            if _jpeg:
                if _b[_i] != 0xFF or _b[_i + 1] == 0xDA: break
                _m, _l = _b[_i + 1], _st69aw.unpack('>H', _b[_i + 2:_i + 4])[0]
                if 0xE1 <= _m <= 0xEF or _m == 0xFE: _t.append(f'0x{_m:02X}')
                _i += 2 + _l
            else:
                if _i + 8 > len(_b): break
                _c, _l = _b[_i:_i + 4], _st69aw.unpack('<I', _b[_i + 4:_i + 8])[0]
                if _c in (b'EXIF', b'XMP ', b'ICCP'): _t.append(_c.decode().strip())
                _i += 8 + _l + (_l & 1)
        return _t
    for _f in sorted(glob.glob(os.path.join(root, '**', '*.*'), recursive=True)):
        _rel = os.path.relpath(_f, root)
        if _rel.split(os.sep)[0] in ('_tests', '.git', '.github', 'node_modules'): continue
        _ext = _f.rsplit('.', 1)[-1].lower()
        if _ext == 'pdf' and _rel != 'grille-amsler.pdf': E(f'{_rel} : fichier PDF publié hors de la liste (un compte rendu peut contenir l’identité d’un patient) — TECH69AW')
        if _ext in ('jpg', 'jpeg', 'webp') and _rel.split(os.sep)[0] == 'img':
            _t = _meta69aw(open(_f, 'rb').read(), _ext != 'webp')
            if _t: E(f'{_rel} : métadonnées dans l’image ({", ".join(_t)}) — à retirer avant publication — TECH69AW')
    for name, pg in pages.items():
        for _fig in re.findall(r'<figure class="schema (?:schema-planche|schema-vignette) schema-cliche">(.*?)</figure>', pg.txt, re.S):
            if not re.search(r'<img [^>]*alt="[^"]{20,}"', _fig) or 'loading="lazy"' not in _fig or not re.search(r'<figcaption>\s*<strong>', _fig):
                E(f'{name} : image clinique sans texte de remplacement, légende ou chargement différé — TECH69AW')
        # (03/12) les photos à la lampe à fente (img/lampe-fente-*) et (05/12) les photos externes (img/photo-*) sont des images cliniques comme les OCT et les fonds d’œil
        if re.search(r'<img [^>]*src="/img/(?:oct|fond-oeil|lampe-fente|photo)-', pg.txt) and pg.txt.count('schema-cliche') != len(re.findall(r'<img [^>]*src="/img/(?:oct|fond-oeil|lampe-fente|photo)-', pg.txt)):
            E(f'{name} : image clinique hors d’une figure .schema-cliche — TECH69AW')
    # ---- TECH70I-2026-12-28 : une idée par ligne (demande d'Alexandre : « la mise à la ligne quand les idées s'enchaînent »). Une réponse de FAQ de
    #      quatre phrases ou plus ne tient pas en un seul paragraphe : la couper en plusieurs <p class="r"> (faq_jsonld.py les réunit pour Google).
    for name, pg in pages.items():
        for _r in re.findall(r'<p class="r">(.*?)</p>', pg.txt, re.S):
            _r = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', _r)).strip()
            if len(re.findall(r'[.!?…](?=\s+[«A-ZÀÉÈÊÎÔÇ])', _r)) >= 3: E(f'{name} : réponse de FAQ de quatre phrases ou plus en un seul paragraphe (« {_r[:60]}… ») : une idée par ligne — TECH70I')
    # ---- TECH70J-2026-12-28 : vidéos animées pour les patients. Chaque <video> a ses deux formats (horizontal, vertical pour les téléphones), ses
    #      affiches, son texte dépliable et son VideoObject, avec la même durée ; aucun fichier de video/ ne reste sans usage.
    #      Consignes du Dr Majoulet du 28/12 : laser d'une déchirure 5 à 10 minutes ; fond d'œil un mois après un décollement du vitré sans déchirure ;
    #      chalazion opéré quand il persiste ou s'enkyste (jamais « abcédé »), pommade à mettre dans l'œil.
    _vid70 = set()
    for name, pg in pages.items():
        _lus = re.findall(r'<video ([^>]*)>\s*<source src="(/video/[^"]+)\.mp4" type="video/mp4">\s*<p>[^<]*<a href="([^"]+)">[^<]*MP4, (\d+)&nbsp;Mo.*?<figcaption[^>]*>Vidéo de (\d+)&nbsp;min&nbsp;(\d\d).*?<details class="video-texte">', pg.txt, re.S)
        if len(_lus) != pg.txt.count('<video '): E(f'{name} : vidéo sans légende, lien de repli ou texte dépliable — TECH70J')
        _obj = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(\{\s*"@context": "https://schema.org",\s*"@type": "VideoObject".*?)</script>', pg.txt, re.S)]
        if len(_obj) != len(_lus): E(f'{name} : {len(_lus)} vidéo(s), {len(_obj)} VideoObject — TECH70J')
        for _att, _src, _lien, _mo, _m, _s in _lus:
            _v = re.search(r'data-vertical="([^"]+)"', _att)
            _tete = f'poster="{_src}-960.webp"' in _att and 'data-affiche' not in _att   # en début de page : l'affiche est dans la page ; plus bas, nav.js la pose à l'approche
            if not _v or 'preload="none"' not in _att or _lien != _src + '.mp4' or not (_tete or (f'data-affiche="{_src}-960.webp"' in _att and 'poster="data:image/gif' in _att)): E(f'{name} : {_src}, attributs de la vidéo (format vertical, affiche, preload) — TECH70J'); continue
            for _f in (_src + '.mp4', _src + '.jpg', _src + '-960.webp', _v.group(1) + '.mp4'):
                _vid70.add(_f)
                if not os.path.exists(os.path.join(root, _f[1:])): E(f'{name} : {_f} absent — TECH70J')
            if os.path.exists(os.path.join(root, _src[1:] + '.mp4')) and round(os.path.getsize(os.path.join(root, _src[1:] + '.mp4')) / 1e6) != int(_mo): E(f'{name} : poids de {_src}.mp4 différent de « {_mo} Mo » — TECH70J')
            if not any(o['contentUrl'].endswith(_src + '.mp4') and o['thumbnailUrl'].endswith(_src + '.jpg') and o['duration'] == f'PT{_m}M{int(_s)}S' for o in _obj): E(f'{name} : VideoObject de {_src} absent, ou durée différente de la légende — TECH70J')
        if re.search(r'chalazion[^.<]{0,60}abcéd', pg.txt): E(f'{name} : chalazion « abcédé » (il s’opère quand il s’enkyste) — TECH70J')
        if re.search(r'(?:barrage|déchirure)[^<]{0,80}15 à 30(?:&nbsp;| )minutes', pg.txt): E(f'{name} : laser d’une déchirure en 15 à 30 minutes (5 à 10 minutes) — TECH70J')
        if name in ('decollement-posterieur-vitre.html', 'dechirure-retine-corps-flottants.html') and re.search(r'4 à 6(?:&nbsp;| )semaines', pg.txt): E(f'{name} : contrôle à 4 à 6 semaines (un mois) — TECH70J')
    for _f in sorted(glob.glob(os.path.join(root, 'video', '*'))):
        if '/video/' + os.path.basename(_f) not in _vid70: E(f'video/{os.path.basename(_f)} : fichier sans usage — TECH70J')
    # ---- TECH70Q-2026-12-31 : vidéos commentées par le Dr Majoulet (sa voix, enregistrée). Ce que dit la page suit le fichier : une piste sonore, dans les deux
    #      formats, si et seulement si la légende et les données structurées annoncent son commentaire ; sinon « sans son ». Anciens fichiers redirigés en une fois.
    _son70 = lambda f: bool(re.search(rb'hdlr.{8}soun', open(os.path.join(root, f[1:]), 'rb').read(2_000_000), re.S)) if os.path.exists(os.path.join(root, f[1:])) else None
    for name, pg in pages.items():
        for _b in re.findall(r'<section class="video-bloc.*?</section>', pg.txt, re.S):
            _s = re.search(r'<source src="(/video/[^"]+)\.mp4"', _b).group(1); _v = re.search(r'data-vertical="([^"]+)"', _b).group(1); _a, _z = _son70(_s + '.mp4'), _son70(_v + '.mp4')
            _o = next((o for o in re.findall(r'"@type": "VideoObject".*?</script>', pg.txt, re.S) if _s + '.mp4' in o), '')
            if _a != _z or ('commentée par&nbsp;le&nbsp;Dr&nbsp;Majoulet' in _b) != bool(_a) or (', sans son&nbsp;:' in _b) == bool(_a) or ('Vidéo commentée par le Dr Alexandre Majoulet' in _o) != bool(_a) or ('Vidéo sans son' in _o) == bool(_a):
                E(f'{name} : {_s}, son du fichier et texte de la page en désaccord — TECH70Q')
    _red70 = dict(re.findall(r'^(/video/\S+)\s+(/video/\S+)\s+301', open(os.path.join(root, '_redirects'), encoding='utf-8').read(), re.M))
    for _d, _c in _red70.items():
        if not os.path.exists(os.path.join(root, _c[1:])) or os.path.exists(os.path.join(root, _d[1:])): E(f'_redirects : {_d} → {_c}, cible absente ou ancien fichier encore là — TECH70Q')
    # ---- TECH70M-2026-12-29 : « Les vidéos […] au début du texte et non à la fin […] les simulateurs doivent être à la fin » (Dr Majoulet, 29/12).
    #      Chaque fiche commence par sa vidéo : après l'encadré d'alerte s'il ouvre la page, avant « En bref », les chiffres clés, le sommaire et les rubriques.
    #      Un simulateur ne vient qu'après la dernière question, dernière entrée du contenu avant les sources, l'auteur et le rendez-vous.
    _SANS70M = {'404', 'index', 'en', 'daltonisme', 'pathologies', 'chirurgie-retine', 'chirurgien-retine-paris', 'ophtalmologue-boulogne-billancourt', 'le-dr-majoulet', 'publications', 'contact', 'confidentialite', 'mentions-legales', 'apres-operation', 'suivi-diabete-hta'}
    for name, pg in pages.items():
        _n, _m = name[:-5], re.search(r'<main.*?</main>', pg.txt, re.S); _t = _m.group(0) if _m else pg.txt
        _i = _t.find('<section class="video-bloc video-bloc--tete"')
        if (_i < 0) != (_n in _SANS70M): E(f'{name} : vidéo en début de texte {"absente" if _i < 0 else "non prévue"} — TECH70M'); continue
        if _i >= 0:
            _apres = [_x for _x in (_t.find(_r) for _r in ('class="toc"', 'class="key-facts"', 'class="enbref', 'class="simulation"')) if _x >= 0]
            _h2 = [_x.start() for _x in re.finditer(r'<h2(?! id="que-faire-maintenant")', _t)]
            if any(_x < _i for _x in _apres) or _h2[0] < _i or 'class="video-nom"' not in _t[_h2[0]:_h2[0] + 60]: E(f'{name} : la vidéo ne précède pas « En bref », les chiffres clés, le sommaire et les rubriques — TECH70M')
            if len(re.sub(r'<[^>]+>', ' ', re.sub(r'<(div|section) class="(?:alert|hors-horaires|maintenant).*?</\1>', '', _t[_t.index('<article'):_i], flags=re.S)).split()) > 420: E(f'{name} : trop de texte avant la vidéo — TECH70M')
        _k = _t.find('<section class="simulation"')
        if _k >= 0 and _n != 'pathologies':
            _q = max(_t.rfind('class="q"'), _t.find('id="alternatives'))
            if _k < _q or not 0 < _t.find('<div class="eeat-block"') - _k < 6000 or '<li><a href="#simulation-titre">' not in _t: E(f'{name} : simulateur avant la fin de la fiche, ou absent du sommaire — TECH70M')
    # ---- cohérence des versions
    if len(css_versions) != 1: E(f'main.css référencé avec {len(css_versions)} versions différentes : ' + ', '.join(f'{k} ×{len(v)}' for k, v in css_versions.items()))
    if len(js_versions) != 1: E(f'nav.js référencé avec {len(js_versions)} versions différentes : ' + ', '.join(f'{k} ×{len(v)}' for k, v in js_versions.items()))
    if len(inline_hashes) > 1: E(f'{len(inline_hashes)} scripts inline distincts (un seul est autorisé par la CSP)')
    for h in csp_hashes:
        if h not in inline_hashes: W(f'_headers : hash CSP {h[:24]}… sans script inline correspondant')
    return errs, warns


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default=None); a = ap.parse_args()
    root = a.root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    errs, warns = check(root)
    n = len(glob.glob(os.path.join(root, '*.html')))
    for w in warns: print('  avertissement :', w)
    for e in errs: print('  ERREUR :', e)
    print(f'check_static : {n} pages, {len(errs)} erreur(s), {len(warns)} avertissement(s).')
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
