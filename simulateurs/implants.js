/* simulateurs/implants.js — TECH69BI-2026-12-12 — <iol-simulator> : la vision sans lunettes selon l’implant de cataracte.
   Contraste et halos : audit du 12/12/2026. Flous de jour recalculés, pour ne pas noircir l’implant remboursé : tache de flou =
   pupille (3 mm) × défaut de mise au point (2,9 D à 35 cm, 1,4 D à 70 cm), rapportée à la taille des lettres dessinées ; l’écart-type
   du flou vaut le quart de la tache. Les textes suivent /implants-monofocaux et /implants-multifocaux
   (halos : « sans différence nette » entre EDOF et trifocal, méta-analyse de 2023) ; à modifier en même temps que ces fiches.
   Relecture du 14/12, appliquée le 21/12 : à distance égale de mise au point, même flou pour les deux réglages du monofocal
   (écran 2,2 ; tableau de bord 2,8) ; la réserve sur la macula et le glaucome n’est écrite qu’une fois, sous l’image. */
let o;

const PROFILS = {
    'monofocal-loin': {
        nom: 'Monofocal', precision: 'réglé pour voir de loin',
        flou: { loin: 0, ecran: 2.2, pres: 3.2 }, nuit: { route: 0, bord: 2.8 }, contraste: 1, halo: null,
        verdict: { loin: 'Nette', ecran: 'Floue : lunettes pour l’écran', pres: 'Floue : lunettes pour lire', nuit: 'Route nette ; tableau de bord flou' },
        note: 'Des lunettes restent nécessaires pour lire et pour l’écran. Cet implant est pris en charge par l’Assurance Maladie.'
    },
    edof: {
        nom: 'EDOF', precision: 'profondeur de champ étendue',
        flou: { loin: 0.2, ecran: 0.4, pres: 1.6 }, nuit: { route: 0.2, bord: 0.5 }, contraste: 0.97, halo: 'diffus',
        verdict: { loin: 'Nette', ecran: 'Nette', pres: 'Limitée : lunettes pour les petits caractères', nuit: 'Halos autour des lumières, contraste un peu réduit' },
        note: 'Cet implant est conçu pour voir de loin et à distance d’écran sans lunettes ; pour lire longtemps ou de petits caractères, des lunettes sont souvent utiles. Des halos autour des lumières sont fréquents la nuit, sans différence nette avec un trifocal. Un surcoût non pris en charge par l’Assurance Maladie peut s’ajouter.'
    },
    trifocal: {
        nom: 'Trifocal', precision: 'un implant multifocal',
        flou: { loin: 0.35, ecran: 0.45, pres: 0.45 }, nuit: { route: 0.35, bord: 0.5 }, contraste: 0.92, halo: 'anneaux',
        verdict: { loin: 'Nette', ecran: 'Nette', pres: 'Nette, souvent sans lunettes', nuit: 'Halos autour des lumières, contraste un peu réduit' },
        note: 'C’est l’implant qui permet le plus souvent de se passer de lunettes. En échange, des halos autour des lumières sont fréquents la nuit, et le contraste est un peu plus faible. Un surcoût non pris en charge par l’Assurance Maladie peut s’ajouter.'
    },
    'monofocal-pres': {
        nom: 'Monofocal', precision: 'réglé pour voir de près',
        flou: { loin: 3.2, ecran: 2.2, pres: 0 }, nuit: { route: 5.5, bord: 2.8 }, contraste: 1, halo: 'myope',
        verdict: { loin: 'Floue : lunettes pour conduire', ecran: 'Floue : lunettes souvent utiles', pres: 'Nette, sans lunettes', nuit: 'Floue sans lunettes : elles sont indispensables pour conduire' },
        note: 'Un choix possible, par exemple pour une personne myope qui a toujours lu sans lunettes. Il faut des lunettes pour conduire. Cet implant est pris en charge par l’Assurance Maladie.'
    }
};
const PLANS = { loin: ['De loin', 'plus de 5 mètres'], ecran: ['Sur écran', 'environ 70 cm'], pres: ['De près', 'environ 35 cm'] };
const LECTURE = 'Le matin, la lumière entre dans le salon. Sur la table, un livre ouvert, une tasse de café et le journal. On tourne la page, on cherche ses clés, on lit l’heure sur le téléphone.';

/* ---------- scènes de jour ---------- */
const SCENES = {
    loin(x, l, h) {
        const ciel = x.createLinearGradient(0, 0, 0, h * 0.4);
        ciel.addColorStop(0, '#bcd3de'); ciel.addColorStop(1, '#e6eef1');
        x.fillStyle = ciel; x.fillRect(0, 0, l, h);
        x.fillStyle = '#e4dccb'; x.fillRect(0, h * 0.2, l, h * 0.66);
        x.fillStyle = '#55636b'; x.fillRect(0, h * 0.1, l, h * 0.1);
        x.fillStyle = '#cfc4ac'; x.fillRect(0, h * 0.2, l, 3); x.fillRect(0, h * 0.52, l, 3);
        const pas = Math.max(46, l / 6), f = pas * 0.5;
        for (let g = pas * 0.25; g < l - f * 0.6; g += pas) {
            x.fillStyle = '#34424a'; x.fillRect(g, h * 0.26, f, h * 0.2);
            x.strokeStyle = '#f9f7f2'; x.lineWidth = 1.6; x.strokeRect(g, h * 0.26, f, h * 0.2);
            x.beginPath(); x.moveTo(g + f / 2, h * 0.26); x.lineTo(g + f / 2, h * 0.46); x.moveTo(g, h * 0.36); x.lineTo(g + f, h * 0.36); x.stroke();
        }
        const pl = Math.min(l - 24, 236), px = (l - pl) / 2, ph = Math.min(58, h * 0.29), py = h * 0.555;
        x.fillStyle = '#1f4e79'; x.fillRect(px, py, pl, ph);
        x.strokeStyle = '#ffffff'; x.lineWidth = 2; x.strokeRect(px + 4, py + 4, pl - 8, ph - 8);
        x.fillStyle = '#ffffff'; x.textAlign = 'center';
        x.font = `600 ${Math.round(ph * 0.22)}px ${o.POLICE}`; x.fillText('BOULOGNE-BILLANCOURT', l / 2, py + ph * 0.42);
        x.font = `700 ${Math.round(ph * 0.3)}px ${o.POLICE}`; x.fillText('RUE D’AGUESSEAU', l / 2, py + ph * 0.78);
        x.textAlign = 'left';
        x.fillStyle = '#b9b1a1'; x.fillRect(0, h * 0.86, l, h * 0.14);
        x.fillStyle = '#8f8878'; x.fillRect(0, h * 0.86, l, 2);
    },
    ecran(x, l, h) {
        x.fillStyle = '#ded6c5'; x.fillRect(0, 0, l, h);
        x.fillStyle = '#c3b79d'; x.fillRect(0, h * 0.84, l, h * 0.16);
        x.fillStyle = '#4c5a62'; x.fillRect(l / 2 - 16, h * 0.78, 32, h * 0.1); x.fillRect(l / 2 - 46, h * 0.865, 92, 6);
        const m = Math.max(12, l * 0.06), b = h * 0.8;
        x.fillStyle = '#1f282d'; o.arrondi(x, m, h * 0.06, l - 2 * m, b - h * 0.06, 8); x.fill();
        const g = m + 9, t = h * 0.06 + 9, el = l - 2 * m - 18, eh = b - h * 0.06 - 18;
        x.fillStyle = '#ffffff'; x.fillRect(g, t, el, eh);
        x.fillStyle = '#283339'; x.fillRect(g, t, el, 24);
        x.fillStyle = '#ffffff'; x.font = `600 12px ${o.POLICE}`; x.fillText('Messagerie', g + 10, t + 16);
        x.fillStyle = '#283339'; x.font = `700 14px ${o.POLICE}`; x.fillText('Rappel de rendez-vous', g + 10, t + 47);
        x.font = `400 13px ${o.POLICE}`; x.fillStyle = '#34424a';
        o.paragraphe(x, 'Pensez à apporter vos dernières lunettes et la liste de vos collyres habituels.', g + 10, t + 69, el - 20, 18, Math.max(1, Math.floor((eh - 62) / 18)));
    },
    pres(x, l, h) {
        x.fillStyle = '#cfc4ac'; x.fillRect(0, 0, l, h);
        const m = Math.max(10, l * 0.05);
        x.fillStyle = 'rgba(40, 51, 57, 0.16)'; x.fillRect(m + 4, 14, l - 2 * m, h);
        x.fillStyle = '#fffdf7'; x.fillRect(m, 10, l - 2 * m, h);
        x.fillStyle = '#283339'; x.font = `700 16px ${o.SERIF}`; x.fillText('Chapitre premier', m + 16, 38);
        x.font = `400 14px ${o.SERIF}`;
        const y = o.paragraphe(x, LECTURE, m + 16, 62, l - 2 * m - 32, 20, Math.max(2, Math.floor((h - 62 - 26) / 20)));
        x.font = `400 11.5px ${o.SERIF}`; x.fillStyle = '#34424a';
        o.paragraphe(x, 'Note en petits caractères, au bas de la page, comme sur une notice ou une étiquette.', m + 16, Math.min(h - 10, y + 8), l - 2 * m - 32, 15, Math.max(1, Math.floor((h - y - 4) / 15)));
    }
};

/* ---------- conduite de nuit ---------- */
function route(x, l, h) {
    const ciel = x.createLinearGradient(0, 0, 0, h * 0.55);
    ciel.addColorStop(0, '#05090c'); ciel.addColorStop(1, '#16222a');
    x.fillStyle = ciel; x.fillRect(0, 0, l, h);
    x.fillStyle = '#222e35'; x.beginPath(); x.moveTo(-l * 0.05, h * 0.82); x.lineTo(l * 0.42, h * 0.46); x.lineTo(l * 0.58, h * 0.46); x.lineTo(l * 1.05, h * 0.82); x.closePath(); x.fill();
    x.strokeStyle = 'rgba(249, 247, 242, 0.75)'; x.lineWidth = 3; x.setLineDash([16, 14]);
    x.beginPath(); x.moveTo(l * 0.5, h * 0.47); x.lineTo(l * 0.5, h * 0.8); x.stroke(); x.setLineDash([]);
    const pl = Math.min(220, l * 0.46), ph = Math.min(64, h * 0.2), px = l - pl - 14, py = h * 0.1;
    x.fillStyle = '#14532d'; x.fillRect(px, py, pl, ph); x.strokeStyle = '#ffffff'; x.lineWidth = 2; x.strokeRect(px + 4, py + 4, pl - 8, ph - 8);
    x.fillStyle = '#ffffff'; x.textAlign = 'center';
    x.font = `700 ${Math.round(ph * 0.29)}px ${o.POLICE}`; x.fillText('PARIS – AUTEUIL', px + pl / 2, py + ph * 0.45);
    x.font = `600 ${Math.round(ph * 0.24)}px ${o.POLICE}`; x.fillText('Sortie 500 m', px + pl / 2, py + ph * 0.78);
    x.textAlign = 'left';
    const v = l / 760;
    x.fillStyle = '#0b1216';
    o.arrondi(x, l * 0.27, h * 0.475, 114 * Math.max(0.62, v), 46 * Math.max(0.62, v), 8); x.fill();
    o.arrondi(x, l * 0.6, h * 0.47, 92 * Math.max(0.62, v), 38 * Math.max(0.62, v), 7); x.fill();
}
function phares(l, h) {
    const v = Math.max(0.62, l / 760), a = l * 0.27, b = l * 0.6, ya = h * 0.475 + 28 * v, yb = h * 0.47 + 22 * v;
    return [[a + 18 * v, ya, '#fff3c4', 7 * v, 1], [a + 96 * v, ya, '#fff3c4', 7 * v, 1], [b + 13 * v, yb, '#ff6b57', 5 * v, 0.72], [b + 79 * v, yb, '#ff6b57', 5 * v, 0.72],
        [l * 0.13, h * 0.2, '#ffe2a3', 5 * v, 0.8], [l * 0.31, h * 0.29, '#ffe2a3', 4 * v, 0.6]];
}
function lumiere(x, [g, y, couleur, coeur, taille], halo, echelle) {
    const t = taille * echelle, disque = (r, arrets) => {
        const d = x.createRadialGradient(g, y, 0, g, y, r);
        arrets.forEach(([p, c]) => d.addColorStop(p, c));
        x.fillStyle = d; x.beginPath(); x.arc(g, y, r, 0, Math.PI * 2); x.fill();
    };
    x.save();
    disque((halo === 'myope' ? 40 : 22) * t, [[0, couleur], [0.25, couleur + 'aa'], [1, couleur + '00']]);
    if (halo === 'diffus') { disque(52 * t, [[0, 'rgba(255, 255, 255, 0.3)'], [0.5, couleur + '48'], [1, couleur + '00']]); }
    if (halo === 'anneaux') {
        [16, 27, 39, 52].forEach((r, i) => { x.globalAlpha = 0.46 - i * 0.08; x.strokeStyle = couleur; x.lineWidth = i ? 1.5 : 2.2; x.beginPath(); x.arc(g, y, r * t, 0, Math.PI * 2); x.stroke(); });
        x.globalAlpha = 0.2; x.strokeStyle = '#ffffff'; x.lineWidth = 1;
        for (let a = 0; a < 12; a++) { const u = a * Math.PI / 6; x.beginPath(); x.moveTo(g + Math.cos(u) * 8 * t, y + Math.sin(u) * 8 * t); x.lineTo(g + Math.cos(u) * 44 * t, y + Math.sin(u) * 44 * t); x.stroke(); }
        x.globalAlpha = 1;
    }
    x.beginPath(); x.arc(g, y, halo === 'myope' ? 26 * t : coeur, 0, Math.PI * 2); x.fillStyle = halo === 'myope' ? couleur + '66' : '#ffffff'; x.fill();
    x.restore();
}
function bord(x, l, h) {
    x.fillStyle = '#090f13'; x.beginPath(); x.moveTo(0, h * 0.79); x.quadraticCurveTo(l / 2, h * 0.71, l, h * 0.79); x.lineTo(l, h); x.lineTo(0, h); x.closePath(); x.fill();
    x.strokeStyle = '#3c4a52'; x.lineWidth = 2; x.stroke();
    const r = Math.min(42, h * 0.11), cx = l * 0.3, cy = h * 0.9;
    x.strokeStyle = '#9cc7d8'; x.beginPath(); x.arc(cx, cy, r, Math.PI * 0.85, Math.PI * 2.15); x.stroke();
    x.fillStyle = '#f9f7f2'; x.textAlign = 'center'; x.font = `700 ${Math.round(r * 0.62)}px ${o.POLICE}`; x.fillText('50', cx, cy + r * 0.14);
    x.font = `600 ${Math.max(10, Math.round(r * 0.3))}px ${o.POLICE}`; x.fillStyle = '#b8c5cb'; x.fillText('km/h', cx, cy + r * 0.56);
    x.textAlign = 'left';
    const g = l * 0.5, el = l * 0.42, eh = h * 0.15, t = h * 0.815;
    x.fillStyle = '#22303a'; o.arrondi(x, g, t, el, eh, 7); x.fill();
    const c = Math.max(11, Math.min(15, el / 15));
    x.fillStyle = '#bfe0ec'; x.font = `700 ${c}px ${o.POLICE}`; x.fillText('Sortie à 500 m', g + 12, t + eh * 0.42);
    x.fillStyle = '#e6ecef'; x.font = `400 ${c}px ${o.POLICE}`; x.fillText('Arrivée : 21 h 18', g + 12, t + eh * 0.8);
}

/** Baisse de contraste : mélange vers le gris moyen, comme le ferait contrast(c). */
function affadir(x, l, h, c) {
    if (c >= 1) { return; }
    x.save(); x.globalAlpha = 1 - c; x.fillStyle = '#808080'; x.fillRect(0, 0, l, h); x.restore();
}

class SimulateurImplants extends HTMLElement {
    connectedCallback() {
        if (this.pret) { return; }
        this.pret = true;
        const { el, groupe } = o;
        const voulu = this.getAttribute('implant');
        this.profil = PROFILS[voulu] ? voulu : 'monofocal-loin';
        this.ambiance = 'jour';
        this.vues = {};
        const vue = (cle, titre, distance) => {
            const c = el('canvas', { role: 'img' }), verdict = el('strong', { class: 'sim-verdict' });
            this.vues[cle] = { c, verdict, titre, net: null };
            return el('figure', { class: 'sim-vue' }, c, el('figcaption', {}, el('span', { class: 'sim-vue-titre' }, titre, el('span', {}, distance)), verdict));
        };
        this.jour = el('div', { class: 'sim-jour' }, ...Object.entries(PLANS).map(([c, [t, d]]) => vue(c, t, d)));
        this.nuit = el('div', { class: 'sim-nuit', hidden: true }, vue('nuit', 'La nuit, au volant', 'phares, panneau et tableau de bord'));
        this.note = el('p', { class: 'sim-note', role: 'status' });
        this.replaceChildren(el('div', { class: 'sim' },
            groupe('Implant', 'sim-onglets', Object.entries(PROFILS).map(([k, p]) => [k, p.nom, p.precision]), this.profil, v => { this.profil = v; this.dessiner(); }),
            groupe('Moment', 'sim-segments', [['jour', 'De jour'], ['nuit', 'De nuit, au volant']], 'jour', v => { this.ambiance = v; this.jour.hidden = v !== 'jour'; this.nuit.hidden = v !== 'nuit'; this.preparer(); }),
            this.jour, this.nuit, this.note,
            el('p', { class: 'sim-reserve' }, 'Images indicatives, œil opéré, sans lunettes. Le résultat réel dépend de votre œil : astigmatisme, pupille, larmes, rétine. Un implant multifocal ou EDOF est en général déconseillé en cas de maladie de la macula (DMLA, membrane épirétinienne) ou de glaucome évolué.')));
        document.fonts.ready.then(() => o.suivreLargeur(this, () => this.preparer()));
    }

    preparer() {
        const d = this.d = o.densite();
        for (const [cle, v] of Object.entries(this.vues)) {
            const l = Math.round(v.c.parentNode.clientWidth);
            if (!l) { continue; }   /* ambiance masquée */
            const h = cle === 'nuit' ? Math.round(Math.min(440, Math.max(240, l * 0.58))) : Math.round(l > 420 ? Math.min(200, l * 0.4) : Math.max(150, Math.min(230, l * 0.5 + (l < 300 ? 70 : 0))));
            v.l = l; v.h = h; v.x = o.ajuster(v.c, l, h, d);
            const nette = dessin => { const t = o.toile(l, h, d), x = t.getContext('2d'); x.scale(d, d); dessin(x, l, h); return t; };
            if (v.net) { o.liberer(...(v.net.route ? [v.net.route, v.net.bord] : [v.net])); }
            v.net = cle === 'nuit' ? { route: nette(route), bord: nette(bord) } : nette(SCENES[cle]);
        }
        this.dessiner();
    }

    dessiner() {
        const p = PROFILS[this.profil], nom = `${p.nom}, ${p.precision}`;
        for (const [cle, v] of Object.entries(this.vues)) {
            v.verdict.textContent = o.fr(p.verdict[cle]);
            v.c.setAttribute('aria-label', `${v.titre}, avec l’implant ${nom} : ${p.verdict[cle].toLowerCase()}`);
            if (!v.net) { continue; }
            const { x, l, h } = v, poser = (t, s) => { const f = o.flouter(t, s * this.d); x.drawImage(f, 0, 0, l, h); o.liberer(f); };
            x.clearRect(0, 0, l, h);
            if (cle === 'nuit') {
                poser(v.net.route, p.nuit.route);
                affadir(x, l, h, p.contraste);
                phares(l, h).forEach(f => lumiere(x, f, p.halo, Math.max(0.62, l / 760)));
                poser(v.net.bord, p.nuit.bord);
            } else { poser(v.net, p.flou[cle]); affadir(x, l, h, p.contraste); }
        }
        const note = o.fr(p.note);
        if (this.note.textContent !== note) { this.note.textContent = note; }   /* role=status : pas de relecture sans changement */
    }
}

export function definir(outils) {
    o = outils;
    customElements.define('iol-simulator', SimulateurImplants);
}
