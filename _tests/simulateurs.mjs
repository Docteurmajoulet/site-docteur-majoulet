// TECH69BI-2026-12-12 : les deux simulateurs, sous la CSP réelle, en HTTPS local.
//   node simulateurs.mjs [chromium] [firefox] [webkit]     (chromium par défaut)
// Vérifie surtout ce qui échouerait en silence : un flou qui ne s'applique pas (toutes les distances paraîtraient nettes).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as moteurs from 'playwright';
import { startHttpsServer } from './https.mjs';

const choisis = process.argv.slice(2).length ? process.argv.slice(2) : ['chromium'];
const axe = readFileSync(new URL('./node_modules/axe-core/axe.min.js', import.meta.url), 'utf8');
const IMPLANTS = ['cataracte', 'implants-monofocaux', 'implants-multifocaux'];
const VISION = { dmla: 'dmla', 'membrane-epiretinienne': 'mer', 'trou-maculaire': 'trou_maculaire', 'decollement-posterieur-vitre': 'dpv',
  'flashs-phosphenes-myodesopsies': 'dpv', 'decollement-retine': 'decollement', 'retinopathie-diabetique': 'diabete', pathologies: null };
let total = 0; const echecs = [];
const serveur = await startHttpsServer(8799);
const origine = serveur.origin || serveur.url || serveur;

// netteté : écart moyen entre pixels voisins d'une toile (une image floue en a peu)
const nettete = page => page.evaluate(() => [...document.querySelectorAll('.sim canvas')].filter(c => c.offsetWidth).map(c => {
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0;
  for (let i = 0; i < d.length - 4; i += 4) { s += Math.abs(d[i] - d[i + 4]); }
  return s / (d.length / 4);
}));
const empreinte = page => page.evaluate(() => { const c = [...document.querySelectorAll('.sim canvas')].find(c => c.offsetWidth); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let h = 0; for (let i = 0; i < d.length; i += 41) { h = (h * 31 + d[i]) | 0; } return h; });
const regler = async (page, v) => {
  const duo = page.locator('.sim-duo:not([hidden]) button');   // corps flottants : deux boutons, pas de curseur
  if (await duo.count()) {
    await duo.nth(v >= 50 ? 1 : 0).click();
    // « Avec des éclairs » : un éclair suit le clic (relecture du 21/12). L'image n'est comparée qu'une fois l'éclair fini.
    await page.waitForFunction(() => !document.querySelector('retinal-vision-simulator').boucle);
    return;
  }
  await page.evaluate(v => { const r = document.querySelector('.sim input[type="range"]'); r.value = v; r.dispatchEvent(new Event('input')); return new Promise(f => requestAnimationFrame(() => requestAnimationFrame(f))); }, v);
};

for (const nom of choisis) {
  const navigateur = await moteurs[nom].launch();
  const essai = async (titre, largeur, slug, fn, { toleree, ...options } = {}) => {
    total++;
    const contexte = await navigateur.newContext({ viewport: { width: largeur, height: 900 }, ignoreHTTPSErrors: true, locale: 'fr-FR', ...options });
    contexte.setDefaultTimeout(12000);
    const page = await contexte.newPage(), erreurs = [];
    page.on('pageerror', e => erreurs.push(e.message));
    page.on('console', m => { if (m.type() === 'error') erreurs.push(m.text()); });
    try {
      const demandes = []; page.on('request', r => demandes.push(new URL(r.url()).pathname));
      await page.goto(`${origine}/${slug}`); await page.evaluate(() => document.fonts.ready);
      await fn(page, demandes);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'débordement horizontal');
      assert.deepEqual(erreurs.filter(e => !toleree || !toleree.test(e)), [], 'erreurs de console');
    } catch (e) { echecs.push(`${nom} ${largeur} /${slug} — ${titre} : ${e.message.split('\n')[0]}`); }
    await contexte.close();
  };
  const ouvrir = async page => { await page.locator('.simulation').scrollIntoViewIfNeeded(); await page.waitForSelector('.sim canvas'); await page.waitForFunction(() => [...document.querySelectorAll('.sim canvas')].some(c => c.offsetWidth && c.width !== 300 && c.getAttribute('aria-label'))); };

  for (const largeur of [390, 1366]) for (const slug of IMPLANTS) await essai('implants', largeur, slug, async (page, demandes) => {
    assert.ok(!demandes.some(d => /implants\.js|simulateurs\.css/.test(d)), 'simulateur chargé avant que le patient s’en approche');
    await ouvrir(page);
    const bouton = i => page.locator('.sim-onglets button').nth(i);
    await bouton(0).click(); const loin = await nettete(page);      // monofocal réglé de loin : loin net, près flou
    await bouton(3).click(); const pres = await nettete(page);      // réglé de près : l'inverse
    await bouton(2).click(); const tri = await nettete(page);       // trifocal : net aux trois distances
    assert.equal(loin.length, 3);
    assert.ok(loin[0] > pres[0] * 1.5, `vision de loin : pas de différence de netteté (${loin[0].toFixed(2)} / ${pres[0].toFixed(2)})`);
    assert.ok(pres[2] > loin[2] * 2, `vision de près : pas de différence de netteté (${pres[2].toFixed(2)} / ${loin[2].toFixed(2)})`);
    assert.ok(tri[0] > pres[0] * 1.3 && tri[1] > loin[1] * 1.3 && tri[2] > loin[2] * 1.5, 'le trifocal n’est pas net aux trois distances');
    assert.equal(await page.locator('.sim-onglets [aria-pressed="true"]').count(), 1);
    await page.locator('.sim-segments button').nth(1).click();
    assert.equal((await nettete(page)).length, 1, 'scène de nuit');
    const noms = await page.locator('.sim canvas').evaluateAll(c => c.map(x => x.getAttribute('aria-label')));
    assert.ok(noms.every(n => n && /Trifocal/.test(n)), 'toile sans description');
  });

  for (const largeur of [390, 1366]) for (const [slug, maladie] of Object.entries(VISION)) await essai('vision', largeur, slug, async (page, demandes) => {
    const eloigne = await page.evaluate(() => document.querySelector('.simulation').getBoundingClientRect().top + scrollY > innerHeight + 560);   // sur /pathologies, il est presque à l'écran dès l'ouverture
    assert.ok(!eloigne || !demandes.some(d => /vision\.js/.test(d)), 'simulateur chargé avant que le patient s’en approche');
    await ouvrir(page);
    if (maladie) assert.equal(await page.evaluate(() => document.querySelector('retinal-vision-simulator').maladie), maladie);
    assert.equal(await page.locator('.sim-pilules:not(.sim-duo) button').count(), 6);
    await regler(page, 100); const atteinte = await empreinte(page);
    await page.locator('.sim-comparer').click(); const normale = await empreinte(page); assert.notEqual(atteinte, normale, 'la vision normale est identique à la maladie');
    await page.locator('.sim-comparer').click(); assert.equal(await empreinte(page), atteinte);
    await page.locator('.sim-cadre').focus(); await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight');
    await page.waitForFunction(() => !document.querySelector('retinal-vision-simulator').boucle && document.querySelector('retinal-vision-simulator').etat.x > 0.1);
    assert.notEqual(await empreinte(page), atteinte, 'le regard ne se déplace pas au clavier');
    const repos = await empreinte(page); await page.waitForTimeout(900);
    assert.equal(await empreinte(page), repos, 'l’image bouge sans action du lecteur (WCAG 2.2.2)');
    assert.equal(await page.locator('.sim-cadre').evaluate(e => getComputedStyle(e).touchAction), 'pan-y pinch-zoom', 'le doigt ne fait plus défiler ou zoomer la page');
    await page.locator('.sim-segments button').nth(1).click(); assert.notEqual(await empreinte(page), repos);
  });

  // Relecture du 21/12 : « Avec des éclairs » annonçait des éclairs que l'image ne montrait pas tant que le regard ne bougeait pas.
  // Un éclair suit le clic (action du lecteur), puis l'image redevient fixe. Le clic et la mesure se font dans la page, sans aller-retour.
  await essai('éclair au clic, puis image fixe', 390, 'decollement-posterieur-vitre', async page => {
    await ouvrir(page); const seuls = await empreinte(page);
    const pendant = await page.evaluate(() => new Promise(fin => {
      const s = document.querySelector('retinal-vision-simulator');
      document.querySelectorAll('.sim-duo:not([hidden]) button')[1].click();
      const voir = () => {
        if (s.etat.eclair > 0.3) {
          const c = [...document.querySelectorAll('.sim canvas')].find(c => c.offsetWidth); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
          let h = 0; for (let i = 0; i < d.length; i += 41) { h = (h * 31 + d[i]) | 0; } fin(h);
        } else if (!s.boucle) { fin(null); } else { requestAnimationFrame(voir); }
      };
      requestAnimationFrame(voir);
    }));
    assert.ok(pendant !== null && pendant !== seuls, 'éclair annoncé mais invisible après le clic');
    await page.waitForFunction(() => !document.querySelector('retinal-vision-simulator').boucle);
    const repos = await empreinte(page); await page.waitForTimeout(900);
    assert.equal(await empreinte(page), repos, 'l’image bouge sans action du lecteur (WCAG 2.2.2)');
  });

  await essai('diabète au début : image inchangée', 390, 'retinopathie-diabetique', async page => {
    await ouvrir(page); await regler(page, 10); const debut = await empreinte(page);
    await page.locator('.sim-comparer').click(); assert.equal(await empreinte(page), debut);
  });
  await essai('animations réduites : pas d’inertie', 390, 'flashs-phosphenes-myodesopsies', async page => {
    await ouvrir(page); await regler(page, 100); await page.locator('.sim-cadre').focus(); await page.keyboard.press('ArrowRight');
    assert.equal(await page.evaluate(() => Boolean(document.querySelector('retinal-vision-simulator').boucle)), false);
    const avec = await empreinte(page); await regler(page, 10); assert.notEqual(await empreinte(page), avec, 'éclair annoncé mais invisible');
  }, { reducedMotion: 'reduce' });

  await essai('réseau coupé : section masquée', 390, 'dmla', async page => {
    await page.route('**/simulateurs/vision.js*', r => r.abort()); await page.reload();
    await page.locator('.simulation').scrollIntoViewIfNeeded(); await page.waitForFunction(() => document.querySelector('.simulation').hidden);
  }, { toleree: /ERR_FAILED|NetworkError|Failed to load|Load failed|blocked/ });

  for (const [slug, reglage] of [['dmla', ''], ['cataracte', ''], ['dmla', 'texte-3 contraste'], ['cataracte', 'texte-3 contraste'], ['pathologies', 'contraste']]) for (const largeur of [360, 1366]) await essai(`axe ${reglage}`, largeur, slug, async page => {
    if (reglage) { await page.evaluate(r => localStorage.setItem('confort', r), reglage); await page.reload(); await page.evaluate(() => document.fonts.ready); }
    await ouvrir(page);
    if (nom !== 'chromium') return;
    const cdp = await page.context().newCDPSession(page); await cdp.send('Runtime.evaluate', { expression: axe });
    const r = await page.evaluate(() => window.axe.run('.simulation', { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag2aaa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } }));
    assert.deepEqual(r.violations.flatMap(v => v.nodes.map(n => `${v.id} ${n.target} ${n.any[0]?.data?.contrastRatio || ''}`)), []);
  });
  await navigateur.close();
}
await serveur.close?.();
console.log(`simulateurs : ${total} scénario(s) sur ${choisis.join(', ')}, ${echecs.length} échec(s).`);
for (const e of echecs) console.log('  ÉCHEC', e);
process.exit(echecs.length ? 1 : 0);
