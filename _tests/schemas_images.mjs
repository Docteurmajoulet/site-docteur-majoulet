// TECH70R-2026-12-31 : rendu des schémas exportés en images, appelé par schemas_images.py avec la liste des rendus à faire
// ({ svg, largeur, hauteur, sortie }). Fond blanc et police de la charte, comme dans le cadre des fiches ; PNG sans perte.
import { chromium } from 'playwright';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT } from './lib.mjs';

const travaux = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const police = readFileSync(join(ROOT, 'fonts/montserrat-wght-3.woff2')).toString('base64');
const navigateur = await chromium.launch();
const vue = await navigateur.newPage({ deviceScaleFactor: 1 });
for (const d of travaux) {
  await vue.setViewportSize({ width: d.largeur, height: d.hauteur });
  await vue.setContent(`<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><style>
@font-face { font-family: Montserrat; src: url(data:font/woff2;base64,${police}) format("woff2"); font-weight: 300 700; }
body { margin: 0; background: #fff; color: #283339; font-family: Montserrat, sans-serif; }
svg { display: block; width: ${d.largeur}px; height: ${d.hauteur}px; }
</style>${d.svg}</html>`);
  await vue.evaluate(() => document.fonts.ready);
  await vue.screenshot({ path: d.sortie, type: 'png' });
}
await navigateur.close();
