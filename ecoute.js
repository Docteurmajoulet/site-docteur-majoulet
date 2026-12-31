/* ecoute.js — docteurmajoulet.com — TECH70C-2026-12-26 : « Écouter la page »
   Lecture de la fiche à voix haute, pour les patients qui lisent mal ou plus du tout (DMLA, trou maculaire, œil opéré).
   La voix est celle de l’appareil (Web Speech API). Seules les voix locales sont acceptées (localService) : certaines voix de Chrome et
   d’Edge envoient le texte à Google ou à Microsoft, et le site ne transmet rien à des tiers. Aucun fichier son, aucun service extérieur.
   Le lecteur suit ce qui est affiché (cabinet ouvert ou fermé compris), ouvre les réponses des questions fréquentes au fil de la lecture
   et passe les sources, les boutons, les schémas (leur légende est lue) et le bloc de l’auteur.
   CSP du site : ni HTML écrit par script, ni style="" ; styles dans main.css (TECH70C). */
const synthese = window.speechSynthesis;
const article = document.querySelector('article.pathology-content');
const lanceur = document.querySelector('.page-header [data-ecouter]');

/* ---------- 1. Ce qui se lit ---------- */
const IGNORES = 'nav, svg, picture, img, video, script, noscript, [aria-hidden="true"], .sr-only, .cta-actions, [class*="btn"], .cta-block, .eeat-block, .related-pathologies, .simulation, ' +
    '.travaux-block, .video-bloc, .carte-gaz, .carte-gaz-intro, .frise-imprimer, thead';
const SOURCES = /^(sources-et-references|pour-aller-plus-loin-donnees-scientifiques|publications-scientifiques)$/;
const BLOCS = /^(ADDRESS|ARTICLE|ASIDE|BLOCKQUOTE|DD|DETAILS|DIV|DL|DT|FIGCAPTION|FIGURE|H[1-6]|LI|OL|P|SECTION|SUMMARY|TABLE|TBODY|TR|UL)$/;
const affiche = el => getComputedStyle(el).display !== 'none' || el.matches('.qr-reponse');

function enLigne(el) {
    let texte = '';
    for (const n of el.childNodes) {
        if (n.nodeType === 3) { texte += n.nodeValue; }
        else if (n.nodeType === 1) { texte += morceau(n); }
    }
    return texte;
}
/* un élément affiché en bloc à l’intérieur d’un lien (cartes) : une phrase à part */
function morceau(n) {
    if (n.matches(IGNORES) || !affiche(n)) { return ''; }
    if (n.localName === 'br') { return ', '; }
    return /^(inline|contents|ruby)/.test(getComputedStyle(n).display) ? enLigne(n) : '. ' + enLigne(n) + '. ';
}

function collecter(racine) {
    const blocs = [];
    let dansSources = false;
    const ajouter = (el, texte, titre) => { if (/[\wÀ-ÿ]/.test(texte)) { blocs.push({ el, titre: !!titre, texte: texte.replace(/\s+/g, ' ').replace(/([.!?…:;,])(?:\s*[.])+/g, '$1').replace(/^[\s.,]+/, '').trim() }); } };
    const visiter = el => {
        if (/^H2$/.test(el.tagName)) { dansSources = SOURCES.test(el.id); }
        if (dansSources && el.tagName !== 'SECTION' && el.tagName !== 'DIV') { return; }
        if (el.matches(IGNORES) || !affiche(el)) { return; }
        /* volet replié (hors questions fréquentes) : le patient ne l’a pas ouvert, il n’est pas lu */
        if (el.matches('.volet-titre') && el.querySelector('[aria-expanded="false"]')) { return; }
        if (/^H[1-6]$/.test(el.tagName)) { ajouter(el, enLigne(el), true); return; }
        if (el.matches('.key-fact')) { ajouter(el, [...el.children].map(enLigne).join(', ')); return; }
        if (el.tagName === 'TR') {
            const entetes = [...el.closest('table').querySelectorAll('thead th')].map(enLigne);
            ajouter(el, [...el.children].map((c, i) => (i && (c.dataset.label || entetes[i]) ? (c.dataset.label || entetes[i]) + ' : ' : '') + enLigne(c)).join('. '));
            return;
        }
        let texte = '';
        const vider = () => { ajouter(el, (el.tagName === 'FIGCAPTION' ? 'Image : ' : '') + texte); texte = ''; };
        for (const n of el.childNodes) {
            if (n.nodeType === 3) { texte += n.nodeValue; continue; }
            if (n.nodeType !== 1) { continue; }
            if (BLOCS.test(n.tagName)) { if (/[\wÀ-ÿ]/.test(texte)) { vider(); } visiter(n); }
            else { texte += morceau(n); }
        }
        if (/[\wÀ-ÿ]/.test(texte)) { vider(); }
    };
    visiter(racine);
    return blocs;
}

/* ---------- 2. Comment cela se dit : sigles épelés, abréviations et unités en toutes lettres ---------- */
const MOTS = /^(LASIK|SAMU|MEOPA|AREDS2?|SMILE|MARINA|ANCHOR|DIMS|MIGS|ISO|XEN|[IVX]+)$/;
const nombre = x => Number(x.replace(',', '.'));
/* « 3-4 semaines » : 3 à 4 ; « à 7-8 ans » : à 7 ou 8 ; « Humphrey 24-2 » n’est pas un intervalle */
const intervalle = (m, a, debut, fin) => (a || '') + debut + (nombre(fin) < nombre(debut) ? ' ' : a ? ' ou ' : ' à ');
export function prononcer(texte) {
    return texte
        .replace(/[\u00a0\u202f\u2009]/g, ' ').replace(/[\u00ad\u200b\u2060]/g, '')
        .replace(/N₂O|N2O/g, 'N 2 O').replace(/24 ?h ?\/ ?24/g, '24 heures sur 24').replace(/\bDrs?\.? (?=[A-ZÀ-Ý])/g, 'docteur ').replace(/\bn° ?/g, 'numéro ')
        .replace(/(\d) ?\/ ?(\d+(?: 000)+|\d*000)\b/g, '$1 sur $2').replace(/\d+(?:-\d+){2,}/g, m => m.replace(/-/g, ' '))   /* 1/10 000 ; 20-20-20 */
        .replace(/(à )?(\d+(?:,\d+)?) ?[-–] ?(?=(\d+(?:,\d+)?))/g, intervalle).replace(/(\d) ?\/ ?10\b/g, '$1 dixièmes').replace(/(^|\D)1 dixièmes/g, '$11 dixième')
        .replace(/(\d) ?h ?(\d\d)\b/g, '$1 heures $2').replace(/(\d) ?h\b/g, '$1 heures').replace(/(^|\D)1 heures/g, '$11 heure').replace(/heures? ?[-–] ?(?=\d)/g, m => m.replace(/ ?[-–] ?$/, ' à '))
        .replace(/(\d) ?mmHg/g, '$1 millimètres de mercure').replace(/(\d) ?mm\b/g, '$1 millimètres').replace(/(\d) ?(?:µm|μm)/g, '$1 microns').replace(/(\d) ?cm\b/g, '$1 centimètres')
        .replace(/(\d) ?mg\b/g, '$1 milligrammes').replace(/(\d) ?min\b/g, '$1 minutes').replace(/(\d) ?°/g, '$1 degrés').replace(/(\d) ?D\b/g, '$1 dioptries')
        .replace(/≥ ?/g, 'au moins ').replace(/≤ ?/g, 'au plus ').replace(/< ?(?=\d)/g, 'moins de ').replace(/> ?(?=\d)/g, 'plus de ').replace(/[≈~] ?/g, 'environ ')
        .replace(/± ?/g, 'plus ou moins ').replace(/ ?× ?/g, ' fois ').replace(/ ?→ ?/g, ', ').replace(/ · /g, ', ').replace(/ ?& ?/g, ' et ').replace(/[®™]/g, '')
        .replace(/,? ?\b(?:doi:|https?:\/\/)\S+/g, '').replace(/\s*[:,(]?\s*fiche de l’essai NCT\d+\)?/g, '').replace(/ \+ /g, ' et ').replace(/ = /g, ' : ').replace(/ ?\/ ?(jour|an|j)\b/g, (m, u) => ' par ' + (u === 'j' ? 'jour' : u)).replace(/−(?=\d)/g, 'moins ')
        .replace(/\b1\/(?=\d\d)/g, '1 sur ')
        .replace(/\bJ(\d+)\b/g, 'jour $1').replace(/\bM(\d+)\b/g, 'mois $1')
        .replace(/[A-ZÀ-Ý][A-Z0-9]{1,5}(?![\wà-ÿ])/g, (m, i, t) => (/[\wÀ-ÿ]/.test(t[i - 1] || ' ') || MOTS.test(m) ? m : m.split('').join(' ')))
        .replace(/\s+/g, ' ').replace(/ ([,.])/g, '$1').trim();
}
/* phrase par phrase : « Reprendre » repart du début de la phrase, et aucun moteur ne s’arrête en route sur un long paragraphe */
const phrases = texte => texte.replace(/([.!?…]+[ »)\u00a0\u202f]*) /g, '$1\n').split('\n').map(p => p.trim()).filter(p => /[\wÀ-ÿ]/.test(p));

/* ---------- 3. La voix ---------- */
export function choisirVoix(voix) {
    const note = v => (/^fr[-_]FR/i.test(v.lang) ? 4 : 0) + (/premium|enhanced|amélioré|optimis/i.test(v.name) ? 3 : 0) + (/Audrey|Aurélie|Thomas|Marie|Amélie|Hortense|Julie|Paul\b|Denise/i.test(v.name) ? 2 : 0) +
        (v.default ? 1 : 0) - (/^(Eddy|Flo|Grand|Jacques|Reed|Rocko|Sandy|Shelley)/i.test(v.name) ? 6 : 0);   /* voix robotiques d’Apple */
    return voix.filter(v => v.localService && /^fr/i.test(v.lang)).sort((a, b) => note(b) - note(a))[0] || null;
}
/* La liste peut arriver après coup (Chrome) : on l’attend 1,5 s au plus */
function attendreVoix() {
    const tout = synthese.getVoices();
    if (tout.length) { return choisirVoix(tout); }
    return new Promise(suite => {
        const fin = () => { clearTimeout(garde); synthese.removeEventListener && synthese.removeEventListener('voiceschanged', fin); suite(choisirVoix(synthese.getVoices())); };
        const garde = setTimeout(fin, 1500);
        if (synthese.addEventListener) { synthese.addEventListener('voiceschanged', fin); }
    });
}

/* ---------- 4. Le lecteur ---------- */
let voix = null, file = [], rang = 0, etat = 'arret', jeton = 0, lent = false, suivre = true, defile = 0, recadrages = [], silences = 0, essais = 0, commence = false, enonce = null, montre = null, marque = null, lecteur = null, boutons = {};

const creer = (nom, classe, texte) => { const e = document.createElement(nom); if (classe) { e.className = classe; } if (texte) { e.textContent = texte; } return e; };
function icone(trace) {
    const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), c = document.createElementNS(NS, 'path');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
    c.setAttribute('d', trace); s.appendChild(c);
    return s;
}
function bouton(cle, texte, action, trace) {
    const b = creer('button');
    b.type = 'button';
    if (trace) { b.appendChild(icone(trace)); b.setAttribute('aria-label', texte); b.title = texte; } else { b.textContent = texte; }
    b.addEventListener('click', action);
    boutons[cle] = b;
    return b;
}
function construire() {
    lecteur = creer('div', 'ecoute');
    lecteur.setAttribute('role', 'group');
    lecteur.setAttribute('aria-label', 'Écoute de la page');
    boutons.titre = creer('p', 'ecoute-titre');
    /* deux groupes : sur téléphone, ils passent sur deux lignes au lieu de laisser « Fermer » seul */
    const rangee = creer('div', 'ecoute-boutons'), lire = creer('div'), regler = creer('div');
    lire.append(
        bouton('avant', 'Partie précédente', () => sauter(-1), 'M19 5 9 12l10 7V5ZM5 5h2.5v14H5V5Z'),
        bouton('pause', 'Pause', basculer),
        bouton('apres', 'Partie suivante', () => sauter(1), 'M5 5l10 7L5 19V5Zm11.5 0H19v14h-2.5V5Z'));
    regler.append(
        bouton('lent', 'Plus lent', () => { lent = !lent; boutons.lent.setAttribute('aria-pressed', String(lent)); if (etat === 'lecture') { dire(); } }),
        bouton('fermer', 'Fermer', () => arreter(true)));
    boutons.pause.className = 'ecoute-principal';
    boutons.lent.setAttribute('aria-pressed', 'false');
    rangee.append(lire, regler);
    lecteur.append(boutons.titre, rangee);
    document.body.appendChild(lecteur);
}
/* une seule voix à la fois : la page qu’on écoute, ou une vidéo commentée (TECH70Q) */
const taireVideos = sauf => document.querySelectorAll('video').forEach(v => { if (v !== sauf && !v.paused) { v.pause(); } });
function afficherEtat(e) {
    etat = e;
    if (e === 'lecture') { taireVideos(null); }
    if (boutons.pause) { boutons.pause.textContent = e === 'lecture' ? 'Pause' : 'Reprendre'; }
    lanceur.setAttribute('aria-pressed', String(e !== 'arret'));
}
/* le passage lu reste entre l’en-tête et le lecteur ; « bas » : hauteur réelle du lecteur (deux lignes sur téléphone, texte agrandi) */
function cadrer() {
    if (!marque || !suivre || !lecteur) { return; }
    const r = marque.getBoundingClientRect(), entete = document.querySelector('header.site-header'), haut = entete ? Math.max(0, entete.getBoundingClientRect().bottom) + 16 : 16;
    const bas = lecteur.getBoundingClientRect().top - 16;
    if (r.top >= haut && (r.bottom <= bas || r.top <= haut + 24)) { return; }
    scrollTo({ top: Math.max(0, scrollY + r.top - haut - Math.max(0, (bas - haut - r.height) / 3)), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}
function marquer(el) {
    if (marque === el) { return; }
    if (marque) { marque.classList.remove('ecoute-lu'); }
    marque = el;
    recadrages.forEach(clearTimeout);
    if (!el) { return; }
    el.classList.add('ecoute-lu');
    const r = el.getBoundingClientRect();
    /* le patient a fait défiler la page lui-même : on ne la lui reprend pas, sauf s’il est resté sur le passage lu */
    if (r.bottom > 90 && r.top < innerHeight - 140 && Date.now() - defile > 2000) { suivre = true; }
    cadrer();
    /* une image ou un simulateur qui se charge en chemin déplace le passage */
    recadrages = [600, 1500].map(d => setTimeout(cadrer, d));
}
function ouvrirReponse(el) {
    const reponse = el.closest('.qr-reponse');
    if (!reponse || !reponse.hidden) { return; }
    const b = document.querySelector('[aria-controls="' + reponse.id + '"]');
    if (b) { b.click(); }
}
function dire() {
    const moi = ++jeton;
    if (synthese.speaking || synthese.pending) { synthese.cancel(); }   /* jamais à vide : Safari avale alors l’énoncé suivant */
    if (rang >= file.length) { arreter(true); return; }
    const p = file[rang];
    ouvrirReponse(p.el);
    marquer(p.el);
    boutons.titre.textContent = p.partie;
    enonce = new SpeechSynthesisUtterance(prononcer(p.texte));   /* gardé dans une variable : Chrome oublie sinon l’événement de fin */
    enonce.voice = voix;
    enonce.lang = voix.lang.replace('_', '-');
    enonce.rate = lent ? 0.72 : 0.95;
    commence = false;
    enonce.onstart = () => { if (moi === jeton) { commence = true; essais = 0; } };
    enonce.onend = () => { if (moi === jeton && etat === 'lecture') { rang += 1; dire(); } };
    enonce.onerror = e => { if (moi === jeton && !/interrupted|canceled/.test(e.error)) { interrompre(); } };
    silences = 0;
    synthese.speak(enonce);
}
function interrompre() { pause(); boutons.titre.textContent = 'La lecture s’est arrêtée. Touchez « Reprendre ».'; }
function pause() { jeton += 1; synthese.cancel(); afficherEtat('pause'); }
function basculer() { if (etat === 'lecture') { pause(); } else { suivre = true; essais = 0; afficherEtat('lecture'); dire(); } }
/* d’une partie à l’autre : les titres de la page et les questions fréquentes */
function sauter(sens) {
    const debuts = file.map((p, i) => (p.titre && (!i || file[i - 1].el !== p.el) ? i : -1)).filter(i => i >= 0);
    const ici = debuts.filter(i => i <= rang).pop() || 0;
    if (sens > 0) {
        const suivante = debuts.find(i => i > rang);
        if (suivante === undefined) { return; }
        rang = suivante;
    } else { rang = rang - ici > 1 ? ici : debuts.filter(i => i < ici).pop() || 0; }   /* déjà avancé dans la partie : on la reprend */
    suivre = true;
    afficherEtat('lecture');
    dire();
}
function arreter(rendreFocus) {
    jeton += 1;
    synthese.cancel();
    clearInterval(montre);
    marquer(null);
    document.documentElement.classList.remove('ecoute-active');
    if (lecteur) { lecteur.remove(); lecteur = null; boutons = {}; }
    afficherEtat('arret');
    if (rendreFocus) { lanceur.focus({ preventScroll: true }); }
}
async function demarrer() {
    if (etat !== 'arret') { arreter(true); return; }
    construire();
    document.documentElement.classList.add('ecoute-active');
    etat = 'attente';
    const trouvee = attendreVoix();   /* sans attente quand la liste est déjà là : iOS exige que la lecture parte du toucher */
    voix = trouvee && trouvee.then ? await trouvee : trouvee;
    if (etat !== 'attente') { return; }
    if (!voix) {
        boutons.titre.textContent = 'Aucune voix française n’est installée sur cet appareil : la page ne peut pas être lue à voix haute.';
        for (const c of ['avant', 'pause', 'apres', 'lent']) { boutons[c].remove(); }
        boutons.fermer.focus();
        return;
    }
    let partie = '';
    file = [];
    for (const b of [...collecter(document.querySelector('.page-header h1')), ...collecter(article)]) {
        if (b.titre) { partie = b.texte; }
        for (const texte of phrases(b.texte)) { file.push({ el: b.el, titre: b.titre, partie, texte }); }
    }
    rang = 0;
    suivre = true;
    lent = false;
    afficherEtat('lecture');
    boutons.pause.focus({ preventScroll: true });
    dire();
    /* silence de trois secondes : phrase jamais commencée (on la redit, deux fois au plus) ou fin jamais annoncée par le navigateur (on passe à la suite) */
    montre = setInterval(() => {
        if (etat !== 'lecture' || document.hidden) { silences = 0; return; }
        silences = synthese.speaking || synthese.pending ? 0 : silences + 1;
        if (silences < 3) { return; }
        if (commence) { rang += 1; } else { essais += 1; }
        if (essais > 2) { essais = 0; interrompre(); } else { dire(); }
    }, 1000);
}

document.addEventListener('play', e => { taireVideos(e.target); if (etat === 'lecture') { pause(); } }, true);

if (synthese && window.SpeechSynthesisUtterance && article && lanceur) {
    synthese.getVoices();
    lanceur.setAttribute('data-pret', '');
    lanceur.addEventListener('click', demarrer);
    ['wheel', 'touchmove'].forEach(n => window.addEventListener(n, () => { suivre = false; defile = Date.now(); }, { passive: true }));
    /* sur le document : Safari ne donne pas le focus au bouton touché */
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && etat !== 'arret') { arreter(true); } });
    /* la voix continue sinon après le départ de la page */
    window.addEventListener('pagehide', () => { if (etat !== 'arret') { arreter(false); } });
} else if (lanceur) { lanceur.hidden = true; }
