// TECH70C-2026-12-26 : « Écouter la page », sous la CSP réelle, en HTTPS local.
//   node ecoute.mjs [chromium] [firefox] [webkit]     (chromium par défaut)
// Le navigateur d'essai n'a pas de voix : une fausse synthèse vocale enregistre ce qui serait dit (aucun son).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as moteurs from 'playwright';
import { startHttpsServer } from './https.mjs';
import { figerHeureCabinet } from './lib.mjs';

const choisis = process.argv.slice(2).length ? process.argv.slice(2) : ['chromium'];
const axe = readFileSync(new URL('./node_modules/axe-core/axe.min.js', import.meta.url), 'utf8');
let total = 0; const echecs = [];
const serveur = await startHttpsServer(Number(process.env.PORT_ESSAI) || 8788);
const origine = serveur.origin || serveur.url || serveur;

const fausseVoix = ({ voix, duree }) => {
  window.dit = []; window.annule = 0;
  class Enonce { constructor(texte) { this.text = texte; } }
  let minuterie = null;
  const synthese = { speaking: false, pending: false, getVoices: () => voix, addEventListener() {}, removeEventListener() {},
    speak(e) { window.dit.push({ texte: e.text, voix: e.voice.name, debit: e.rate }); this.speaking = true; e.onstart && e.onstart({}); minuterie = setTimeout(() => { this.speaking = false; e.onend && e.onend({}); }, duree); },
    cancel() { window.annule++; clearTimeout(minuterie); this.speaking = false; } };
  Object.defineProperty(window, 'speechSynthesis', { value: synthese, configurable: true });
  Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: Enonce, configurable: true });
};
const LOCALE = { name: 'Thomas', lang: 'fr-FR', localService: true, default: true }, DISTANTE = { name: 'Google français', lang: 'fr-FR', localService: false, default: false };
const ROBOT = { name: 'Eddy (français (France))', lang: 'fr-FR', localService: true, default: false }, ANGLAISE = { name: 'Samantha', lang: 'en-US', localService: true, default: false };

const DITS = [['1/10 000', '1 sur 10 000'], ['5-8/10', '5 à 8 dixièmes'], ['à 7-8 ans', 'à 7 ou 8 ans'], ['Humphrey 24-2', 'Humphrey 24 2'], ['règle du 20-20-20', 'règle du 20 20 20'], ['de 9 h-20 h', 'de 9 heures à 20 heures'],
  ['sous 24-48 h', 'sous 24 à 48 heures'], ['24h/24', '24 heures sur 24'], ['1/3000', '1 sur 3000'], ['01 84 19 11 66', '01 84 19 11 66'], ['C2F6 : 4-5 semaines', 'C 2 F 6 : 4 à 5 semaines'], ['0,5-1,5 D', '0,5 à 1,5 dioptries'],
  ['3/10', '3 dixièmes'], ['le Dr Majoulet', 'le docteur Majoulet'], ['−3 D', 'moins 3 dioptries'], ['PIO > 21 mmHg', 'P I O plus de 21 millimètres de mercure'], ['à J7, SAMU', 'à jour 7, SAMU']];

for (const nom of choisis) {
  const navigateur = await moteurs[nom].launch();
  const essai = async (titre, largeur, slug, fn, { voix = [ANGLAISE, DISTANTE, ROBOT, LOCALE], duree = 20, reglage = '', ferme = false, ...options } = {}) => {
    total++;
    const contexte = await navigateur.newContext({ viewport: { width: largeur, height: 800 }, ignoreHTTPSErrors: true, locale: 'fr-FR', reducedMotion: 'reduce', ...options });
    contexte.setDefaultTimeout(12000);
    await figerHeureCabinet(contexte, ferme ? '2026-12-27T10:30:00+01:00' : '2026-12-28T10:30:00+01:00');
    await contexte.addInitScript(fausseVoix, { voix, duree });
    if (reglage) await contexte.addInitScript(r => localStorage.setItem('confort', r), reglage);
    const page = await contexte.newPage(), erreurs = [];
    page.on('pageerror', e => erreurs.push(e.message)); page.on('console', m => { if (m.type() === 'error') erreurs.push(m.text()); });
    try {
      await page.goto(`${origine}/${slug}`); await page.evaluate(() => document.fonts.ready);
      await fn(page);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'débordement horizontal');
      assert.deepEqual(erreurs, [], 'erreurs de console');
    } catch (e) { echecs.push(`${nom} ${largeur} /${slug} — ${titre} : ${e.message.split('\n')[0]}`); }
    await contexte.close();
  };
  const lancer = page => page.locator('.page-header [data-ecouter]').click();
  const dit = page => page.evaluate(() => window.dit.map(d => d.texte));

  await essai('page entière, du titre à la dernière réponse', 390, 'dmla', async page => {
    await lancer(page); await page.waitForFunction(() => !document.querySelector('.ecoute'), null, { timeout: 60000 });
    const t = await dit(page), tout = t.join(' ');
    assert.equal(t[0], await page.locator('.page-header h1').textContent().then(x => x.replace(/DMLA/g, 'D M L A').replace(/\s+/g, ' ').trim()), 'ne commence pas par le titre');
    assert.ok(t.length > 60, `lecture trop courte (${t.length} phrases)`);
    const question = (await page.locator('.qr-block h3.q').first().textContent()).replace(/\s+/g, ' ').trim().slice(0, 25);
    assert.ok(tout.includes(question.replace(/DMLA/g, 'D M L A')), 'questions fréquentes non lues');
    assert.ok(await page.locator('.qr-block h3.q button[aria-expanded="false"]').count() === 0, 'réponses non ouvertes pendant la lecture');
    for (const x of [/nouvelle fenêtre/, /Sommaire/, /Auteur et révision/, /https?:/, /\bdoi\b/i, /\bDMLA\b/, /[≥≤≈<>→×®]/]) assert.doesNotMatch(tout, x);
    assert.ok(t.every(p => p.length < 420), 'phrase trop longue');
    assert.equal(await page.locator('.ecoute-lu').count(), 0);
    assert.equal(await page.evaluate(() => document.activeElement.hasAttribute('data-ecouter')), true, 'le focus ne revient pas au bouton');
  }, { duree: 1 });

  // nombres, horaires, sigles : ce qui changerait le sens à l'oreille
  await essai('prononciation', 390, 'drusen', async page => {
    const r = await page.evaluate(async l => { const { prononcer } = await import(document.querySelector('script[src^="/ecoute.js"]').src); return l.map(prononcer); }, DITS.map(d => d[0]));
    assert.deepEqual(r, DITS.map(d => d[1]));
  });
  await essai('voix : locale, française, jamais celle qui envoie le texte', 390, 'drusen', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length > 1);
    assert.deepEqual(await page.evaluate(() => [...new Set(window.dit.map(d => d.voix))]), ['Thomas']);
  });
  await essai('aucune voix locale : message, rien n’est lu', 390, 'drusen', async page => {
    await lancer(page); await page.waitForFunction(() => /Aucune voix/.test(document.querySelector('.ecoute-titre')?.textContent || ''));
    assert.equal((await dit(page)).length, 0); assert.equal(await page.locator('.ecoute button').count(), 1);
    await page.locator('.ecoute button').click(); assert.equal(await page.locator('.ecoute').count(), 0);
  }, { voix: [ANGLAISE, DISTANTE] });

  for (const largeur of [390, 1366]) await essai('pause, reprise, parties, vitesse, fermeture', largeur, 'trou-maculaire', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length === 1);
    assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Pause');
    await page.locator('.ecoute button', { hasText: 'Pause' }).click(); await page.waitForTimeout(500);
    assert.equal((await dit(page)).length, 1, 'continue pendant la pause');
    await page.locator('.ecoute button', { hasText: 'Reprendre' }).click(); await page.waitForFunction(() => window.dit.length === 2);
    const t = await dit(page); assert.equal(t[1], t[0], 'ne reprend pas au début de la phrase');
    await page.locator('.ecoute button[aria-label="Partie suivante"]').click(); await page.locator('.ecoute button[aria-label="Partie suivante"]').click(); await page.waitForFunction(() => window.dit.length >= 4);
    const lu = page.locator('.ecoute-lu'); assert.equal(await lu.count(), 1);
    assert.match(await lu.evaluate(e => e.tagName), /^H[1-6]$/); assert.equal((await lu.textContent()).replace(/\s+/g, ' ').trim(), await page.locator('.ecoute-titre').textContent());
    await page.waitForTimeout(1700); const b = await lu.boundingBox(), h = await page.locator('.ecoute').boundingBox(); assert.ok(b.y > 70 && b.y + b.height < h.y, `passage lu hors de l’écran (${Math.round(b.y)}, lecteur à ${Math.round(h.y)})`);
    await page.locator('.ecoute button[aria-label="Partie précédente"]').click(); await page.waitForFunction(() => window.dit.length >= 5); assert.equal((await dit(page)).at(-1), (await dit(page))[2]);
    await page.locator('.ecoute button', { hasText: 'Plus lent' }).click(); await page.waitForFunction(() => window.dit.at(-1).debit < 0.8);
    assert.equal(await page.locator('.sticky-rdv').isVisible(), false, 'deux barres superposées');
    await page.keyboard.press('Escape'); assert.equal(await page.locator('.ecoute').count(), 0); assert.equal(await page.evaluate(() => document.documentElement.classList.contains('ecoute-active')), false);
    const n = (await dit(page)).length; await page.waitForTimeout(300); assert.equal((await dit(page)).length, n, 'continue après la fermeture');
  }, { duree: 60000 });

  // le simulateur de la page se charge pendant le défilement et pousse le passage lu
  await essai('passage lu à l’écran malgré une image qui se charge', 390, 'dmla', async page => {
    await lancer(page); for (let i = 0; i < 3; i++) await page.locator('.ecoute button[aria-label="Partie suivante"]').click();
    await page.waitForTimeout(1800); const b = await page.locator('.ecoute-lu').boundingBox(), h = await page.locator('.ecoute').boundingBox(); assert.ok(b.y > 70 && b.y + b.height < h.y, `passage lu à ${Math.round(b.y)}`);
  }, { duree: 60000 });
  await essai('le défilement du patient n’est pas repris', 390, 'glaucome', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length === 1);
    await page.mouse.move(200, 400); for (let i = 0; i < 10; i++) { await page.mouse.wheel(0, 500); await page.waitForTimeout(60); } await page.waitForFunction(() => scrollY > 1500); await page.waitForTimeout(500); const y = await page.evaluate(() => scrollY);
    await page.waitForFunction(() => window.dit.length > 6); assert.ok(Math.abs(await page.evaluate(() => scrollY) - y) < 50, 'la page est ramenée en arrière');
  }, { duree: 300 });

  await essai('phrase avalée par le navigateur : redite, puis message', 390, 'drusen', async page => {
    await page.evaluate(() => { const s = window.speechSynthesis; s.speak = e => { window.dit.push({ texte: e.text, debit: e.rate }); }; });
    await lancer(page); await page.waitForFunction(() => /s’est arrêtée/.test(document.querySelector('.ecoute-titre').textContent), null, { timeout: 15000 });
    const t = await dit(page); assert.equal(t.length, 3); assert.equal(new Set(t).size, 1); assert.equal(await page.locator('.ecoute-principal').textContent(), 'Reprendre');
  });
  await essai('cabinet fermé : le numéro n’est pas lu', 390, 'apres-operation', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length > 25);
    const tout = (await dit(page)).join(' '); assert.doesNotMatch(tout, /01 84 19 11 66/); assert.match(tout, /Cabinet actuellement fermé/);
  }, { duree: 1, ferme: true });
  await essai('tableau : chaque cellule avec sa colonne', 1366, 'apres-operation', async page => {
    await lancer(page); await page.waitForFunction(() => !document.querySelector('.ecoute'), null, { timeout: 60000 });
    const tout = (await dit(page)).join(' '); assert.match(tout, /À faire examiner immédiatement : Rougeur qui apparaît/); assert.match(tout, /N 2 O|protoxyde/); assert.match(tout, /24 heures sur 24/);
  }, { duree: 1 });
  // TECH70Q : une vidéo commentée et la lecture de la page ne parlent jamais en même temps
  await essai('une seule voix à la fois, page ou vidéo', 390, 'membrane-epiretinienne', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length === 1);
    await page.evaluate(() => { document.querySelector('video').play().catch(() => {}); });
    await page.waitForFunction(() => document.querySelector('.ecoute-principal').textContent === 'Reprendre'); assert.equal(await page.evaluate(() => window.speechSynthesis.speaking), false, 'la page parle pendant la vidéo');
    await page.locator('.ecoute-principal').click(); await page.waitForFunction(() => window.dit.length === 2); assert.equal(await page.evaluate(() => document.querySelector('video').paused), true, 'la vidéo parle pendant la lecture');
  }, { duree: 60000 });
  await essai('page quittée : la voix s’arrête', 390, 'dmla', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length === 1); const n = await page.evaluate(() => window.annule);
    await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pagehide'))); assert.ok(await page.evaluate(() => window.annule) > n); assert.equal(await page.locator('.ecoute').count(), 0);
  }, { duree: 60000 });
  await essai('le contraste et la taille ne changent pas quand on écoute', 390, 'dmla', async page => {
    await lancer(page); assert.equal(await page.evaluate(() => localStorage.getItem('confort')), null); assert.equal(await page.evaluate(() => document.documentElement.classList.contains('contraste')), false);
  });

  for (const [largeur, reglage] of [[320, 'texte-3'], [390, ''], [390, 'texte-3 contraste'], [1366, ''], [1366, 'contraste']]) await essai(`axe ${reglage}`, largeur, 'vitrectomie', async page => {
    await lancer(page); await page.waitForFunction(() => window.dit.length === 1);
    const boites = await page.locator('.ecoute button').evaluateAll(b => b.map(x => { const r = x.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight]; }));
    assert.ok(boites.length === 5 && boites.every(([l, h, dedans]) => l >= 44 && h >= 44 && dedans), `boutons trop petits ou hors de l’écran (${JSON.stringify(boites)})`);
    if (nom !== 'chromium') return;
    const cdp = await page.context().newCDPSession(page); await cdp.send('Runtime.evaluate', { expression: axe });
    const r = await page.evaluate(() => window.axe.run({ include: [['.ecoute'], ['.page-header']] }, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag2aaa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } }));
    assert.deepEqual(r.violations.flatMap(v => v.nodes.map(n => `${v.id} ${n.target} ${n.any[0]?.data?.contrastRatio || ''}`)), []);
  }, { duree: 60000, reglage });
  await navigateur.close();
}
await serveur.close?.();
console.log(`écoute : ${total} scénario(s) sur ${choisis.join(', ')}, ${echecs.length} échec(s).`);
for (const e of echecs) console.log('  ÉCHEC', e);
process.exit(echecs.length ? 1 : 0);
