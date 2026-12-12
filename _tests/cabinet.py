#!/usr/bin/env python3
"""TECH69BD-2026-12-12 — données variables du cabinet (honoraires, dates des montants, horaires, téléphone, adresse).

Le site est en HTML statique, sans étape de build : une page ne peut pas « importer » une valeur. La source unique est donc
_tests/cabinet.json, et ce script fait le lien avec les pages :

  python3 _tests/cabinet.py            contrôle : chaque valeur écrite dans les pages est celle de cabinet.json, et aucun montant
                                       en euros n'est écrit sans être déclaré (appelé par check_static.py)
  python3 _tests/cabinet.py --write    recopie les valeurs de cabinet.json partout où elles sont écrites
  python3 _tests/cabinet.py --liste    où chaque valeur est écrite

Les valeurs sont repérées par la phrase qui les entoure, jamais par leur ancien montant : changer cabinet.json suffit.
Après --write, relancer les générateurs (faq_jsonld.py, llms_pages.py, llms_full.py, sitemap_dates.py)."""
import glob, html, json, os, re, sys

ICI = os.path.dirname(os.path.abspath(__file__))
NB = r'(?:&nbsp;| | )'
MONTANT = r'\d{1,3}(?:(?:&nbsp;| | )?\d{3})*'
DATE = r'\d{1,2}(?:er)?' + NB + r'[a-zéû]+' + NB + r'\d{4}'


def donnees(root=None):
    return json.load(open(os.path.join(ICI, 'cabinet.json'), encoding='utf-8'))


def euros(n):
    return f'{n:,}'.replace(',', '&nbsp;')


def date(d):
    return d.replace(' ', '&nbsp;', 1)


def regles(d):
    """(nom, motif dont les groupes impairs encadrent les valeurs, valeurs attendues). Le motif est une suite de textes fixes
    et de valeurs : groupes 1, 3, 5… = texte gardé ; groupes 2, 4, 6… = valeur remplacée."""
    h, ho = d['honoraires'], d['horaires']
    r, c, i = h['chirurgie_retine_depassement'], h['consultation_reste_a_charge'], h['ipl_seance']
    lj, vs = ho['lundi_jeudi'], ho['vendredi_samedi']
    sep = r'(?:-|–| – | à )'
    H = NB + 'h'
    pm = lambda x: str(x - 12 if x > 12 else x)
    return [
        ('chirurgie de la rétine, dépassement', r'(dépassement d’honoraires est de\s+(?:<strong>)?)(' + MONTANT + r')(' + NB + r'€(?:</strong>)?\s+pour une opération de la rétine seule\s+et\s+de\s+(?:<strong>)?)(' + MONTANT + r')(' + NB + r'€)',
         [euros(r['seule']), euros(r['combinee'])]),
        ('chirurgie de la rétine, date', r'(facturés à part\.\s+Montants au )(' + DATE + r')(\.)', [date(r['date'])]),
        ('consultation, reste à charge', r'()(' + MONTANT + r')( à )(' + MONTANT + r')(' + NB + r'€(?:</strong>)?, selon la consultation et les examens pratiqués \(montants au )(' + DATE + r')(\))',
         [euros(c['de']), euros(c['a']), date(c['date'])]),
        ('IPL, séance', r'()(' + MONTANT + r')(' + NB + r'€ la séance)', [euros(i['montant'])]),
        ('IPL, date', r'(€ la séance \(montant au )(' + DATE + r')(\))', [date(i['date'])]),
        ('horaires, lundi à jeudi', r'([Dd]u lundi au jeudi' + NB + r'?:? ?(?:de )?)(\d{1,2})(' + H + sep + r')(\d{1,2})(' + H + r')', [str(lj['ouverture']), str(lj['fermeture'])]),
        ('horaires, vendredi et samedi', r'([Vv]endredi' + NB + r'et' + NB + r'samedi' + NB + r'?:? ?(?:de )?)(\d{1,2})(' + H + sep + r')(\d{1,2})(' + H + r')', [str(vs['ouverture']), str(vs['fermeture'])]),
        ('horaires, vendredi et samedi (phrase)', r'(, de )(\d{1,2})(' + H + r' à )(\d{1,2})(' + H + r' le vendredi)', [str(vs['ouverture']), str(vs['fermeture'])]),
        ('horaires, page en anglais', r'(Monday to Thursday )(\d{1,2})(am–)(\d{1,2})(pm)', [str(lj['ouverture']), pm(lj['fermeture'])]),
        ('horaires, page en anglais (fin de semaine)', r'(Friday and Saturday )(\d{1,2})(am–)(\d{1,2})(pm)', [str(vs['ouverture']), pm(vs['fermeture'])]),
    ]


def _hors_jsonld(t, fn):
    """Applique fn au texte de la page, sauf aux données structurées (régénérées) et aux commentaires."""
    return ''.join(p if i % 2 else fn(p) for i, p in enumerate(re.split(r'(<script\b.*?</script>|<!--.*?-->)', t, flags=re.S)))


def appliquer(t, d, releve=None):
    def page(p):
        for nom, motif, attendus in regles(d):
            def rep(m):
                g = list(m.groups())
                if releve is not None: releve.append((nom, [html.unescape(x) for x in g[1::2]], [html.unescape(x) for x in attendus]))
                for k, v in enumerate(attendus):
                    if html.unescape(g[2 * k + 1]).replace(' ', ' ') != html.unescape(v).replace(' ', ' '): g[2 * k + 1] = v
                return ''.join(g)
            p = re.sub(motif, rep, p)
        return p
    return _hors_jsonld(t, page)


def coordonnees(d):
    """Formes du téléphone : liée, affichée avec insécables, affichée en attribut ou en données structurées."""
    n = d['telephone'].replace(' ', '')
    international = '+33 ' + d['telephone'][1:]
    return '+33' + n[1:], d['telephone'].replace(' ', '&nbsp;'), d['telephone'], international, international.replace(' ', '&nbsp;')


def noeuds(x):
    if isinstance(x, dict):
        yield x
        for v in x.values(): yield from noeuds(v)
    elif isinstance(x, list):
        for v in x: yield from noeuds(v)


def est(n, t):
    types = n.get('@type')
    return t in (types if isinstance(types, list) else [types])


def actuelles(root):
    """Téléphone et rue du cabinet aujourd'hui écrits dans le nœud Physician de l'accueil (et pas ceux de la Clinique Jouvenet)."""
    t = open(os.path.join(root, 'index.html'), encoding='utf-8').read()
    for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        for n in noeuds(json.loads(s)):
            if est(n, 'Physician') and 'telephone' in n and 'address' in n:
                a = n['address'][0] if isinstance(n['address'], list) else n['address']
                return ' '.join(re.findall('..', '0' + re.sub(r'\D', '', n['telephone'])[2:])), a['streetAddress']
    raise ValueError('index.html : nœud Physician avec téléphone et adresse introuvable')


def meme_rue(rue, d):
    """Le nœud Physician écrit « 37 Rue d’Aguesseau » : il ne se modifie qu'avec l'accord du Dr Majoulet, la casse est donc admise."""
    return rue.replace('\u00a0', ' ').lower() == d['adresse']['rue'].lower()


def controle(root):
    d, errs = donnees(), []
    tel, rue = actuelles(root)
    if tel != d['telephone']: errs.append(f"téléphone de l’accueil « {tel} » ≠ cabinet.json « {d['telephone']} »")
    if not meme_rue(rue, d): errs.append(f"rue de l’accueil « {rue} » ≠ cabinet.json « {d['adresse']['rue']} »")
    vus = {}
    for f in sorted(glob.glob(os.path.join(root, '*.html'))):
        nom, t = os.path.basename(f), open(f, encoding='utf-8').read()
        rel = []
        appliquer(t, d, rel)
        for regle, trouve, attendu in rel:
            vus.setdefault(regle, set()).add(nom)
            if [x.replace(' ', ' ') for x in trouve] != [x.replace(' ', ' ') for x in attendu]: errs.append(f'{nom} : {regle} : {trouve} ≠ cabinet.json {attendu}')
        # tout montant en euros est déclaré : sinon il vieillirait sans que personne ne le voie
        visible = re.sub(r'<script\b.*?</script>|<!--.*?-->', '', t, flags=re.S)
        for _, motif, _a in regles(d): visible = re.sub(motif, '', visible)
        for m in re.finditer(r'(' + MONTANT + r')(?:' + NB + r'(?:€|euros?)|€)', visible):
            errs.append(f'{nom} : montant « {html.unescape(m.group(0))} » absent de cabinet.json (le déclarer, avec sa date)')
        # rue écrite autrement (code postal, numéro)
        for m in re.finditer(r'(\d+),?' + NB + r'rue' + NB + r'd[’\']Aguesseau', visible):
            if m.group(1) != d['adresse']['rue'].split(' ')[0]: errs.append(f'{nom} : adresse « {html.unescape(m.group(0))} » ≠ cabinet.json')
        for m in re.finditer(r'(\d{5})' + NB + r'Boulogne-Billancourt', visible):
            if m.group(1) != d['adresse']['code_postal']: errs.append(f'{nom} : code postal « {m.group(1)} » ≠ cabinet.json')
        # données structurées : horaires du cabinet (MedicalClinic), pas ceux du médecin (Physician)
        for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
            for n in noeuds(json.loads(s)):
                if not est(n, 'MedicalClinic') or 'openingHoursSpecification' not in n: continue
                spec = n['openingHoursSpecification']; spec = spec if isinstance(spec, list) else [spec]
                for o in spec:
                    jours = o.get('dayOfWeek'); jours = jours if isinstance(jours, list) else [jours]
                    for j in jours:
                        j = (j or '').rsplit('/', 1)[-1]
                        att = d['horaires']['vendredi_samedi' if j in ('Friday', 'Saturday') else 'lundi_jeudi']
                        if (o.get('opens'), o.get('closes')) != (f"{att['ouverture']:02d}:00", f"{att['fermeture']:02d}:00"):
                            errs.append(f"{nom} : données structurées du cabinet, {j} {o.get('opens')}-{o.get('closes')} ≠ cabinet.json")
    nav = open(os.path.join(root, 'nav.js'), encoding='utf-8').read()
    m = re.search(r'\{ Mon: (\d+), Tue: (\d+), Wed: (\d+), Thu: (\d+), Fri: (\d+), Sat: (\d+) \}', nav)
    o = re.search(r'h >= (\d+) && h < fin', nav)
    lj, vs = d['horaires']['lundi_jeudi'], d['horaires']['vendredi_samedi']
    if not m or [int(x) for x in m.groups()] != [lj['fermeture']] * 4 + [vs['fermeture']] * 2 or not o or int(o.group(1)) != lj['ouverture'] or lj['ouverture'] != vs['ouverture']:
        errs.append('nav.js : heures d’ouverture (etatCabinetParis) différentes de cabinet.json')
    lien = coordonnees(d)[0]
    if f'a[href="tel:{lien}"]' not in open(os.path.join(root, 'main.css'), encoding='utf-8').read(): errs.append(f'main.css : le numéro {lien} n’est plus masqué cabinet fermé (sélecteur a[href="tel:…"])')
    # la page en anglais affiche le numéro sous sa forme internationale
    m = re.search(r'<a [^>]*href="tel:' + re.escape(lien) + r'"[^>]*>([^<]*)', open(os.path.join(root, 'en.html'), encoding='utf-8').read().split('<main', 1)[-1])
    if m and re.sub(r'\D', '', html.unescape(m.group(1)).replace('+33', '0')) != d['telephone'].replace(' ', ''): errs.append(f'en.html : numéro affiché « {html.unescape(m.group(1))} » ≠ cabinet.json')
    for nom, motif, _ in regles(d):
        if nom not in vus: errs.append(f'« {nom} » : plus aucune page ne l’écrit sous la forme attendue (phrase modifiée ? adapter la règle dans _tests/cabinet.py)')
    return errs, vus


def ecrire(root):
    d = donnees(); tel, rue = actuelles(root); n = 0
    ancien, neuf = coordonnees({'telephone': tel}), coordonnees(d)
    for f in sorted(glob.glob(os.path.join(root, '*.html'))) + [os.path.join(root, 'nav.js'), os.path.join(root, 'main.css')]:   # main.css masque les liens d'appel, par leur numéro
        t = o = open(f, encoding='utf-8').read()
        if f.endswith('nav.js'):
            lj, vs = d['horaires']['lundi_jeudi'], d['horaires']['vendredi_samedi']
            t = re.sub(r'\{ Mon: \d+, Tue: \d+, Wed: \d+, Thu: \d+, Fri: \d+, Sat: \d+ \}', '{{ Mon: {0}, Tue: {0}, Wed: {0}, Thu: {0}, Fri: {1}, Sat: {1} }}'.format(lj['fermeture'], vs['fermeture']), t)
            t = re.sub(r'h >= \d+ && h < fin', f"h >= {lj['ouverture']} && h < fin", t)
        elif f.endswith('.html'): t = appliquer(t, d)
        for a, b in zip(ancien, neuf): t = t.replace(a, b)
        if not meme_rue(rue, d): t = re.sub(re.escape(rue), d['adresse']['rue'], t, flags=re.I)
        if t != o:
            open(f + '.new', 'w', encoding='utf-8').write(t); os.replace(f + '.new', f); n += 1; print('écrit :', os.path.basename(f))
    print(f'{n} fichier(s) modifié(s). Relancer les générateurs, puis check_static.py.')


if __name__ == '__main__':
    racine = os.path.dirname(ICI)
    if '--write' in sys.argv: ecrire(racine)
    errs, vus = controle(racine)
    if '--liste' in sys.argv:
        for k, v in vus.items(): print(f'{k} : {", ".join(sorted(v)) if len(v) < 12 else str(len(v)) + " pages"}')
    for e in errs: print('ERREUR', e)
    print(f'cabinet : {len(errs)} écart(s) avec cabinet.json.')
    sys.exit(1 if errs else 0)
