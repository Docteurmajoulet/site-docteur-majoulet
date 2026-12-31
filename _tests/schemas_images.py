#!/usr/bin/env python3
"""TECH70R-2026-12-31 — schémas exportés en images (img/schema-*.jpg et .webp), pour Google Images.

Google Images ne documente que les images chargées par <img> ; un SVG écrit dans la page n'en est pas une. Quelques schémas
sont donc affichés par un <picture>, avec le filigrane du cabinet et un texte de remplacement. Les autres restent en SVG.

  python3 _tests/schemas_images.py --write [nom …]    refait les images (Node, Playwright, Pillow et la police Inter)

- _tests/schemas/<nom>.svg est l'original : c'est lui qu'on modifie, jamais l'image. Les images de partage s'en servent aussi
  (images_partage.py) ; relancer images_partage.py --write après une modification.
- /img/* est en cache un an chez les visiteurs : un dessin modifié change de nom (schema-trou-maculaire-2…), ici, dans
  _tests/schemas/ et dans la page.
- Largeurs doubles et simples du dessin : 1 200 et 600 px (planches), 1 280 et 640 px (vignettes). JPEG en grande largeur
  seulement : c'est l'image déclarée dans le sitemap (sitemap_images.py --write).
- Filigrane (CLAUDE.md) : « Dr Majoulet, Cabinet Ophtalife » en bas à droite, Inter Regular, marge 1,4 % de la largeur, blanc
  à 225/255, ombre noire floutée. Corps de 1,7 % : la mention a la même longueur que sur les images cliniques du 03/12
  (288 px pour 1 200). Aucune métadonnée (TECH69AW)."""
import json, os, re, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
SOURCES = os.path.join(ICI, 'schemas')
MENTION = 'Dr Majoulet, Cabinet Ophtalife'
INTER = ('/usr/share/fonts/opentype/inter/Inter-Regular.otf', os.path.expanduser('~/Library/Fonts/Inter-Regular.otf'))


def source(nom):
    """Le SVG d'origine d'un schéma exporté."""
    return open(os.path.join(SOURCES, nom + '.svg'), encoding='utf-8').read().strip()


def tailles(svg):
    l, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    return [(l * k, h * k) for k in ((2, 1) if l >= 600 else (4, 2))]


def filigrane(image):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    l, h = image.size
    police = ImageFont.truetype(next(p for p in INTER if os.path.isfile(p)), l * 0.017)
    marge = l * 0.014
    place = dict(xy=(l - marge, h - marge), text=MENTION, font=police, anchor='rd')
    ombre = Image.new('L', image.size, 0)
    ImageDraw.Draw(ombre).text(fill=255, stroke_width=max(1, round(l / 900)), **place)
    ombre = ombre.filter(ImageFilter.GaussianBlur(l / 700)).point(lambda v: min(255, int(v * 0.8)))
    image.paste((0, 0, 0), mask=ombre)
    texte = Image.new('L', image.size, 0)
    ImageDraw.Draw(texte).text(fill=225, **place)
    image.paste((255, 255, 255), mask=texte)
    return image


def ecrire(noms):
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        travaux = [{'svg': source(n), 'largeur': l, 'hauteur': h, 'sortie': os.path.join(d, f'{n}-{l}.png')}
                   for n in noms for l, h in tailles(source(n))]
        with open(os.path.join(d, 'travaux.json'), 'w', encoding='utf-8') as f: json.dump(travaux, f, ensure_ascii=False)
        subprocess.run(['node', os.path.join(ICI, 'schemas_images.mjs'), f.name], check=True)
        for t in travaux:
            image = filigrane(Image.open(t['sortie']).convert('RGB'))
            base = os.path.join(ROOT, 'img', 'schema-' + os.path.basename(t['sortie'])[:-4])
            image.save(base + '.webp', quality=86, method=6)
            if t is next(x for x in travaux if x['svg'] == t['svg']):
                image.save(base + '.jpg', quality=88, optimize=True, progressive=True, subsampling=0)
    print(f'{len(noms)} schéma(s), {len(travaux)} largeurs.')


if __name__ == '__main__':
    if '--write' not in sys.argv: sys.exit(__doc__)
    ecrire([a for a in sys.argv[1:] if a != '--write'] or sorted(f[:-4] for f in os.listdir(SOURCES) if f.endswith('.svg')))
