/* simulateurs/bulle.js — TECH70B-2026-12-26 — <gas-bubble-simulator> : la bulle de gaz après une vitrectomie.
   Deux dessins liés : l’œil en coupe (la bulle flotte toujours vers le haut) et ce que voit le patient (l’image est renversée
   sur la rétine : la bulle, en haut de l’œil, se voit en bas). Le curseur va du début à la disparition de la bulle, sans date :
   les durées, par gaz, sont dans le texte de /apres-operation. Rien ne bouge tout seul (WCAG 2.2.2). */
let o, decors;
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const TRAIT = '#283339', GAZ = '#ffffff', LIQUIDE = '#c9dbe0', PLEIN = 0.94;
/* demi-largeur de la bulle, en part de la largeur du dessin, selon ce qu’il en reste */
const LARGEURS = [[0, 0.02], [0.05, 0.032], [0.1, 0.045], [0.15, 0.08], [0.25, 0.22], [0.4, 0.55], [0.6, 0.95], [1, 1.6]];

/* fin de l’étape, puis pour chaque position de la tête : titre et texte */
const ETAPES = [
    [10, { debout: ['La bulle remplit presque tout l’œil', 'La vision est très floue : l’œil opéré distingue surtout la lumière et les mouvements.'],
        bas: ['La bulle remplit presque tout l’œil', 'Même en regardant vers le bas, la vision reste très floue.'] }],
    [40, { debout: ['Une ligne apparaît en haut', 'Au-dessus de la ligne, la vision revient. En dessous, tout reste flou. La ligne bouge quand vous bougez la tête.'],
        bas: ['Une grande tache ronde', 'La bulle est une grande tache ronde et floue, au milieu de ce que vous regardez.'] }],
    [80, { debout: ['La ligne descend', 'La zone nette grandit de jour en jour, par le haut.'],
        bas: ['La tache ronde rétrécit', 'La tache ronde rétrécit. On commence à voir autour.'] }],
    [99, { debout: ['Il reste une petite bulle, en bas', 'Elle est ronde et bouge avec les mouvements de la tête. Elle se divise parfois en plusieurs petites bulles.'],
        bas: ['Une petite bulle, au milieu', 'La petite bulle vient se placer au milieu de ce que vous regardez.'] }],
    [100, { debout: ['La bulle a disparu', 'L’œil a remplacé le gaz par son propre liquide. La vision continue ensuite de progresser, plus lentement.'],
        bas: ['La bulle a disparu', 'L’œil a remplacé le gaz par son propre liquide.'] }]
];

class SimulateurBulle extends HTMLElement {
    connectedCallback() {
        if (this.pret) { return; }
        this.pret = true;
        const { el, groupe } = o;
        this.temps = 35;
        this.debout = true;
        this.oeil = el('canvas', { role: 'img' });
        this.vue = el('canvas', { role: 'img' });
        this.reglage = el('input', { type: 'range', min: 0, max: 100, step: 5, value: this.temps, 'aria-label': 'Temps écoulé depuis l’opération', oninput: () => { this.temps = Number(this.reglage.value); this.textes(); cancelAnimationFrame(this.attente); this.attente = requestAnimationFrame(() => this.peindre()); } });
        this.stade = el('strong', { class: 'sim-stade', 'aria-hidden': 'true' });
        this.texte = el('p', { class: 'sim-note' });
        this.conduite = el('p', { class: 'sim-conduite' });
        this.cadre = el('div', { class: 'sim-bulle' },
            el('figure', { class: 'sim-vue sim-bulle-oeil' }, this.oeil, el('figcaption', {}, el('span', { class: 'sim-vue-titre' }, 'L’œil opéré, vu de côté'))),
            el('figure', { class: 'sim-vue sim-bulle-vue' }, this.vue, el('figcaption', {}, el('span', { class: 'sim-vue-titre' }, 'Ce que voit cet œil'))));
        this.replaceChildren(el('div', { class: 'sim' },
            groupe('Position de la tête', 'sim-segments', [['debout', 'Tête droite'], ['bas', 'Face vers le bas']], 'debout', v => { this.debout = v === 'debout'; this.textes(); if (this.l) { this.decor(); this.peindre(); } }),
            this.cadre,
            el('div', { class: 'sim-reglages' }, el('div', { class: 'sim-curseur' }, el('div', { class: 'sim-curseur-tete' }, el('span', {}, 'La bulle'), this.stade), this.reglage, el('div', { class: 'sim-bornes', 'aria-hidden': 'true' }, el('span', {}, 'juste après l’opération'), el('span', {}, 'disparue')))),
            el('div', { role: 'status' }, this.texte, this.conduite),
            el('p', { class: 'sim-reserve' }, 'Dessins indicatifs. La vitesse à laquelle la bulle diminue dépend du gaz et varie d’un œil à l’autre.')));
        this.textes();
        document.fonts.ready.then(() => o.suivreLargeur(this.cadre, () => {
            const [f1, f2] = this.cadre.children, deux = f1.offsetTop === f2.offsetTop;   /* la mise en page est dans simulateurs.css */
            this.d = Math.max(1.5, o.densite());
            this.c = Math.round(f1.clientWidth);   /* côté du dessin de l’œil */
            this.l = Math.round(f2.clientWidth);
            this.h = deux ? this.c : Math.round(borne(this.l * 0.62, 210, 300));
            this.xo = o.ajuster(this.oeil, this.c, this.c, this.d);
            this.xv = o.ajuster(this.vue, this.l, this.h, this.d);
            this.decor(); this.peindre();
        }));
    }

    etape() { return ETAPES.find(e => this.temps <= e[0]); }

    textes() {
        const [titre, texte] = this.etape()[1][this.debout ? 'debout' : 'bas'], fini = this.temps >= 100;
        this.stade.textContent = o.fr(titre);
        this.reglage.setAttribute('aria-valuetext', o.fr(`${titre}, ${this.temps} %`));   /* la position change la valeur lue */
        const note = o.fr(texte);
        if (this.texte.textContent !== note) { this.texte.textContent = note; }
        const alerte = o.fr(fini ? 'Avant de prendre l’avion, faites confirmer par un examen que la bulle a disparu. Pas de protoxyde d’azote (MEOPA) pendant au moins 3 mois après l’opération.'
            : 'Tant qu’il reste une bulle, même petite : ni avion, ni montagne, ni protoxyde d’azote (MEOPA). Pour le protoxyde d’azote, attendez au moins 3 mois après l’opération.');
        if (this.conduite.textContent !== alerte) { this.conduite.textContent = alerte; this.conduite.classList.toggle('sim-conduite--alerte', !fini); }
        const ou = this.debout ? 'en haut de l’œil' : 'au fond de l’œil, contre la macula';
        this.oeil.setAttribute('aria-label', o.fr(fini ? 'Œil en coupe, sans gaz.' : `Œil en coupe, ${this.debout ? 'tête droite' : 'face vers le bas'} : la bulle de gaz est ${ou}.`));
        this.vue.setAttribute('aria-label', o.fr(`Ce que voit cet œil. ${titre}. ${texte}`));
    }

    /** Scène nette et scène floue : calculées une fois par taille et par position. */
    decor() {
        o.liberer(this.net, this.flou);
        this.net = o.toile(this.l, this.h, this.d);
        const x = this.net.getContext('2d');
        x.scale(this.d, this.d);
        decors[this.debout ? 'piece' : 'lecture'](o, x, this.l, this.h);
        this.flou = o.flouter(this.net, 15 * this.d);
    }

    /** Reste de gaz, de 1 (début) à 0 (disparu). */
    reste() { return 1 - this.temps / 100; }

    /** Contour de la bulle dans un cadre l × h, posée contre un bord : « bas » (vue du patient) ou « haut » (œil).
     *  Grande, son bord est presque droit ; petite, elle devient ronde. */
    contour(x, l, h, haut) {
        const t = this.reste(), i = Math.max(1, LARGEURS.findIndex(p => t <= p[0])), [t0, r0] = LARGEURS[i - 1], [t1, r1] = LARGEURS[i];
        const rx = l * (r0 + (r1 - r0) * (t - t0) / (t1 - t0)), ry = Math.min(rx * 0.92, l * 0.3);
        const hauteur = t <= 0.1 ? Math.max(PLEIN * h * t, ry * 1.94) : PLEIN * h * t, bord = haut ? hauteur : h - hauteur, sens = haut ? -1 : 1;
        const yc = bord + sens * ry;
        x.beginPath();
        if (t <= 0.1) { x.ellipse(l / 2, yc, rx, ry, 0, 0, Math.PI * 2); return; }
        /* demi-ellipse, prolongée au-delà du cadre : aucun trait en travers de la bulle */
        x.ellipse(l / 2, yc, rx, ry, 0, haut ? 0 : Math.PI, haut ? Math.PI : Math.PI * 2);
        x.lineTo(l / 2 + (haut ? -rx : rx), yc + sens * h * 3);
        x.lineTo(l / 2 + (haut ? rx : -rx), yc + sens * h * 3);
        x.closePath();
    }

    peindre() {
        if (!this.net) { return; }
        this.peindreVue(); this.peindreOeil();
    }

    peindreVue() {
        const x = this.xv, { l, h } = this, t = this.reste();
        x.clearRect(0, 0, l, h);
        x.drawImage(this.net, 0, 0, l, h);
        if (t <= 0) { return; }
        const trace = () => {
            if (this.debout) { this.contour(x, l, h, false); }
            else { x.beginPath(); x.arc(l / 2, h / 2, Math.hypot(l, h) / 2 * (0.07 + 0.95 * Math.pow(t, 0.9)), 0, Math.PI * 2); }
        };
        x.save();
        trace(); x.clip();
        x.drawImage(this.flou, 0, 0, l, h);
        x.fillStyle = 'rgba(232, 238, 240, 0.34)'; x.fillRect(0, 0, l, h);
        /* bord sombre de la bulle, dégradé vers l’intérieur */
        x.strokeStyle = 'rgba(40, 51, 57, 0.28)'; x.lineWidth = 20; trace(); x.stroke();
        x.strokeStyle = 'rgba(40, 51, 57, 0.85)'; x.lineWidth = 7; trace(); x.stroke();
        x.restore();
    }

    peindreOeil() {
        const x = this.xo, s = this.c, r = s * 0.35, t = this.reste();
        /* « avant de l’œil » à gauche tête droite, en bas face vers le bas */
        const a = this.debout ? 0 : -Math.PI / 2, cx = s * (this.debout ? 0.53 : 0.5), cy = s * (this.debout ? 0.5 : 0.46);
        x.clearRect(0, 0, s, s);
        x.save(); x.translate(cx, cy); x.rotate(a);
        /* nerf optique, cornée, paroi */
        x.lineCap = 'round'; x.strokeStyle = '#bfb297'; x.lineWidth = s * 0.07;
        x.beginPath(); x.moveTo(r * 0.97, r * 0.26); x.lineTo(r * 1.3, r * 0.42); x.stroke();
        x.fillStyle = '#eaf2f4'; x.strokeStyle = TRAIT; x.lineWidth = 2;
        x.beginPath(); x.ellipse(-r * 0.86, 0, r * 0.36, r * 0.52, 0, Math.PI * 0.5, Math.PI * 1.5); x.fill(); x.stroke();
        x.fillStyle = LIQUIDE; x.beginPath(); x.arc(0, 0, r, 0, Math.PI * 2); x.fill();
        x.restore();
        /* le gaz : toujours en haut du dessin, quelle que soit la position de la tête */
        if (t > 0) {
            const ri = r * 0.97;
            x.save();
            x.beginPath(); x.arc(cx, cy, ri, 0, Math.PI * 2); x.clip();
            x.translate(cx - ri, cy - ri);
            this.contour(x, ri * 2, ri * 2, true);
            x.fillStyle = GAZ; x.fill(); x.strokeStyle = '#5c6a72'; x.lineWidth = 2; x.stroke();
            x.restore();
        }
        x.save(); x.translate(cx, cy); x.rotate(a);
        /* rétine, sclère, iris, cristallin ou implant */
        x.strokeStyle = '#b5563a'; x.lineWidth = s * 0.014; x.beginPath(); x.arc(0, 0, r * 0.955, -Math.PI * 0.68, Math.PI * 0.68); x.stroke();
        x.strokeStyle = '#8f8064'; x.lineWidth = s * 0.022; x.beginPath(); x.arc(0, 0, r, -Math.PI * 0.83, Math.PI * 0.83); x.stroke();
        x.fillStyle = '#f6f3ea'; x.strokeStyle = TRAIT; x.lineWidth = 1.5;
        x.beginPath(); x.ellipse(-r * 0.74, 0, r * 0.13, r * 0.34, 0, 0, Math.PI * 2); x.fill(); x.stroke();
        x.strokeStyle = '#5c5039'; x.lineWidth = s * 0.018;
        x.beginPath(); x.moveTo(-r * 0.86, -r * 0.5); x.lineTo(-r * 0.9, -r * 0.2); x.moveTo(-r * 0.86, r * 0.5); x.lineTo(-r * 0.9, r * 0.2); x.stroke();
        /* macula */
        x.fillStyle = '#9c4a2f'; x.beginPath(); x.arc(r * 0.955, 0, s * 0.022, 0, Math.PI * 2); x.fill();
        x.restore();
        this.legendes(x, s, cx, cy, r, t);
    }

    legendes(x, s, cx, cy, r, t) {
        const taille = s < 240 ? 13 : 14;
        x.font = `600 ${taille}px Montserrat, sans-serif`; x.fillStyle = TRAIT; x.textBaseline = 'middle';
        const mot = (texte, px, py, aligne = 'center') => { x.textAlign = aligne; x.fillText(texte, px, py); };
        x.strokeStyle = TRAIT; x.lineWidth = 1.2;
        if (this.debout) {
            mot('avant de l’œil', 2, cy + r * 1.14, 'left');
            mot('macula', s - 2, cy - r * 1.02, 'right');
            x.beginPath(); x.moveTo(s - 24, cy - r * 1.02 + taille * 0.8); x.lineTo(cx + r * 1.02, cy - 7); x.stroke();
        } else {
            mot('macula', cx, cy - r * 1.17);
            mot('avant de l’œil', cx, cy + r * 1.36);
        }
        const haut = PLEIN * 2 * r * t, bord = cy - r + haut;   /* hauteur et bord inférieur de la bulle */
        if (t > 0.22) { mot('gaz', cx, cy - r + Math.max(taille + 4, Math.min(haut / 2, r * 0.9))); }
        else if (t > 0) {   /* bulle trop petite pour contenir le mot : il est dessous, relié par un trait */
            const y = cy - r * 0.32;
            mot('gaz', cx, y);
            x.beginPath(); x.moveTo(cx, y - taille * 0.8); x.lineTo(cx, cy - r * 0.96 + Math.max(haut, r * 0.17) + 3); x.stroke();
        }
        const fond = cy + r * (this.debout ? 0.9 : 0.58), sous = t > 0 && t <= 0.22 ? cy : bord;
        if (fond - sous > taille * 1.6) { mot('liquide', cx, (sous + fond) / 2); }
    }
}

export function definir(outils, dessins) {
    o = outils; decors = dessins;
    customElements.define('gas-bubble-simulator', SimulateurBulle);
}
