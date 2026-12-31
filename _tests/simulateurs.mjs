// TECH69BI-2026-12-12 : les deux simulateurs, sous la CSP réelle, en HTTPS local.
//   node simulateurs.mjs [chromium] [firefox] [webkit] [/page …]     (chromium et toutes les pages par défaut)
// Vérifie surtout ce qui échouerait en silence : un flou qui ne s'applique pas (toutes les distances paraîtraient nettes).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as moteurs from 'playwright';
import { startHttpsServer } from './https.mjs';

const demandes = process.argv.slice(2), seules = demandes.filter(a => a.startsWith('/')).map(a => a.slice(1));
const choisis = demandes.some(a => !a.startsWith('/')) ? demandes.filter(a => !a.startsWith('/')) : ['chromium'];
const axe = readFileSync(new URL('./node_modules/axe-core/axe.min.js', import.meta.url), 'utf8');
const IMPLANTS = ['cataracte', 'implants-monofocaux', 'implants-multifocaux'];
const VISION = { dmla: 'dmla', 'membrane-epiretinienne': 'mer', 'trou-maculaire': 'trou_maculaire', 'decollement-posterieur-vitre': 'dpv',
  'flashs-phosphenes-myodesopsies': 'dpv', 'decollement-retine': 'decollement', 'retinopathie-diabetique': 'diabete', pathologies: null };
let total = 0; const echecs = [];
const serveur = await startHttpsServer(Number(process.env.PORT_ESSAI) || 8799);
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
    if (seules.length && !seules.includes(slug)) return;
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

  // TECH70B-2026-12-26 : la bulle de gaz. Dans l'œil, le gaz est toujours en haut du dessin, quelle que soit la position de la tête ; dans la
  // vue du patient (tête droite), il est en bas. Tant qu'il reste du gaz, l'interdit de l'avion et du protoxyde d'azote est affiché.
  for (const largeur of [390, 1366]) await essai('bulle de gaz', largeur, 'apres-operation', async (page, demandes) => {
    assert.ok(!demandes.some(d => /bulle\.js|vision\.js/.test(d)), 'simulateur chargé avant que le patient s’en approche');
    await ouvrir(page);
    const point = (rang, x, y) => page.evaluate(([rang, x, y]) => { const c = document.querySelectorAll('.sim canvas')[rang]; return [...c.getContext('2d').getImageData(Math.round(c.width * x), Math.round(c.height * y), 1, 1).data].slice(0, 3); }, [rang, x, y]);
    const blanc = c => c.every(v => v > 245), conduite = () => page.locator('.sim-conduite').textContent();
    for (const [rang, haut, bas] of [[0, 0.2, 0.78], [1, 0.16, 0.64]]) {
      await page.locator('.sim-segments button').nth(rang).click(); await regler(page, 50);
      assert.ok(blanc(await point(0, 0.42, haut)), `gaz absent en haut de l’œil (position ${rang})`);
      assert.ok(!blanc(await point(0, 0.42, bas)), `gaz en bas de l’œil (position ${rang})`);
    }
    await page.locator('.sim-segments button').nth(0).click();
    await regler(page, 0); const debut = (await nettete(page))[1]; await regler(page, 50); const milieu = (await nettete(page))[1]; await regler(page, 100); const fin = (await nettete(page))[1];
    assert.ok(milieu > debut * 1.3 && fin > milieu * 1.2, `la vue ne redevient pas nette (${[debut, milieu, fin].map(v => v.toFixed(2)).join(' / ')})`);
    assert.match(await conduite(), /examen que la bulle a disparu.*3.mois après l’opération/); await regler(page, 95); assert.match(await conduite(), /ni avion, ni montagne, ni protoxyde.*3.mois/);
    const repos = await empreinte(page); await page.waitForTimeout(500); assert.equal(await empreinte(page), repos, 'l’image bouge sans action du lecteur (WCAG 2.2.2)');
    const noms = await page.locator('.sim canvas').evaluateAll(c => c.map(x => x.getAttribute('aria-label') || '')); assert.ok(noms.every(n => n.length > 30), 'toile sans description');
    await page.locator('.sim-segments button').nth(1).click(); assert.match(await page.locator('.sim-stade').textContent(), /au milieu/, 'titre de la mauvaise position');
    // la carte : « Imprimer la carte » n'imprime qu'elle
    await page.evaluate(() => { window.print = () => { window.imprime = document.documentElement.className; }; });
    await page.locator('.carte-gaz-bloc button').click(); await page.waitForFunction(() => /imprimer-frise/.test(window.imprime || ''));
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

  for (const [slug, reglage] of [['dmla', ''], ['cataracte', ''], ['dmla', 'texte-3 contraste'], ['cataracte', 'texte-3 contraste'], ['pathologies', 'contraste'], ['apres-operation', ''], ['apres-operation', 'texte-3 contraste']]) for (const largeur of [360, 1366]) await essai(`axe ${reglage}`, largeur, slug, async page => {
    if (reglage) { await page.evaluate(r => localStorage.setItem('confort', r), reglage); await page.reload(); await page.evaluate(() => document.fonts.ready); }
    await ouvrir(page);
    if (nom !== 'chromium') return;
    const cdp = await page.context().newCDPSession(page); await cdp.send('Runtime.evaluate', { expression: axe });
    const r = await page.evaluate(() => window.axe.run('.simulation', { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag2aaa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } }));
    assert.deepEqual(r.violations.flatMap(v => v.nodes.map(n => `${v.id} ${n.target} ${n.any[0]?.data?.contrastRatio || ''}`)), []);
  });
  // TECH70H-2026-12-27 — /pathologies, « Que voyez-vous ? » : chaque gêne change l’image, donne le délai et une fiche ; refermer rend la vue
  // normale. Accueil, « Spécialités » : la ligne lue éclaire sa partie de l’œil, et elle seule (le 27/12, l’œil restait éteint sans qu’un test le voie).
  const vue = page => page.evaluate(() => { const c = document.querySelector('vue-patient canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let h = 0; for (let i = 0; i < d.length; i += 41) h = (h * 31 + d[i]) >>> 0; return h; });
  for (const largeur of [390, 1366]) await essai('que voyez-vous', largeur, 'pathologies', async page => {
    await page.locator('vue-patient').scrollIntoViewIfNeeded(); await page.waitForSelector('vue-patient canvas');
    const boutons = page.locator('.vue button.vue-signe'), images = new Set(); assert.equal(await boutons.count(), 5);
    await page.waitForTimeout(500); const normale = await vue(page);
    for (let i = 0; i < 5; i++) {
      await boutons.nth(i).press('Enter'); await page.waitForTimeout(900);
      assert.equal(await page.locator('.vue button[aria-expanded="true"]').count(), 1);
      const reponse = page.locator('.vue li').nth(i).locator('.vue-reponse'); assert.ok(await reponse.isVisible(), 'réponse masquée');
      assert.ok(await reponse.locator('a[href^="/"]').isVisible(), 'pas de fiche proposée'); images.add(await vue(page));
    }
    if (nom === 'chromium') {   // la scène s’anime 0,7 s après le chargement : browser.mjs peut passer avant, l’accessibilité se vérifie donc ici, réponse ouverte
      const cdp = await page.context().newCDPSession(page); await cdp.send('Runtime.evaluate', { expression: axe });
      const r = await page.evaluate(() => window.axe.run('.vue', { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag2aaa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } }));
      assert.deepEqual(r.violations.flatMap(v => v.nodes.map(n => `${v.id} ${n.target} ${n.any[0]?.data?.contrastRatio || ''}`)), []);
    }
    images.delete(normale); assert.ok(images.size >= 4, `${images.size} images différentes de la vue normale (4 au moins)`);
    await boutons.nth(4).press('Enter'); await page.waitForTimeout(900);
    assert.equal(await vue(page), normale, 'vue normale non rétablie'); assert.match(await page.locator('.vue-legende').textContent(), /Vision normale/);
  }, { reducedMotion: 'reduce' });
  for (const largeur of [390, 1366]) await essai('que voyez-vous : la liste ne change pas de hauteur au chargement', largeur, 'pathologies', async page => {
    let ouvrirCode; const attente = new Promise(f => { ouvrirCode = f; });
    await page.route('**/simulateurs/regard.js*', async r => { await attente; await r.continue(); }); await page.reload(); await page.evaluate(() => document.fonts.ready);
    const h = () => page.evaluate(() => Math.round(document.querySelector('.vue ul').getBoundingClientRect().height));
    await page.locator('.vue ul').scrollIntoViewIfNeeded(); const avant = await h(); ouvrirCode(); await page.waitForSelector('.vue button.vue-signe');
    assert.ok(Math.abs(await h() - avant) <= 2, `liste de ${avant} px, puis ${await h()} px`);
  });
  // 28/12 : arrivé au clavier sur un des cinq liens avant l'animation, le lecteur garde sa place quand le lien devient un bouton
  await essai('que voyez-vous : la place au clavier est gardée au chargement', 1366, 'pathologies', async page => {
    let ouvrirCode; const attente = new Promise(f => { ouvrirCode = f; });
    await page.route('**/simulateurs/regard.js*', async r => { await attente; await r.continue(); }); await page.reload();
    await page.locator('.vue li > a').nth(2).focus(); const haut = await page.evaluate(() => scrollY); ouvrirCode(); await page.waitForSelector('.vue button.vue-signe');
    assert.equal(await page.evaluate(() => [...document.querySelectorAll('.vue li')].findIndex(li => li.contains(document.activeElement) && document.activeElement.matches('button.vue-signe'))), 2, 'place perdue');
    assert.ok(Math.abs(await page.evaluate(() => scrollY) - haut) <= 2, 'la page a sauté');
  });
  for (const largeur of [390, 1366]) await essai('œil des spécialités', largeur, '', async page => {
    for (const [i, zone] of ['retine', 'macula', 'vitre', 'cristallin', 'nerf', 'oeil'].entries()) {
      await page.evaluate(i => { const l = document.querySelectorAll('.accueil-ligne[data-zone]')[i]; scrollTo({ top: l.getBoundingClientRect().top + scrollY - innerHeight * 0.45, behavior: 'instant' }); }, i);
      await page.waitForTimeout(700);
      assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll('.atlas > [class^="at-"]')].filter(g => { const c = getComputedStyle(g); return c.visibility === 'visible' && c.opacity > 0.9; }).map(g => g.getAttribute('class'))), ['at-' + zone]);
    }
  });
  // 31/12, demande du Dr Majoulet : sur téléphone, l’œil en petit, en haut à droite du texte ; il disparaissait dans Safari (écran de moins de 704 px de haut)
  for (const [largeur, hauteur] of [[320, 568], [390, 664], [390, 844]]) await essai(`œil en haut à droite du texte lu, écran de ${hauteur} px`, largeur, '', async page => {
    await page.setViewportSize({ width: largeur, height: hauteur });
    const releve = () => page.evaluate(() => {
      const oeil = document.querySelector('.atlas-cadre'), l = document.querySelector(`.accueil-ligne[data-zone="${oeil.dataset.zone}"]`), r = document.createRange(); r.selectNodeContents(l.querySelector('h3'));
      const a = oeil.getBoundingClientRect(), b = l.getBoundingClientRect(), p = l.querySelector('p').getBoundingClientRect(), e = document.querySelector('header.site-header').getBoundingClientRect();
      return { zone: oeil.dataset.zone, sousEntete: a.top - e.bottom, bas: a.bottom, surTexte: p.top - a.bottom, dansLigne: a.top - b.top, droite: Math.abs(b.right - a.right), titre: a.left - r.getBoundingClientRect().right };
    });
    const vues = new Set(); const [debut, fin] = await page.evaluate(() => { const l = document.querySelectorAll('.accueil-ligne[data-zone]'), e = document.querySelector('header.site-header').getBoundingClientRect().bottom; return [l[0], l[5]].map((x, i) => x.getBoundingClientRect().top + scrollY - e - (i ? 4 : 120)); });
    const pas = Array.from({ length: 25 }, (_, i) => debut + (fin - debut) * i / 24);
    for (const y of [...pas, ...pas.toReversed()]) {
      await page.evaluate(y => scrollTo({ top: y, behavior: 'instant' }), Math.floor(y)); await page.waitForTimeout(60); const m = await releve(); vues.add(m.zone);
      assert.ok(m.surTexte >= 0 && m.dansLigne >= 8 && m.droite <= 1 && m.titre >= 4, `${m.zone} : œil mal placé ${JSON.stringify(m)}`);
      assert.ok(m.sousEntete >= 0 && m.bas <= hauteur - 69, `${m.zone} : œil hors de la partie visible ${JSON.stringify(m)}`);
    }
    assert.equal(vues.size, 6, `parties éclairées : ${[...vues].join(', ')}`);
  }, { reducedMotion: 'reduce' });
  // 28/12, demande du Dr Majoulet : « la souris est sur le texte, mais le schéma n’est pas en regard »
  for (const largeur of [1024, 1366, 1920]) await essai('œil en face de la spécialité survolée, puis de celle lue au défilement', largeur, '', async page => {
    const mesure = i => page.evaluate(i => { const l = document.querySelectorAll('.accueil-ligne[data-zone]')[i], r = l.getBoundingClientRect(), a = document.querySelector('.atlas').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, ecart: Math.abs(a.top + a.height / 2 - r.top - r.height / 2), zone: document.querySelector('.atlas-cadre').dataset.zone === l.dataset.zone, chapo: a.top - document.querySelector('#specialites .accueil-chapo').getBoundingClientRect().bottom }; }, i);
    const amener = (i, f) => page.evaluate(([i, f]) => { const r = document.querySelectorAll('.accueil-ligne[data-zone]')[i].getBoundingClientRect(); scrollTo({ top: r.top + r.height / 2 + scrollY - innerHeight * f, behavior: 'instant' }); }, [i, f]);
    for (const f of [0.25, 0.75]) for (let i = 0; i < 6; i++) {
      await page.mouse.move(4, 4); await amener(i, f); await page.waitForTimeout(80); const l = await mesure(i); await page.mouse.move(l.x, l.y); await page.waitForTimeout(80); const m = await mesure(i);
      assert.ok(m.zone, `ligne ${i + 1} survolée à ${f * 100} % de l’écran : une autre partie de l’œil est éclairée`); assert.ok(m.ecart <= 2, `ligne ${i + 1} survolée à ${f * 100} % de l’écran : œil à ${Math.round(m.ecart)} px du texte`); assert.ok(m.chapo >= 8, `ligne ${i + 1} : l’œil touche le chapô (${Math.round(m.chapo)} px)`);
    }
    await page.mouse.move(4, 4); for (const i of [0, 3, 5]) { await amener(i, 0.55); await page.waitForTimeout(200); const m = await mesure(i); assert.ok(m.zone && m.ecart <= 2, `ligne ${i + 1} lue au défilement : œil à ${Math.round(m.ecart)} px`); }
  }, { reducedMotion: 'reduce' });
  await essai('réseau coupé : les cinq gênes restent des liens', 390, 'pathologies', async page => {
    await page.route('**/simulateurs/regard.js*', r => r.abort()); await page.reload();
    await page.locator('.vue').scrollIntoViewIfNeeded(); await page.waitForFunction(() => !document.querySelector('.vue-prete'));   // l’échec du chargement rend les liens d’origine
    assert.equal(await page.locator('.vue li > a').filter({ visible: true }).count(), 5);
    assert.equal(await page.locator('.vue li > a .conduite').filter({ visible: true }).count(), 5, 'délais masqués');
  }, { toleree: /ERR_FAILED|NetworkError|Failed to load|Load failed|blocked/ });
  await navigateur.close();
}
await serveur.close?.();
console.log(`simulateurs : ${total} scénario(s) sur ${choisis.join(', ')}, ${echecs.length} échec(s).`);
for (const e of echecs) console.log('  ÉCHEC', e);
process.exit(echecs.length ? 1 : 0);
