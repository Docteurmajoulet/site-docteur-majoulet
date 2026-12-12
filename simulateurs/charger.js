/* simulateurs/charger.js — docteurmajoulet.com — TECH69BI-2026-12-12
   Charge un simulateur (implants de cataracte, vision et maladies de la rétine) quand le patient s’en approche, jamais avant :
   rien ne pèse sur l’affichage de la page. Module : les navigateurs trop anciens l’ignorent et gardent le texte de la page.
   CSP du site : ni <style>, ni style="", ni innerHTML (Trusted Types) ; les styles sont dans simulateurs.css. */
const version = new URL(import.meta.url).search;
const FICHIERS = { 'iol-simulator': 'implants', 'retinal-vision-simulator': 'vision' };
let styles = null;

function chargerStyles() {
    if (!styles) {
        styles = new Promise((suite, echec) => {
            const lien = document.createElement('link');
            lien.rel = 'stylesheet';
            lien.href = '/simulateurs/simulateurs.css' + version;
            lien.onload = suite;
            lien.onerror = echec;
            document.head.appendChild(lien);
        });
    }
    return styles;
}

async function charger(balise) {
    if (customElements.get(balise)) { return; }
    const [outils, module] = await Promise.all([import('./outils.js' + version), import('./' + FICHIERS[balise] + '.js' + version), chargerStyles()]);
    if (!customElements.get(balise)) { module.definir(outils); }
}

const cibles = document.querySelectorAll(Object.keys(FICHIERS).join(','));
if ('IntersectionObserver' in window) {
    const vigie = new IntersectionObserver(entrees => entrees.forEach(e => {
        if (!e.isIntersecting) { return; }
        vigie.unobserve(e.target);
        charger(e.target.localName).catch(() => { /* réseau coupé : le texte de la page reste, sans image */ });
    }), { rootMargin: '500px 0px' });
    cibles.forEach(c => vigie.observe(c));
} else {
    cibles.forEach(c => charger(c.localName).catch(() => {}));
}
