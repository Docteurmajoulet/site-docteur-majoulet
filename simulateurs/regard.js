/* simulateurs/regard.js — TECH70H-2026-12-27 — <vue-patient> : « Que voyez-vous ? » sur /pathologies.
   La liste des symptômes de la page (des liens, lisibles sans JavaScript) devient un choix : la scène montre la gêne, la ligne ouverte
   dit quoi faire et garde le lien. Le moteur (regard, déformations, voile, corps flottants) est celui de vision.js.
   Rien ne bouge tout seul (WCAG 2.2.2) : la scène ne change qu’au choix d’une ligne ou quand le lecteur déplace le regard. */
const borne = (v, a, b) => Math.min(b, Math.max(a, v));

/* depart → arrivee : la gêne s’installe en moins d’une seconde après le choix. Textes : MALADIES (vision.js), sauf la cataracte. */
const VUES = {
    decollement: { depart: -80, arrivee: 46, court: 'voile noir', nom: 'un voile noir' },
    dpv: { depart: 100, arrivee: 100, court: 'corps flottants, éclairs', nom: 'des corps flottants et des éclairs' },
    dmla: { depart: 8, arrivee: 62, court: 'lignes déformées, tache', nom: 'des lignes déformées et une tache au centre' },
    cataracte: { depart: 0, arrivee: 100, court: 'cataracte', nom: 'la vue voilée d’une cataracte', texte: 'La vue se trouble peu à peu. Les lumières éblouissent et les couleurs jaunissent.' }
};

export function definir(outils, dessins, vision) {
    const { SimulateurVision, MALADIES } = vision.moteur(outils), { el } = outils;

    class VuePatient extends SimulateurVision {
        connectedCallback() {
            if (this.pret) { return; }
            this.pret = true;
            this.image = this.querySelector('img');
            this.lignes = [...this.closest('section').querySelectorAll('li[data-vue]')];
            this.maladie = 'normale'; this.force = 0; this.normale = false; this.ampleur = 1.4;
            this.calme = window.matchMedia('(prefers-reduced-motion: reduce)');
            this.etat = { x: 0.5, y: 0.5, cx: 0.5, cy: 0.5, tx: 0, ty: 0, eclair: 0, dernier: -9999, course: 0 };
            this.c = el('canvas', { role: 'img', 'aria-label': 'Une table devant une fenêtre, en vision normale' });
            this.legende = el('p', { class: 'vue-legende', role: 'status' }, 'Vision normale');
            this.append(this.c, this.legende);
            this.lignes.forEach(li => this.preparer(li));
            const viser = e => { const r = this.c.getBoundingClientRect(); this.regarder((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height); };
            this.addEventListener('pointermove', viser);
            this.addEventListener('pointerdown', viser);
            this.image.loading = 'eager';
            this.image.decode().then(() => {
                const tailler = () => {
                    const l = this.clientWidth, h = this.clientHeight;
                    if (!l || !h || (l === this.l && h === this.h)) { return; }
                    this.l = l; this.h = h; this.d = l > 700 ? Math.min(1.5, Math.max(1, outils.densite())) : outils.densite();
                    this.x = outils.ajuster(this.c, l, h, this.d);
                    if (!this.source) { this.placerRegard(); }
                    this.decor(); this.calculer(); this.classList.add('vue-prete');
                };
                new ResizeObserver(tailler).observe(this);
                tailler();
            }).catch(() => {});
        }

        /** Un lien de la liste devient un bouton ; le délai et le lien passent dans la réponse, dessous. */
        preparer(li) {
            const lien = li.querySelector('a'), signe = lien.querySelector('.signe').textContent, conduite = lien.querySelector('.conduite').textContent, vue = li.dataset.vue;
            const texte = VUES[vue] && (VUES[vue].texte || MALADIES[vue].texte), suite = el('a', { href: lien.getAttribute('href') }, li.dataset.lien);
            const reponse = el('div', { class: 'vue-reponse', id: 'vue-' + vue, hidden: true },
                texte ? el('p', {}, texte) : null, el('p', { class: 'vue-conduite' }, el('strong', {}, ...outils.delais(conduite))), el('p', {}, suite));
            const bouton = el('button', { type: 'button', class: 'vue-signe', 'aria-expanded': false, 'aria-controls': 'vue-' + vue, onclick: () => this.choisir(bouton.getAttribute('aria-expanded') === 'true' ? null : li) }, signe);
            const actif = document.activeElement === lien;   // arrivé au clavier sur ce lien : il garde sa place sur le bouton
            li.replaceChildren(bouton, reponse);
            if (actif) { bouton.focus({ preventScroll: true }); }
        }

        choisir(li) {
            this.lignes.forEach(l => { const ouvert = l === li; l.querySelector('button').setAttribute('aria-expanded', String(ouvert)); l.querySelector('.vue-reponse').hidden = !ouvert; });
            const vue = li && VUES[li.dataset.vue];
            this.maladie = vue ? li.dataset.vue : 'normale';
            this.legende.textContent = vue ? 'Simulation\u00a0: ' + vue.court : 'Vision normale';
            this.c.setAttribute('aria-label', vue ? 'La même scène avec ' + vue.nom : 'Une table devant une fenêtre, en vision normale');
            if (!this.source) { return; }
            this.placerRegard();
            if (this.maladie === 'dpv' && !this.calme.matches) { this.etat.dernier = performance.now(); this.etat.course = 0; }
            this.monter(vue);
        }

        monter(vue) {
            cancelAnimationFrame(this.montee);
            if (!vue || this.calme.matches || vue.depart === vue.arrivee) { this.force = vue ? vue.arrivee : 0; this.calculer(); if (this.maladie === 'dpv') { this.animer(); } return; }
            const debut = performance.now(), pas = t => {
                const k = borne((t - debut) / 850, 0, 1), doux = 1 - Math.pow(1 - k, 3);
                this.force = vue.depart + (vue.arrivee - vue.depart) * doux;
                this.calculer();
                if (k < 1 && this.isConnected) { this.montee = requestAnimationFrame(pas); }
            };
            this.montee = requestAnimationFrame(pas);
        }

        /** Le regard se pose sur la fenêtre, au milieu de l’image visible (à droite de la liste sur ordinateur). */
        placerRegard() {
            const e = this.etat;
            e.x = e.cx = this.l < 700 ? 0.5 : 0.64; e.y = e.cy = this.maladie === 'decollement' ? 0.55 : 0.47; e.tx = e.ty = 0;
        }

        decor() {
            outils.liberer(this.source);
            this.source = outils.toile(this.l, this.h, this.d);
            /* même cadrage que object-fit: cover ; dessin de l’image entière, décalée (avec srcset, un rectangle source changerait d’unité) */
            const x = this.source.getContext('2d', { willReadFrequently: true }), i = this.image, W = this.source.width, H = this.source.height;
            const e = Math.max(W / i.naturalWidth, H / i.naturalHeight), w = i.naturalWidth * e, h = i.naturalHeight * e;
            x.imageSmoothingQuality = 'high';
            x.drawImage(i, borne(W * (this.l < 700 ? 0.5 : 0.64) - w * 0.635, W - w, 0), (H - h) / 2, w, h);
            this.points = x.getImageData(0, 0, this.source.width, this.source.height);
        }

        calculer() {
            if (!this.source) { return; }
            if (this.maladie !== 'normale' && this.maladie !== 'cataracte') { super.calculer(); return; }
            if (this.f && this.f.floue !== this.trouble) { outils.liberer(this.f.floue); }
            if (this.f) { outils.liberer(this.f.voile, this.f.sang); }
            this.f = {};
            if (this.maladie === 'cataracte') {
                if (!this.trouble || this.trouble.width !== this.source.width || this.trouble.height !== this.source.height) { this.trouble = outils.flouter(this.source, 5 * this.d); }
                this.f.opacite = this.force / 100;
            }
            this.peindre();
        }

        peindre() {
            super.peindre();
            const { x, l, h, f } = this;
            if (!x || !f || !f.opacite) { return; }
            const k = f.opacite, gx = l * (l < 700 ? 0.48 : 0.63), gy = h * 0.32;
            x.save();
            x.globalAlpha = k * 0.86; x.drawImage(this.trouble, 0, 0, l, h);
            x.globalAlpha = 1; x.globalCompositeOperation = 'multiply'; x.fillStyle = `rgba(224, 178, 92, ${0.52 * k})`; x.fillRect(0, 0, l, h);
            x.globalCompositeOperation = 'source-over'; x.fillStyle = `rgba(214, 200, 166, ${0.26 * k})`; x.fillRect(0, 0, l, h);
            const g = x.createRadialGradient(gx, gy, h * 0.05, gx, gy, h * 0.85);
            g.addColorStop(0, `rgba(255, 244, 214, ${0.78 * k})`); g.addColorStop(0.4, `rgba(255, 238, 196, ${0.36 * k})`); g.addColorStop(1, 'rgba(255, 238, 196, 0)');
            x.globalCompositeOperation = 'screen'; x.fillStyle = g; x.fillRect(0, 0, l, h);
            x.restore();
        }
    }
    customElements.define('vue-patient', VuePatient);
}
