#!/usr/bin/env python3
"""TECH69BG-2026-12-12 — images de partage (og:image, twitter:image) propres à chaque page : titre, accroche courte, schéma de la fiche
quand elle en a un, signature. Ce que voient WhatsApp, iMessage, LinkedIn ou Facebook quand on partage un lien.

  python3 _tests/images_partage.py            contrôle (appelé par check_static.py)
  python3 _tests/images_partage.py --write    fabrique les images manquantes ou périmées (Node et Playwright), écrit les balises des
                                              pages et retire les images qui ne servent plus

Le nom du fichier porte l'empreinte de son contenu (img/partage/dmla-1a2b3c4d.jpg) : les images sont servies « immutable » un an, une
image modifiée doit changer de nom. Changer ICI le titre, l'accroche ou le schéma d'une page suffit ; l'accroche reprend les mots de la
page, sans chiffre ni promesse. L'accueil et /le-dr-majoulet gardent le portrait (og-image.jpg)."""
import glob, hashlib, html, json, os, re, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI); import schemas_images
DOMAINE = 'https://docteurmajoulet.com'
PORTRAIT = {'index', 'le-dr-majoulet'}
SIGNATURE = ('Dr Alexandre Majoulet', 'Ophtalmologue rétinologue • Boulogne & Paris 16')
SIGNATURE_EN = ('Dr Alexandre Majoulet', 'Retina and cataract surgeon • Boulogne-Billancourt')
MODELE = 'v1'   # à changer quand le dessin change (images_partage.mjs) : toutes les images sont alors refaites

# page : (titre, accroche, numéro du schéma de la page ou None)
CARTES = {
    'amblyopie': ('Amblyopie', 'Dépistage et traitement chez l’enfant', None),
    'apres-operation': ('Après l’opération', 'Ce qui est normal, ce qui doit alerter', None),
    'baisse-brutale-vision': ('Baisse brutale de la vision', 'Ce qu’il faut faire tout de suite', None),
    'cataracte-secondaire-laser-yag': ('Cataracte secondaire', 'Capsulotomie au laser YAG', 1),
    'cataracte': ('Cataracte', 'Symptômes, bilan et choix de l’implant', 1),
    'chirurgie-cataracte': ('Chirurgie de la cataracte', 'L’opération, étape par étape', 0),
    'chirurgie-retine': ('Chirurgie de la rétine', 'Vitrectomie, chirurgie maculaire, décollement', None),
    'chirurgien-retine-paris': ('Chirurgien de la rétine à Paris', 'Consultation à Boulogne, opération à Paris 16', None),
    'chorioretinopathie-sereuse-centrale': ('Choriorétinopathie séreuse centrale', 'Symptômes, examens et suivi', 0),
    'contact': ('Contact et rendez-vous', '37 rue d’Aguesseau, Boulogne-Billancourt', None),
    'daltonisme': ('Daltonisme', 'Formes, transmission et tests', 0),
    'dechirure-retine-corps-flottants': ('Déchirure de rétine', 'Les signes d’alerte et le traitement au laser', 2),
    'decollement-posterieur-vitre': ('Décollement postérieur du vitré', 'Corps flottants et éclairs lumineux', 1),
    'decollement-retine': ('Décollement de rétine', 'Reconnaître les signes d’alerte', 4),
    'depistage-visuel-enfant': ('Dépistage visuel de l’enfant', 'De la naissance à 6 ans', None),
    'dmla-humide': ('DMLA humide', 'Néovaisseaux et injections', 1),
    'dmla-seche': ('DMLA sèche', 'Surveillance et prise en charge', 2),
    'dmla': ('DMLA : diagnostic et suivi', 'Formes sèche et humide, symptômes et traitements', 2),
    'drusen': ('Drusen', 'Lesquels se surveillent, et comment', 1),
    'en': ('Eye surgeon in west Paris', 'Consultations in English', None),
    'episclerite': ('Épisclérite', 'Un œil rouge localisé, le plus souvent bénin', None),
    'flashs-phosphenes-myodesopsies': ('Phosphènes et corps flottants', 'Reconnaître les signes d’alerte', 0),
    'glaucome': ('Glaucome', 'Dépistage, collyres, laser et chirurgie', 5),
    'grille-amsler': ('Grille d’Amsler', 'Surveiller sa vision centrale chez soi', 1),
    'hemorragie-intravitreenne': ('Hémorragie intravitréenne', 'Du sang dans la cavité vitréenne', 0),
    'hypermetropie': ('Hypermétropie', 'Quand l’œil est trop court', 1),
    'implants-monofocaux': ('Implants monofocaux', 'Chirurgie de la cataracte', 1),
    'implants-multifocaux': ('Implants multifocaux et EDOF', 'Chirurgie de la cataracte', 2),
    'implants-toriques': ('Implants toriques', 'Correction de l’astigmatisme', 2),
    'injection-intravitreenne': ('Injection intravitréenne', 'Le déroulement, les suites et le suivi', 0),
    'luxation-cristallin-implant': ('Luxation du cristallin ou d’un implant', 'Quand la lentille de l’œil se déplace', 0),
    'membrane-epiretinienne': ('Membrane épirétinienne', 'Diagnostic par OCT et chirurgie', 0),
    'myopie-forte': ('Myopie forte', 'Staphylome, néovaisseaux, risque de décollement', 0),
    'myopie': ('Myopie', 'Comprendre, corriger, freiner', 1),
    'neovaisseaux-choroidiens-myope-fort': ('Néovaisseaux du myope fort', 'Une complication à traiter vite', 0),
    'occlusion-artere-centrale-retine': ('Occlusion de l’artère centrale de la rétine', 'Une urgence vasculaire', 1),
    'occlusions-veineuses': ('Occlusions veineuses rétiniennes', 'Diagnostic, œdème maculaire et prise en charge', 3),
    'oedeme-maculaire-cystoide': ('Œdème maculaire cystoïde', 'Du liquide dans la macula', 0),
    'ophtalmologue-boulogne-billancourt': ('Ophtalmologue à Boulogne-Billancourt', 'Cabinet Ophtalife', None),
    'pathologies': ('Toutes les pathologies', 'Retrouvez votre pathologie, ou vos symptômes', None),
    'photocoagulation-laser': ('Photocoagulation laser rétinienne', 'Laser de barrage et PPR', 0),
    'publications': ('Publications scientifiques', 'Recherche et enseignement', None),
    'retinite-pigmentaire': ('Rétinite pigmentaire', 'Diagnostic et suivi', 0),
    'retinopathie-diabetique': ('Rétinopathie diabétique', 'Dépistage et suivi', 4),
    'rupture-membrane-bruch': ('Rupture de la membrane de Bruch', 'Une fissure sous la rétine', None),
    'hemorragie-prepapillaire': ('Hémorragie prépapillaire', 'Du sang sur le nerf optique, souvent bénin', None),
    'secheresse-oculaire': ('Sécheresse oculaire et blépharite', 'Yeux secs, paupières irritées, chalazions', 0),
    'suivi-corrections-optiques': ('Suivi et corrections optiques', 'Bilan, lunettes et lentilles', None),
    'suivi-diabete-hta': ('Diabète et hypertension', 'Le bilan de la rétine', 2),
    'trou-maculaire': ('Trou maculaire', 'Le diagnostic, l’opération et la récupération', 0),
    'urgences-ophtalmologiques': ('Urgences ophtalmologiques', 'Qui appeler, quand, où', None),
    'vitrectomie': ('Vitrectomie', 'L’opération et les suites', 0),
}


def schema(t, n):
    """Le n-ième schéma de la page ; s'il est affiché en image (TECH70R), son original dans _tests/schemas/."""
    s = re.findall(r'<svg class="schema-svg".*?</svg>|<img class="schema-svg"[^>]*>', t, re.S)[n]
    if s.startswith('<img'): s = schemas_images.source(re.search(r'src="/img/schema-([a-z0-9-]+)-\d+\.jpg"', s).group(1))
    return re.sub(r' (?:aria-hidden|role|aria-label)="[^"]*"', '', s)


def cartes(root):
    """(page, fichier attendu, texte de remplacement, données du dessin) pour chaque page partagée."""
    for slug, (titre, accroche, n) in CARTES.items():
        t = open(os.path.join(root, slug + '.html'), encoding='utf-8').read()
        svg = schema(t, n) if n is not None else ''
        signature = SIGNATURE_EN if slug == 'en' else SIGNATURE
        h = hashlib.sha1('\0'.join((MODELE, titre, accroche, svg) + signature).encode('utf-8')).hexdigest()[:8]
        yield slug, f'img/partage/{slug}-{h}.jpg', f'{titre}. {accroche}.', \
            {'titre': titre, 'accroche': accroche, 'svg': svg, 'signature': signature}


def sans_metadonnees(f):
    """Chromium ajoute un profil couleur (sRGB) : retiré, comme pour toutes les images du site (TECH69AW). Les blocs d'image restent."""
    b = open(f, 'rb').read(); out, i = bytearray(b[:2]), 2
    while b[i] == 0xFF and b[i + 1] != 0xDA:
        n = int.from_bytes(b[i + 2:i + 4], 'big') + 2
        if not (0xE1 <= b[i + 1] <= 0xEF or b[i + 1] == 0xFE): out += b[i:i + n]
        i += n
    open(f, 'wb').write(bytes(out) + b[i:])


def balises(t):
    return {p: html.unescape(m.group(1)) for p in ('og:image', 'og:image:alt', 'twitter:image')
            for m in [re.search(r'<meta (?:property|name)="' + p + r'" content="([^"]*)"', t)] if m}


def controle(root):
    errs, utiles = [], set()
    for f in sorted(glob.glob(os.path.join(root, '*.html'))):
        slug, t = os.path.basename(f)[:-5], open(f, encoding='utf-8').read()
        if 'property="og:image"' in t and slug not in CARTES and slug not in PORTRAIT: errs.append(f'{slug}.html : page partagée sans carte dans _tests/images_partage.py')
    for slug, fichier, alt, _ in cartes(root):
        utiles.add(os.path.basename(fichier)); b = balises(open(os.path.join(root, slug + '.html'), encoding='utf-8').read())
        if not os.path.isfile(os.path.join(root, fichier)): errs.append(f'{slug}.html : image de partage absente ou périmée ({fichier} attendue)')
        for p, v in (('og:image', f'{DOMAINE}/{fichier}'), ('twitter:image', f'{DOMAINE}/{fichier}'), ('og:image:alt', alt)):
            if b.get(p) != v: errs.append(f'{slug}.html : {p} = « {b.get(p)} » ≠ « {v} »')
    for f in glob.glob(os.path.join(root, 'img/partage/*')):
        if os.path.basename(f) not in utiles: errs.append(f'img/partage/{os.path.basename(f)} : image de partage inutilisée')
    return errs


def ecrire(root):
    os.makedirs(os.path.join(root, 'img/partage'), exist_ok=True)
    liste = list(cartes(root)); utiles = {os.path.basename(f) for _, f, _, _ in liste}
    travaux = [dict(d, sortie=os.path.join(root, f)) for _, f, _, d in liste if not os.path.isfile(os.path.join(root, f))]
    if travaux:
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as j: json.dump(travaux, j, ensure_ascii=False)
        try: subprocess.run(['node', os.path.join(ICI, 'images_partage.mjs'), j.name], check=True)
        finally: os.unlink(j.name)
        for d in travaux: sans_metadonnees(d['sortie'])
    for f in glob.glob(os.path.join(root, 'img/partage/*')):
        if os.path.basename(f) not in utiles: os.unlink(f); print('retirée :', os.path.basename(f))
    for slug, fichier, alt, _ in liste:
        p = os.path.join(root, slug + '.html'); t = o = open(p, encoding='utf-8').read()
        for nom, v in (('og:image', f'{DOMAINE}/{fichier}'), ('twitter:image', f'{DOMAINE}/{fichier}'), ('og:image:alt', html.escape(alt, quote=True))):
            t = re.sub(r'(<meta (?:property|name)="' + nom + r'" content=")[^"]*(")', lambda m: m.group(1) + v + m.group(2), t)
        if t != o: open(p + '.new', 'w', encoding='utf-8').write(t); os.replace(p + '.new', p)
    print(f'{len(travaux)} image(s) fabriquée(s), {len(liste)} pages.')


if __name__ == '__main__':
    racine = os.path.dirname(ICI)
    if '--write' in sys.argv: ecrire(racine)
    e = controle(racine)
    for x in e: print('ERREUR', x)
    print(f'images de partage : {len(e)} erreur(s).')
    sys.exit(1 if e else 0)
