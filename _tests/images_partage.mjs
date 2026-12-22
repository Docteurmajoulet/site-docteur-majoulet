// TECH69BG-2026-12-12 : dessin des images de partage (1 200 × 630), appelé par images_partage.py --write avec la liste des images à faire.
// Palette et police de la charte. Titre en haut, schéma au centre (WhatsApp et iMessage recadrent souvent en carré centré), signature en pied.
import { chromium } from 'playwright';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT } from './lib.mjs';

const travaux = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const police = readFileSync(join(ROOT, 'fonts/montserrat-wght-3.woff2')).toString('base64');
const e = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const page = d => `<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><style>
@font-face { font-family: Montserrat; src: url(data:font/woff2;base64,${police}) format("woff2"); font-weight: 300 700; }
* { box-sizing: border-box; margin: 0; }
body { width: 1200px; height: 630px; padding: 46px 64px 40px; display: flex; flex-direction: column; background: #F9F7F2; color: #283339; font-family: Montserrat, sans-serif; overflow: hidden; }
h1 { font-size: 60px; font-weight: 600; line-height: 1.12; letter-spacing: -0.01em; white-space: nowrap; width: max-content; }
.accroche { margin-top: 8px; font-size: 31px; line-height: 1.3; color: #46555d; }
.centre { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; padding: 14px 0 18px; }
.centre svg { height: 100%; width: auto; max-width: 100%; font-family: Montserrat, sans-serif; }
.pied { display: flex; justify-content: space-between; align-items: baseline; padding-top: 18px; border-top: 2px solid #BFB297; font-size: 27px; }
.pied strong { font-weight: 600; }
.pied span { color: #46555d; }
body.texte { background: #283339; color: #F9F7F2; }
body.texte .corps { flex: 1; display: flex; flex-direction: column; justify-content: center; }
body.texte h1 { font-size: 78px; white-space: normal; width: auto; max-width: 1040px; text-wrap: balance; }
body.texte .accroche { margin-top: 22px; font-size: 38px; color: #dbd3bf; }
body.texte .courbe { display: block; width: 1200px; height: 60px; margin: 0 -64px 26px; }
body.texte .pied span { color: #dbd3bf; }
</style><body class="${d.svg ? 'schema' : 'texte'}">
<div class="corps"><h1>${e(d.titre)}</h1><p class="accroche">${e(d.accroche)}</p></div>
${d.svg ? `<div class="centre">${d.svg}</div>` : '<svg class="courbe" viewBox="0 0 1200 60" preserveAspectRatio="none"><path d="M0,30 C150,25 300,23 400,25 C480,27 520,29 565,38 C588,43 612,43 635,38 C680,29 720,27 800,25 C900,23 1050,25 1200,30" fill="none" stroke="#BFB297" stroke-width="1.8"/></svg>'}
<p class="pied"><strong>${e(d.signature[0])}</strong><span>${e(d.signature[1])}</span></p></body></html>`;

const navigateur = await chromium.launch();
const vue = await navigateur.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
for (const d of travaux) {
  await vue.setContent(page(d));
  await vue.evaluate(() => document.fonts.ready);
  const trop = await vue.evaluate(() => {
    const t = document.querySelector('h1'); let c = parseFloat(getComputedStyle(t).fontSize);   // un titre long se réduit jusqu'à tenir
    while (c > 38 && t.getBoundingClientRect().width > 1072) { c -= 1; t.style.fontSize = c + 'px'; }
    const p = document.querySelector('.pied').getBoundingClientRect();
    return t.getBoundingClientRect().width > 1073 || p.bottom > 592 || document.body.scrollWidth > 1200 || document.body.scrollHeight > 630;
  });
  if (trop) throw new Error(`la carte « ${d.titre} » déborde`);
  await vue.screenshot({ path: d.sortie, type: 'jpeg', quality: 84 });
}
await navigateur.close();
