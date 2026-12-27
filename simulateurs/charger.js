/* simulateurs/charger.js — docteurmajoulet.com — TECH69BI-2026-12-12
   Charge un simulateur (implants de cataracte, vision et maladies de la rétine, bulle de gaz) quand le patient s’en approche, jamais avant :
   rien ne pèse sur l’affichage de la page. Module : les navigateurs trop anciens l’ignorent et gardent le texte de la page.
   CSP du site : ni <style>, ni style="", ni innerHTML (Trusted Types) ; les styles sont dans simulateurs.css. */
const version = new URL(import.meta.url).search;
const FICHIERS = { 'iol-simulator': 'implants', 'retinal-vision-simulator': 'vision', 'gas-bubble-simulator': 'bulle', 'vue-patient': 'regard' };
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
    const [outils, module, vision] = await Promise.all([import('./outils.js' + version), import('./' + FICHIERS[balise] + '.js' + version),
        balise === 'gas-bubble-simulator' || balise === 'vue-patient' ? import('./vision.js' + version) : null, chargerStyles()]);
    if (!customElements.get(balise)) { module.definir(outils, vision && vision.dessins, vision); }
}

/* Réseau coupé : pas de titre « Simulation » au-dessus d’un vide. Sans JavaScript, main.css masque déjà la section. */
const masquer = cible => { const section = cible.closest('.simulation'); if (section) { section.hidden = true; } };

/* TECH70H-2026-12-27 — la scène de l’accueil touche le premier écran : elle attend que la page soit affichée, le portrait passe d’abord.
   En attendant, .vue-prete donne aux cinq liens la hauteur des boutons ; sans réseau, ils redeviennent des liens avec leur délai. */
const pageAffichee = new Promise(suite => {
    const prete = () => setTimeout(suite, 700);   // marge après le chargement : la scène est déjà à l’écran en image, seule l’animation attend
    if (document.readyState === 'complete') { prete(); } else { addEventListener('load', prete, { once: true }); }
});
const lancer = async cible => {
    const vue = cible.closest('.vue');
    if (vue) { await pageAffichee; }
    await charger(cible.localName).catch(() => { masquer(cible); if (vue) { vue.classList.remove('vue-prete'); } });
};

const cibles = document.querySelectorAll(Object.keys(FICHIERS).join(','));
cibles.forEach(c => { if (c.closest('.vue')) { c.closest('.vue').classList.add('vue-prete'); } });
if ('IntersectionObserver' in window) {
    const vigie = new IntersectionObserver(entrees => entrees.forEach(e => {
        if (!e.isIntersecting) { return; }
        vigie.unobserve(e.target);
        lancer(e.target);
    }), { rootMargin: '500px 0px' });
    cibles.forEach(c => vigie.observe(c));
} else {
    cibles.forEach(lancer);
}
