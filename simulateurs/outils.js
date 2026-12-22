/* simulateurs/outils.js — TECH69BI-2026-12-12 — fabrication du DOM sans innerHTML, toiles nettes sur écran fin, flou logiciel.
   Le flou n’utilise pas ctx.filter : des navigateurs (Safari, donc beaucoup d’iPhone) l’ignorent sans erreur, et chaque implant
   paraîtrait net à toutes les distances. */

/** Espaces insécables de la typographie française (jamais U+202F : absente de la police du site). */
export const fr = t => t.replace(/ ([:;?!])/g, '\u00a0$1').replace(/(\d) (h|cm|m)\b/g, '$1\u00a0$2');

/** Texte dont les délais « 24-48 h » ne se coupent pas en fin de ligne. */
export const delais = t => t.split(/(24-48 h)/).map(x => x === '24-48 h' ? el('span', { class: 'sans-coupure' }, x) : fr(x));

export function el(balise, attributs = {}, ...enfants) {
    const e = document.createElement(balise);
    for (const [nom, valeur] of Object.entries(attributs)) {
        if (nom.startsWith('on')) { e.addEventListener(nom.slice(2), valeur); }
        else if (nom.startsWith('aria-')) { e.setAttribute(nom, fr(String(valeur))); }
        else if (valeur === true) { e.setAttribute(nom, ''); }
        else if (valeur !== false && valeur !== null && valeur !== undefined) { e.setAttribute(nom, String(valeur)); }
    }
    e.append(...enfants.filter(x => x !== null && x !== undefined).map(x => typeof x === 'string' ? fr(x) : x));
    return e;
}

/** Groupe de boutons à bascule (un seul enfoncé). `choix` : [[valeur, libellé, précision?], …] */
export function groupe(nom, classe, choix, actif, surChoix) {
    const boutons = choix.map(([valeur, libelle, precision]) => el('button', {
        type: 'button', 'aria-pressed': valeur === actif, 'data-valeur': valeur,
        onclick: () => { boutons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.valeur === valeur))); surChoix(valeur); }
    }, el('span', { class: 'sim-choix' }, libelle), precision ? el('span', { class: 'sim-precision' }, precision) : null));
    return el('div', { class: classe, role: 'group', 'aria-label': nom }, ...boutons);
}

export const densite = () => Math.min(2, Math.max(1, window.devicePixelRatio || 1));

export function toile(l, h, d = 1) {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(l * d));
    c.height = Math.max(1, Math.round(h * d));
    return c;
}

/** Rend tout de suite la mémoire d’une toile : Safari sur iPhone en plafonne le total, et une toile de trop reste vide. */
export const liberer = (...toiles) => toiles.forEach(t => { if (t) { t.width = t.height = 0; } });

/** Ajuste une toile affichée à `l` × `h` px CSS ; le dessin se fait en px CSS. */
export function ajuster(c, l, h, d) {
    c.width = Math.round(l * d);
    c.height = Math.round(h * d);
    const x = c.getContext('2d');
    x.setTransform(d, 0, 0, d, 0, 0);
    return x;
}

function passe(src, dst, l, h, r) {
    /* moyenne glissante horizontale, résultat transposé : deux appels font les deux directions */
    const n = 2 * r + 1;
    for (let y = 0; y < h; y++) {
        for (let k = 0; k < 4; k++) {
            let s = 0;
            const base = y * l * 4 + k;
            for (let i = -r; i <= r; i++) { s += src[base + Math.min(l - 1, Math.max(0, i)) * 4]; }
            for (let x = 0; x < l; x++) {
                dst[(x * h + y) * 4 + k] = s / n;
                s += src[base + Math.min(l - 1, x + r + 1) * 4] - src[base + Math.max(0, x - r) * 4];
            }
        }
    }
}

/** Copie floue d’une toile (flou gaussien approché par trois moyennes, rayon en px de la toile). Le flou est calculé sur une
 *  image réduite : il efface de toute façon les détails que la réduction perd, et reste rapide sur un téléphone. */
export function flouter(source, sigma) {
    const copie = toile(source.width, source.height);
    const x = copie.getContext('2d');
    if (sigma < 0.3) { x.drawImage(source, 0, 0); return copie; }
    const k = Math.min(8, Math.max(1, Math.floor(sigma / 2)));
    const l = Math.max(2, Math.round(source.width / k)), h = Math.max(2, Math.round(source.height / k));
    const petite = toile(l, h), p = petite.getContext('2d', { willReadFrequently: true });
    p.imageSmoothingQuality = 'high';
    p.drawImage(source, 0, 0, l, h);
    const image = p.getImageData(0, 0, l, h);
    const s = sigma / k;
    /* couleurs prémultipliées : sans cela, les bords transparents noircissent */
    const a = new Float32Array(image.data.length), b = new Float32Array(image.data.length), o = image.data;
    for (let i = 0; i < o.length; i += 4) { const t = o[i + 3] / 255; a[i] = o[i] * t; a[i + 1] = o[i + 1] * t; a[i + 2] = o[i + 2] * t; a[i + 3] = o[i + 3]; }
    /* trois moyennes de rayon 1 donnent déjà un écart-type de 1,41 px : en dessous, on mélange avec l’image nette */
    const r = Math.max(1, Math.round((Math.sqrt(4 * s * s + 1) - 1) / 2)), force = Math.min(1, s * s / 2);
    const nette = force < 1 ? a.slice() : null;
    for (let n = 0; n < 3; n++) { passe(a, b, l, h, r); passe(b, a, h, l, r); }
    for (let i = 0; i < o.length; i += 4) {
        for (let c = 0; c < 4; c++) { if (nette) { a[i + c] = nette[i + c] + (a[i + c] - nette[i + c]) * force; } }
        const t = a[i + 3] / 255 || 1;
        o[i] = a[i] / t; o[i + 1] = a[i + 1] / t; o[i + 2] = a[i + 2] / t; o[i + 3] = a[i + 3];
    }
    p.putImageData(image, 0, 0);
    x.imageSmoothingQuality = 'high';
    x.drawImage(petite, 0, 0, source.width, source.height);
    liberer(petite);
    return copie;
}

export function arrondi(x, g, h, l, t, r) {
    x.beginPath();
    x.moveTo(g + r, h);
    x.arcTo(g + l, h, g + l, h + t, r);
    x.arcTo(g + l, h + t, g, h + t, r);
    x.arcTo(g, h + t, g, h, r);
    x.arcTo(g, h, g + l, h, r);
    x.closePath();
}

/** Écrit un texte en revenant à la ligne ; renvoie l’ordonnée de la ligne suivante. */
export function paragraphe(x, texte, g, y, largeur, interligne, max = Infinity) {
    let ligne = '', n = 0;
    for (const mot of fr(texte).split(' ')) {
        const essai = ligne ? ligne + ' ' + mot : mot;
        if (ligne && x.measureText(essai).width > largeur) {
            x.fillText(ligne, g, y); y += interligne; ligne = mot;
            if (++n >= max) { return y; }
        } else { ligne = essai; }
    }
    if (ligne) { x.fillText(ligne, g, y); y += interligne; }
    return y;
}

export const POLICE = 'Montserrat, "Montserrat Fallback", sans-serif';
export const SERIF = 'Georgia, "Times New Roman", serif';

/** Redessine quand la largeur change vraiment (rotation du téléphone, texte agrandi), pas à chaque pixel. */
export function suivreLargeur(element, redessiner) {
    let derniere = 0, attente = 0;
    const mesurer = () => {
        const l = Math.round(element.clientWidth);
        if (l && Math.abs(l - derniere) > 1) { derniere = l; redessiner(l); }
    };
    if ('ResizeObserver' in window) {
        new ResizeObserver(() => { cancelAnimationFrame(attente); attente = requestAnimationFrame(mesurer); }).observe(element);
    } else { window.addEventListener('resize', mesurer); }
    mesurer();
}
