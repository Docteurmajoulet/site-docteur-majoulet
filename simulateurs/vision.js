/* simulateurs/vision.js — TECH69BI-2026-12-12 — <retinal-vision-simulator pathology="dmla"> : ce que voit le patient.
   Valeurs de pathology : dmla, mer, trou_maculaire, dpv, decollement, diabete. Attribut facultatif scene="lecture".
   Les conduites à tenir et les délais sont ceux des fiches et de /urgences-ophtalmologiques : à modifier en même temps qu’elles.
   Rien ne bouge tout seul (WCAG 2.2.2) : l’image ne change que si le lecteur déplace le regard, et les éclairs, brefs et espacés,
   ne suivent qu’un mouvement du regard ou le choix « Avec des éclairs » (un seul, au clic) ; aucun si l’appareil demande de réduire les animations. */
let o;
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const URGENCES = ['/urgences-ophtalmologiques', 'Que faire maintenant ?'];

const MALADIES = {
    dmla: {
        nom: 'DMLA', depart: 55,
        stade: v => v < 35 ? 'Lignes légèrement déformées' : v < 70 ? 'Déformation et gêne au centre' : 'Tache au centre, côtés conservés',
        texte: 'Les lignes droites ondulent, puis une tache floue ou grise apparaît là où le regard se pose. La vision des côtés est conservée.',
        conduite: 'Lignes déformées ou tache centrale depuis peu : consultation sous 24-48 h.', alerte: true, lien: URGENCES
    },
    mer: {
        nom: 'Membrane épirétinienne', depart: 55,
        stade: v => v < 40 ? 'Lignes légèrement ondulées' : v < 75 ? 'Déformation gênante' : 'Déformation marquée',
        texte: 'Les lignes droites se déforment et la lecture devient moins précise. Il n’y a pas de tache noire au centre.',
        conduite: 'Déformation récente : consultation sous 24-48 h.', alerte: true, lien: URGENCES
    },
    trou_maculaire: {
        nom: 'Trou maculaire', depart: 60,
        stade: v => v < 45 ? 'Lignes pincées vers le centre' : 'Petite tache au centre, lettres manquantes',
        texte: 'Les lignes semblent pincées vers le centre, et une petite zone manque là où le regard se pose : une lettre disparaît au milieu d’un mot.',
        conduite: 'Déformation ou tache centrale récente : consultation sous 24-48 h, avec un OCT.', alerte: true, lien: URGENCES
    },
    dpv: {
        nom: 'Corps flottants et éclairs', depart: 10,
        /* pas de « stade » : des éclairs accompagnent souvent un décollement du vitré sans gravité, et quelques mouches récentes ne sont pas
           un « début » rassurant. Deux images, deux boutons. */
        duo: [['10', 'Corps flottants seuls'], ['100', 'Avec des éclairs']],
        stade: v => v < 50 ? 'Corps flottants seuls' : 'Corps flottants et éclairs sur le côté',
        texte: 'Des filaments ou des taches suivent le regard avec un léger retard. Des éclairs brefs, sur le côté, viennent d’une traction sur la rétine.',
        conduite: 'Corps flottants ou éclairs récents : fond d’œil dilaté sous 24-48 h. Pluie de points noirs, voile noir ou baisse brutale de la vision : le jour même.', alerte: true, lien: URGENCES
    },
    decollement: {
        nom: 'Décollement de rétine', depart: 40,
        stade: v => v < 45 ? 'Voile en périphérie, centre encore net' : v < 70 ? 'Le voile approche du centre' : 'Le centre est atteint',
        texte: 'Une ombre, comme un rideau, cache une partie de la vision. Elle ne part pas en clignant des yeux et s’étend vers le centre.',
        conduite: 'Voile noir, rideau ou baisse brutale de la vision : l’œil doit être examiné le jour même.', alerte: true, lien: URGENCES
    },
    diabete: {
        nom: 'Rétinopathie diabétique', depart: 50,
        stade: v => v < 30 ? 'Au début : aucun symptôme' : v < 70 ? 'Œdème de la macula : centre flou' : 'Saignement dans l’œil : taches sombres',
        texte: 'La maladie reste longtemps sans aucun symptôme. Plus tard, le centre devient flou (œdème de la macula), ou des taches sombres apparaissent (saignement dans le vitré).',
        conduite: 'Pluie de points noirs, taches sombres apparues d’un coup, voile rouge ou noir, baisse brutale de la vision : examen le jour même. Sans aucune gêne : un dépistage au moins une fois par an est proposé au cabinet.', alerte: true, lien: URGENCES
    }
};

/* ---------- scènes ---------- */
function piece(x, l, h) {
    x.fillStyle = '#efe9dc'; x.fillRect(0, 0, l, h);
    const pas = Math.max(30, l / 17);
    x.strokeStyle = '#cfc4ac'; x.lineWidth = 1.5;
    for (let g = pas / 2; g < l; g += pas) { x.beginPath(); x.moveTo(g, 0); x.lineTo(g, h); x.stroke(); }
    for (let y = pas / 2; y < h; y += pas) { x.beginPath(); x.moveTo(0, y); x.lineTo(l, y); x.stroke(); }
    const etroit = l < 520, fl = l * (etroit ? 0.6 : 0.52), fx = (l - fl) / 2, fy = h * 0.08, fh = h * 0.56;
    const ciel = x.createLinearGradient(0, fy, 0, fy + fh);
    ciel.addColorStop(0, '#a9c9d8'); ciel.addColorStop(0.6, '#e6eef1'); x.fillStyle = ciel; x.fillRect(fx, fy, fl, fh);
    x.fillStyle = '#e0d6c0'; x.fillRect(fx, fy + fh * 0.42, fl, fh * 0.58);
    x.fillStyle = '#5c6a72'; x.fillRect(fx, fy + fh * 0.34, fl, fh * 0.09);
    for (let g = fx + fl * 0.05; g < fx + fl * 0.95; g += fl / 6) { x.fillStyle = '#34424a'; x.fillRect(g, fy + fh * 0.5, fl / 11, fh * 0.16); x.fillRect(g, fy + fh * 0.76, fl / 11, fh * 0.16); }
    x.strokeStyle = '#283339'; x.lineWidth = etroit ? 6 : 8; x.strokeRect(fx, fy, fl, fh);
    x.lineWidth = etroit ? 4 : 5; x.beginPath(); x.moveTo(l / 2, fy); x.lineTo(l / 2, fy + fh); x.moveTo(fx, fy + fh * 0.46); x.lineTo(fx + fl, fy + fh * 0.46); x.stroke();
    const r = Math.min(40, l * 0.075), hx = fx / 2, hy = h * 0.27;
    x.fillStyle = '#ffffff'; x.beginPath(); x.arc(hx, hy, r, 0, Math.PI * 2); x.fill(); x.strokeStyle = '#283339'; x.lineWidth = 3; x.stroke();
    x.beginPath(); x.moveTo(hx, hy); x.lineTo(hx, hy - r * 0.66); x.moveTo(hx, hy); x.lineTo(hx + r * 0.5, hy + r * 0.2); x.stroke();
    const cl = Math.min(96, fx * 0.74), ch = cl * 1.26, cx = l - fx / 2 - cl / 2, cy = h * 0.16;
    x.fillStyle = '#ffffff'; x.fillRect(cx, cy, cl, ch); x.lineWidth = 4; x.strokeRect(cx, cy, cl, ch);
    const mx = cx + cl / 2, my = cy + ch * 0.45, t = cl * 0.24;
    x.fillStyle = '#e2c7a8'; x.beginPath(); x.ellipse(mx, my, t, t * 1.22, 0, 0, Math.PI * 2); x.fill();
    x.fillStyle = '#5c5039'; x.beginPath(); x.ellipse(mx, my - t * 0.72, t * 1.05, t * 0.6, 0, Math.PI, 0); x.fill();
    x.fillStyle = '#283339'; x.beginPath(); x.arc(mx - t * 0.38, my - t * 0.08, t * 0.11, 0, 7); x.arc(mx + t * 0.38, my - t * 0.08, t * 0.11, 0, 7); x.fill();
    x.strokeStyle = '#8a5a44'; x.lineWidth = 2; x.beginPath(); x.arc(mx, my + t * 0.34, t * 0.42, 0.25, Math.PI - 0.25); x.stroke();
    x.fillStyle = '#2c3a37'; x.beginPath(); x.ellipse(mx, cy + ch - 3, cl * 0.4, cl * 0.22, 0, Math.PI, 0); x.fill();
    x.fillStyle = '#bfb297'; x.fillRect(0, h * 0.76, l, h * 0.24); x.fillStyle = '#8f8064'; x.fillRect(0, h * 0.76, l, 3);
    const pl = Math.min(l - 32, 360), px = (l - pl) / 2, py = h * 0.8, ph = h * 0.17;
    x.fillStyle = '#ffffff'; x.fillRect(px, py, pl, ph); x.strokeStyle = '#8f8064'; x.lineWidth = 1.5; x.strokeRect(px, py, pl, ph);
    x.fillStyle = '#283339'; x.textAlign = 'center';
    x.font = `700 ${etroit ? 15 : 17}px ${o.SERIF}`; x.fillText('Liste des courses', l / 2, py + ph * 0.42);
    x.font = `400 ${etroit ? 14 : 15}px ${o.SERIF}`; x.fillText('pain, lait, pommes, journal, timbres', l / 2, py + ph * 0.78);
    x.textAlign = 'left';
}
const ARTICLE = ['La macula occupe le centre de la rétine. Elle sert à lire, à reconnaître un visage, à voir les détails. Quand elle est atteinte, une ligne droite peut sembler ondulée, ou une lettre manquer au milieu d’un mot, alors que les côtés restent nets. On peut alors marcher, contourner un meuble, traverser une pièce, et ne plus réussir à lire son courrier.',
    'Un œil compense souvent l’autre : la gêne passe alors inaperçue. Pour la repérer, cachez un œil, puis l’autre, et regardez une ligne droite : un carrelage, l’encadrement d’une porte, les lignes d’un texte. Notez ce que vous voyez et depuis quand : ces détails aident pendant l’examen.'];
function lecture(x, l, h) {
    x.fillStyle = '#fffdf7'; x.fillRect(0, 0, l, h);
    const deux = l >= 560, m = deux ? 34 : 18, large = l - 2 * m;
    x.fillStyle = '#283339'; x.fillRect(m, 20, large, 3);
    x.font = `700 ${deux ? 27 : 21}px ${o.SERIF}`; x.fillText('Le journal du matin', m, deux ? 56 : 48);
    x.fillStyle = '#bfb297'; x.fillRect(m, deux ? 70 : 60, large, 1.5);
    x.fillStyle = '#283339'; x.font = `400 ${deux ? 17 : 16}px ${o.SERIF}`;
    const y0 = deux ? 98 : 86, il = deux ? 26 : 24, lignes = Math.floor((h - 46 - y0) / il);
    if (deux) { const c = (large - 32) / 2; o.paragraphe(x, ARTICLE[0], m, y0, c, il, lignes); o.paragraphe(x, ARTICLE[1], m + c + 32, y0, c, il, lignes); }
    else { o.paragraphe(x, ARTICLE[0], m, y0, large, il, lignes); }
    x.strokeStyle = '#8f8064'; x.lineWidth = 1;
    for (let g = 0; g <= large; g += large / 28) { x.beginPath(); x.moveTo(m + g, h - 40); x.lineTo(m + g, h - 12); x.stroke(); }
    for (let y = h - 40; y <= h - 11; y += 14) { x.beginPath(); x.moveTo(m, y); x.lineTo(m + large, y); x.stroke(); }
}

class SimulateurVision extends HTMLElement {
    connectedCallback() {
        if (this.pret) { return; }
        this.pret = true;
        const { el, groupe } = o, impose = this.getAttribute('pathology');
        this.maladie = MALADIES[impose] ? impose : 'dmla';
        this.force = MALADIES[this.maladie].depart;
        this.scene = this.getAttribute('scene') === 'lecture' ? 'lecture' : 'piece';
        this.normale = false;
        this.calme = window.matchMedia('(prefers-reduced-motion: reduce)');
        this.etat = { x: 0.5, y: 0.5, cx: 0.5, cy: 0.5, tx: 0, ty: 0, eclair: 0, dernier: -9999, course: 0 };

        const choix = groupe('Maladie', 'sim-pilules', Object.entries(MALADIES).map(([k, m]) => [k, m.nom]), this.maladie, v => {
            this.maladie = v; this.force = MALADIES[v].depart; this.reglage.value = this.force; this.duo.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(i === 0))); this.textes(); this.calculer();
        });
        this.titre = el('p', { class: 'sim-titre' });
        this.c = el('canvas', { role: 'img' });
        this.cadre = el('div', { class: 'sim-cadre', tabindex: 0, role: 'group', 'aria-label': 'Image : déplacez le regard avec le doigt, la souris ou les flèches du clavier' }, this.c);
        this.reglage = el('input', { type: 'range', min: 10, max: 100, step: 5, value: this.force, 'aria-label': 'Stade de la maladie', oninput: () => { this.force = Number(this.reglage.value); this.textes(); cancelAnimationFrame(this.attente); this.attente = requestAnimationFrame(() => this.calculer()); } });
        this.duo = groupe('Éclairs', 'sim-pilules sim-duo', MALADIES.dpv.duo, '10', v => { this.force = Number(v); this.textes(); this.calculer(); if (this.force >= 50 && !this.normale && !this.calme.matches) { this.etat.dernier = performance.now(); this.etat.course = 0; this.animer(); } });
        this.stade = el('strong', { class: 'sim-stade', 'aria-hidden': 'true' });
        this.comparer = el('button', { type: 'button', class: 'sim-comparer', 'aria-pressed': false, onclick: () => { this.normale = !this.normale; this.comparer.setAttribute('aria-pressed', String(this.normale)); this.textes(); this.peindre(); } }, 'Voir la vision normale');
        this.texte = el('p', { class: 'sim-note' });
        this.conduite = el('p', { class: 'sim-conduite' });
        this.replaceChildren(el('div', { class: 'sim' },
            impose ? this.titre : choix,
            groupe('Image', 'sim-segments', [['piece', 'Dans une pièce'], ['lecture', 'En lisant']], this.scene, v => { this.scene = v; if (!this.l) { return; } this.placerRegard(); this.decor(); this.calculer(); }),
            this.cadre,
            el('p', { class: 'sim-aide' }, 'Touchez l’image, ou déplacez-y la souris, pour changer l’endroit que vous regardez.'),
            el('div', { class: 'sim-reglages' }, this.curseur = el('div', { class: 'sim-curseur' }, el('div', { class: 'sim-curseur-tete' }, el('span', {}, 'Stade'), this.stade), this.reglage, el('div', { class: 'sim-bornes', 'aria-hidden': 'true' }, el('span', {}, 'débutant'), el('span', {}, 'avancé'))), this.duo, this.comparer),
            el('div', { role: 'status' }, this.texte, this.conduite),
            impose ? el('details', { class: 'sim-autres' }, el('summary', {}, 'Voir une autre maladie'), choix) : null,
            el('p', { class: 'sim-reserve' }, 'Images indicatives, d’après les symptômes décrits par les patients. Ce que vous voyez peut être différent. Elles ne remplacent pas un examen avec fond d’œil et OCT.')));

        const viser = e => { const r = this.c.getBoundingClientRect(); this.regarder((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height); };
        this.cadre.addEventListener('pointermove', viser);
        this.cadre.addEventListener('pointerdown', viser);
        this.cadre.addEventListener('keydown', e => {
            const p = { ArrowLeft: [-0.08, 0], ArrowRight: [0.08, 0], ArrowUp: [0, -0.1], ArrowDown: [0, 0.1] }[e.key];
            if (p) { e.preventDefault(); this.regarder(this.etat.cx + p[0], this.etat.cy + p[1]); }
        });
        this.textes();
        document.fonts.ready.then(() => o.suivreLargeur(this.cadre, l => {
            this.l = l; this.h = Math.round(borne(l * 0.58, 270, 440)); this.d = Math.max(1.5, o.densite());   /* au moins 1,5 : sinon, les lignes déformées sont en escalier */
            
            this.x = o.ajuster(this.c, l, this.h, this.d); if (!this.source) { this.placerRegard(); } this.decor(); this.calculer();
        }));
    }

    textes() {
        const m = MALADIES[this.maladie], stade = m.stade(this.force);
        this.titre.textContent = m.nom;
        this.titre.hidden = this.maladie === this.getAttribute('pathology');   /* l’intertitre de la fiche la nomme déjà */
        this.stade.textContent = o.fr(stade);
        this.reglage.setAttribute('aria-valuetext', stade);
        this.curseur.hidden = Boolean(m.duo); this.duo.hidden = !m.duo;
        if (this.affichee !== this.maladie) {   /* annoncé au lecteur d’écran au changement de maladie, pas à chaque cran du curseur */
            this.affichee = this.maladie;
            this.texte.textContent = o.fr(m.texte);
            this.conduite.className = 'sim-conduite' + (m.alerte ? ' sim-conduite--alerte' : '');
            this.conduite.replaceChildren(...o.delais(m.conduite), ...(m.lien ? [' ', o.el('a', { href: m.lien[0] }, m.lien[1])] : []));
        }
        this.c.setAttribute('aria-label', this.normale ? 'La même scène, en vision normale' : `${m.nom}. ${stade}. ${m.texte}`);
    }

    /** Regard de départ : au centre de la pièce, ou sur un mot du texte (jamais dans la marge entre deux colonnes). */
    placerRegard() {
        const e = this.etat, deux = this.l >= 560;
        e.x = e.cx = this.scene === 'lecture' && deux ? 0.24 : 0.5;
        e.y = e.cy = this.scene === 'lecture' ? (deux ? 0.39 : 0.5) : 0.5;
        e.tx = e.ty = 0;
    }

    regarder(x, y) {
        const e = this.etat;
        e.cx = borne(x, 0.06, 0.94); e.cy = borne(y, 0.08, 0.92);
        if (this.calme.matches) { e.x = e.cx; e.y = e.cy; this.peindre(); return; }
        this.animer();
    }

    animer() {
        if (this.boucle || !this.source) { return; }
        const pas = t => {
            const e = this.etat, px = e.x, py = e.y;
            e.x += (e.cx - e.x) * 0.18; e.y += (e.cy - e.y) * 0.18;
            const dx = (e.x - px) * this.l, dy = (e.y - py) * this.h;
            e.tx = (e.tx - dx * 1.4) * 0.93; e.ty = (e.ty - dy * 1.4) * 0.93;
            e.course += Math.hypot(dx, dy);
            /* éclair : après un vrai mouvement du regard, jamais plus d’un toutes les 1,6 seconde */
            if (this.maladie === 'dpv' && this.force >= 50 && !this.normale && e.course > 90 && t - e.dernier > 1600) { e.dernier = t; e.course = 0; }
            const enCours = t - e.dernier < 420;   /* l’éclair vaut 0 à sa première image : la boucle se règle sur sa durée, pas sur sa valeur */
            e.eclair = enCours ? Math.max(0, Math.sin((t - e.dernier) / 420 * Math.PI)) : 0;
            this.peindre();
            const fini = Math.abs(e.cx - e.x) * this.l < 0.3 && Math.abs(e.cy - e.y) * this.h < 0.3 && Math.hypot(e.tx, e.ty) < 0.4 && !enCours;
            this.boucle = fini || !this.isConnected ? 0 : requestAnimationFrame(pas);
        };
        this.boucle = requestAnimationFrame(pas);
    }

    decor() {
        o.liberer(this.source);
        this.source = o.toile(this.l, this.h, this.d);
        const x = this.source.getContext('2d', { willReadFrequently: true });
        x.scale(this.d, this.d);
        (this.scene === 'lecture' ? lecture : piece)(x, this.l, this.h);
        this.points = x.getImageData(0, 0, this.source.width, this.source.height);
    }

    /** Tout ce qui ne dépend que du stade est calculé une fois : pendant le mouvement, il ne reste que des copies d’images. */
    calculer() {
        if (!this.source) { return; }
        const { l, h, d } = this, u = Math.min(this.ampleur || 1, l / 760), k = this.force / 100, m = this.maladie;   /* ampleur : regard.js, scène pleine largeur */
        if (this.f) { o.liberer(this.f.floue, this.f.voile, this.f.sang); }
        const f = this.f = {};
        const flou = px => o.flouter(this.source, px * d);
        if (m === 'dmla') {
            f.carte = this.deformer((115 + k * 45) * (0.62 + 0.38 * u), 'onde', (0.45 + k * 0.85) * 18 * (0.7 + 0.3 * u));
            if (this.force > 30) { f.tache = { r: (32 + k * 56) * (0.66 + 0.34 * u), o: 0.25 + k * 0.65 }; f.floue = flou(Math.max(2, f.tache.r * 0.12)); }
        } else if (m === 'mer') {
            f.carte = this.deformer((105 + k * 40) * (0.62 + 0.38 * u), 'onde', (0.3 + k * 0.65) * 18 * (0.7 + 0.3 * u), 0.05 + k * 0.07);
            f.centre = { r: 75 * (0.66 + 0.34 * u) }; f.floue = flou(0.4 + k * 1.1);
        } else if (m === 'trou_maculaire') {
            f.carte = this.deformer((90 + k * 25) * (0.66 + 0.34 * u), 'pince', 0.55 + k * 0.65);
            if (this.force >= 45) { f.tache = { r: (18 + k * 24) * (0.74 + 0.26 * u), o: 0.45 + k * 0.42 }; f.floue = flou(Math.max(2, f.tache.r * 0.12)); }
        } else if (m === 'dpv') {
            if (!this.corps || this.corps.u !== u) { if (this.corps) { o.liberer(this.corps.t); } this.corps = this.corpsFlottants(u); }   /* une seule image, gardée */
            f.corps = this.corps;
            if (this.calme.matches) { this.etat.eclair = this.force >= 50 ? 0.8 : 0; }   /* animations réduites : éclair montré, fixe */
        }
        else if (m === 'decollement') {
            f.voile = this.rideau(k);
            if (k > 0.66) { f.floue = flou((k - 0.58) * 20); f.partout = borne((k - 0.66) / 0.14, 0, 1); }
        } else if (m === 'diabete') {
            if (this.force >= 30) { const t = (this.force - 30) / 70; f.centre = { r: (130 + t * 90) * (0.6 + 0.4 * u), fade: 0.16 * t }; f.floue = flou(1.5 + t * 4.5); }
            if (this.force >= 70) { f.sang = this.saignement((this.force - 70) / 30, u); }
        }
        this.peindre();
    }

    /** Table des décalages autour du point regardé : la déformation suit la rétine, donc le regard. */
    deformer(rayon, genre, force, grossir = 0) {
        const d = this.d, R = Math.round(rayon * d), n = 2 * R + 1, dec = new Int32Array(n * n), L = this.source.width;
        for (let y = 0; y < n; y++) {
            for (let x = 0; x < n; x++) {
                const dx = x - R, dy = y - R, dist = Math.hypot(dx, dy);
                if (dist >= R) { dec[y * n + x] = 0; continue; }
                const t = dist / R, bord = (1 - t) * (1 - t);
                let sx = 0, sy = 0;
                if (genre === 'onde') {
                    const a = force * d * bord, g = dx / d, v = dy / d;
                    sx = Math.sin(v * 0.085 + g * 0.03 + 0.6) * a - dx * grossir * bord * 3;
                    sy = Math.cos(g * 0.085 - v * 0.03) * a - dy * grossir * bord * 3;
                } else { const c = 1 - t * t, p = force * 0.62 * c * c; sx = dx * p; sy = dy * p;   /* progressif jusqu’au bord : l’image ne se replie pas */ }
                dec[y * n + x] = Math.round(sy) * L + Math.round(sx);
            }
        }
        return { R, n, dec, image: new ImageData(n, n) };
    }

    corpsFlottants(u) {
        const d = 1, c = 160, t = o.toile(c * 2, c * 2, d), x = t.getContext('2d'), e = 0.7 + 0.3 * u;
        x.scale(d, d); x.translate(c, c); x.scale(e, e);
        const formes = [[-45, -22, 'a', 16], [38, 28, 'f', 54], [-90, 45, 'p', 6], [82, -48, 'f', 38], [12, -66, 'p', 8], [-24, 72, 'p', 5], [112, 14, 'f', 42]];
        x.strokeStyle = 'rgba(40, 51, 57, 0.5)'; x.fillStyle = 'rgba(40, 51, 57, 0.42)';
        formes.forEach(([g, y, genre, r]) => {
            x.beginPath();
            if (genre === 'a') { x.lineWidth = 3; x.ellipse(g, y, r, r * 0.72, 0.4, 0, Math.PI * 2); x.stroke(); }
            else if (genre === 'f') { x.lineWidth = 2.2; x.moveTo(g - r / 2, y); x.bezierCurveTo(g - 10, y - 16, g + 12, y + 18, g + r / 2, y - 4); x.stroke(); }
            else { x.arc(g, y, r, 0, Math.PI * 2); x.fill(); }
        });
        const floue = o.flouter(t, 1.4 * d);
        o.liberer(t);
        return { t: floue, c, u };
    }

    /** Le voile est attaché à la rétine : dessiné sur une toile deux fois plus grande que l’image, il se déplace avec le regard. */
    rideau(k) {
        const { l, h } = this, t = o.toile(l * 2, h * 2, 0.5), x = t.getContext('2d');
        x.scale(0.5, 0.5);
        const bas = h + h * (-0.4 + (k - 0.1) / 0.6 * 0.4);   /* bord du voile : loin du regard à 10, sur le point regardé à 70 */
        x.beginPath(); x.moveTo(-20, -20); x.lineTo(l * 2 + 20, -20); x.lineTo(l * 2 + 20, bas - h * 0.34);
        x.quadraticCurveTo(l * 1.15, bas - h * 0.12, l, bas); x.quadraticCurveTo(l * 0.7, bas + h * 0.16, -20, bas + h * 0.2); x.closePath();
        x.fillStyle = '#0b1216'; x.fill();
        const floue = o.flouter(t, 7);
        o.liberer(t);
        return floue;
    }

    saignement(k, u) {
        const { l, h } = this, t = o.toile(l * 2, h * 2, 0.5), x = t.getContext('2d');
        x.scale(0.5, 0.5); x.translate(l, h);
        const e = 0.6 + 0.4 * u, f = 0.75 + 0.25 * k;
        x.scale(e, e);
        /* traînées et nappes irrégulières, plus denses vers le haut : le sang se dépose en bas de l’œil, et la rétine du bas voit le haut */
        [[-150, -40, 70, 34, 0.5], [-95, 5, 80, 30, 0.9], [70, 25, 95, 40, -0.4], [130, 70, 90, 46, 0.2], [-15, -105, 70, 26, -0.2], [30, -70, 54, 20, 0.6], [190, 120, 110, 52, -0.2], [-190, 120, 100, 46, 0.3], [-40, 150, 130, 50, 0], [60, 190, 150, 54, 0.1]].forEach(([g, y, a, r, angle]) => {
            x.save(); x.translate(g, -y); x.rotate(-angle); x.scale(a / 60, r / 60);
            const d = x.createRadialGradient(0, 0, 4, 0, 0, 60);
            d.addColorStop(0, `rgba(48, 14, 12, ${0.62 * f})`); d.addColorStop(0.55, `rgba(74, 22, 18, ${0.4 * f})`); d.addColorStop(1, 'rgba(74, 22, 18, 0)');
            x.fillStyle = d; x.beginPath(); x.arc(0, 0, 60, 0, Math.PI * 2); x.fill(); x.restore();
        });
        x.strokeStyle = `rgba(40, 12, 10, ${0.6 * f})`; x.lineCap = 'round';
        [[-120, -90, 5, 40, -60, 120], [40, -130, 6, -50, 60, 90], [110, -40, 4, 60, 40, 110], [-30, -20, 5, 50, 90, 60]].forEach(([g, y, l2, a, c, n]) => {
            x.lineWidth = l2; x.beginPath(); x.moveTo(g, y); x.bezierCurveTo(g + a, y + 30, g - a, y + n * 0.6, g + c, y + n); x.stroke();
        });
        const floue = o.flouter(t, 2.2);
        o.liberer(t);
        return floue;
    }

    /** Pose l’image floue dans un disque aux bords fondus. */
    centreFlou(image, cx, cy, r, plein = 0.55) {
        const { d } = this, n = Math.ceil(r * 2), t = this.tampon && this.tampon.width === Math.round(n * d) ? this.tampon : (this.tampon = o.toile(n, n, d)), x = t.getContext('2d');
        x.setTransform(1, 0, 0, 1, 0, 0); x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, t.width, t.height);
        x.drawImage(image, -Math.round((cx - r) * d), -Math.round((cy - r) * d));
        x.globalCompositeOperation = 'destination-in';
        const g = x.createRadialGradient(t.width / 2, t.height / 2, t.width / 2 * plein, t.width / 2, t.height / 2, t.width / 2);
        g.addColorStop(0, '#000'); g.addColorStop(1, 'rgba(0, 0, 0, 0)'); x.fillStyle = g; x.fillRect(0, 0, t.width, t.height);
        this.x.drawImage(t, cx - r, cy - r, t.width / d, t.height / d);
    }

    peindre() {
        const { x, l, h, d, f, etat: e } = this;
        if (!x || !f) { return; }
        const rx = e.x * l, ry = e.y * h;
        x.globalAlpha = 1;
        x.drawImage(this.source, 0, 0, l, h);
        if (this.normale) { return; }
        if (f.carte) {
            const { R, n, dec, image } = f.carte, S = this.points.data, D = image.data, L = this.source.width, H = this.source.height, X = Math.round(rx * d) - R, Y = Math.round(ry * d) - R;
            for (let y = 0; y < n; y++) {
                const gy = Y + y; if (gy < 0 || gy >= H) { continue; }
                for (let c = 0; c < n; c++) {
                    const gx = X + c, j = (y * n + c) * 4; if (gx < 0 || gx >= L) { D[j + 3] = 0; continue; }
                    let i = gy * L + gx + dec[y * n + c]; if (i < 0 || i >= L * H) { i = gy * L + gx; }
                    i *= 4; D[j] = S[i]; D[j + 1] = S[i + 1]; D[j + 2] = S[i + 2]; D[j + 3] = 255;
                }
            }
            x.putImageData(image, X, Y, Math.max(0, -X), Math.max(0, -Y), Math.min(n, L - X), Math.min(n, H - Y));
        }
        if (f.centre) {
            this.centreFlou(f.floue, rx, ry, f.centre.r);
            if (f.centre.fade) { const g = x.createRadialGradient(rx, ry, f.centre.r * 0.5, rx, ry, f.centre.r); g.addColorStop(0, `rgba(128, 128, 128, ${f.centre.fade})`); g.addColorStop(1, 'rgba(128, 128, 128, 0)'); x.fillStyle = g; x.fillRect(0, 0, l, h); }
        }
        if (f.tache) {
            const { r, o: force } = f.tache;
            this.centreFlou(f.floue, rx, ry, r, 0.8);
            const g = x.createRadialGradient(rx, ry, r * 0.15, rx, ry, r);
            g.addColorStop(0, `rgba(60, 68, 72, ${force})`); g.addColorStop(0.65, `rgba(80, 88, 92, ${force * 0.65})`); g.addColorStop(1, 'rgba(80, 88, 92, 0)');
            x.fillStyle = g; x.beginPath(); x.arc(rx, ry, r, 0, Math.PI * 2); x.fill();
        }
        if (f.corps) {
            x.drawImage(f.corps.t, rx + e.tx - f.corps.c, ry + e.ty - f.corps.c, f.corps.c * 2, f.corps.c * 2);
            if (e.eclair && this.force >= 50) {
                const R = h * 0.36, cx = borne(rx + l * 0.42, l * 0.6, l * 1.05), cy = ry;
                x.save(); x.globalAlpha = e.eclair * 0.85; x.strokeStyle = '#fffdf0'; x.shadowColor = '#fffdf0'; x.shadowBlur = 14 * d; x.lineWidth = 5;
                x.beginPath(); x.arc(cx, cy, R, Math.PI * 0.72, Math.PI * 1.28); x.stroke(); x.restore();
            }
        }
        if (f.partout) { x.globalAlpha = f.partout; x.drawImage(f.floue, 0, 0, l, h); x.globalAlpha = 1; }
        if (f.voile) { x.drawImage(f.voile, rx - l, ry - h, l * 2, h * 2); }
        if (f.sang) { x.drawImage(f.sang, rx - l + e.tx * 0.6, ry - h + e.ty * 0.6, l * 2, h * 2); }
    }
}

/** Le moteur (scène, regard, déformations), prêté à la scène de l’accueil (regard.js). */
export function moteur(outils) {
    o = outils;
    return { SimulateurVision, MALADIES };
}

export function definir(outils) {
    o = outils;
    customElements.define('retinal-vision-simulator', SimulateurVision);
}

/** Les deux décors, prêtés au simulateur de la bulle de gaz (bulle.js). */
export const dessins = {
    piece: (outils, x, l, h) => { o = outils; piece(x, l, h); },
    lecture: (outils, x, l, h) => { o = outils; lecture(x, l, h); }
};
