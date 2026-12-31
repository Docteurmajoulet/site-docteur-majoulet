/* nav.js — docteurmajoulet.com — TECH61-2026-09-21 (v14)
   v14 : garder le rendez-vous accessible lorsque le bouton du hero passe derrière l’en-tête.
   v13 : décaler les ancres selon la hauteur réelle de l’en-tête, notamment avec texte agrandi.
   v12 : maintenir le défilement clavier des tableaux après un agrandissement du texte ou le chargement d’une police.
   v11 : après dix secondes sans réponse de la carte, signaler l’attente et laisser son lien externe disponible.
   v10 : tiroir ancré à la fenêtre, hauteur réelle à fort zoom et avec transparence réduite ;
   position mise à jour lorsque le bandeau change de hauteur ou que la page défile.
   v9 : état des sous-menus centralisé (délais de fermeture annulés à chaque bascule),
   focus clavier préservé au survol, au changement de format et au retour de Doctolib.
   Relecture du 14/09 (tour 14, lot AD) : (1) à la souris, quitter le panneau le referme
   même après un clic sur le bouton (un clic focalise le bouton dans Chrome et Firefox :
   le panneau restait ouvert jusqu'au clic suivant) — seul un focus clavier (:focus-visible)
   le garde ouvert ; (2) au changement de format, le focus à replacer est mémorisé au fil des
   focusin : le navigateur peut avoir déjà retiré le focus du menu masqué quand la bascule
   est détectée (activeElement = body → le focus était perdu une fois sur quatre).
   v8 : bascule bureau/mobile par matchMedia en em (suit la police système agrandie).
   v7 : état « Chargement de la carte… » pendant le chargement de l'iframe Google ;
   .table-scroll focalisable seulement quand le tableau déborde réellement.
   v6 : façade Google Maps de la home — l'iframe (adresse IP transmise à Google) n'est
   créée qu'au clic sur « Afficher la carte » (RGPD : consentement par l'action).
   v5 : plus de révélation des sections .fade-in (animation retirée : le filet
   CSS du lot CSP-2026-08-25 rendait tout visible à 2,5 s de toute façon, et
   moins de mouvement pour une audience de 55-85 ans) ; le reste est la v4
   (HARDEN3-2026-08-25).
   v4 : survol du méga-menu par événements pointer (souris/stylet seulement) et
   le clic qui suit une ouverture par survol ne referme plus le panneau
   (souris : survoler puis cliquer le libellé refermait le menu ; tactile
   ≥ 1025 px : un tap émettait mouseenter puis click puis mouseleave → panneau
   ouvert, refermé, jamais visible — critique n°5). Au toucher, seul le clic
   agit (bascule) ; à la souris, drapeau hoverOpened consommé par le 1er clic.
   CSP-2026-08-25 : Content-Security-Policy sans 'unsafe-inline' — ce fichier
   est le seul JavaScript du site avec le script inline html.js (haché).
   Méga-menu desktop (disclosure : bouton + aria-expanded + aria-controls),
   tiroir mobile (toggle + overlay + Échap + clic lien + resize),
   gestion du focus du tiroir (focus initial, boucle Tab, page inerte),
   dimensionnement du tiroir d'après l'en-tête réel (topbar sur 2 lignes),
   barre RDV fixe masquée tant que le bouton RDV du hero est visible. */
(function () {
    'use strict';
    var body = document.body;
    var desktopMedia = window.matchMedia('(min-width: 64.0625em)');
    var wasDesktop = desktopMedia.matches;
    var menus = Array.prototype.map.call(document.querySelectorAll('.nav-item[data-megamenu]'), function (item) {
        return { item: item, trigger: item.querySelector('.nav-link'), closeTimer: null, hoverOpened: false };
    });
    var toggle = document.querySelector('.mobile-toggle');
    var overlay = document.querySelector('.menu-overlay');
    var nav = document.querySelector('nav.main-nav');
    var header = document.querySelector('header.site-header');
    var heroCta = document.querySelector('.hero-buttons .btn-primary');
    var stickyRdv = document.querySelector('.sticky-rdv');
    var heroObserver = null;
    var heroMargin = '';
    var FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

    function isDesktop() { return desktopMedia.matches; } // Même seuil en em que main.css.
    /* TECH14AD-2026-09-14 : focus clavier dans l'entrée (Tab, Entrée) — un clic de souris focalise aussi le bouton
       (Chrome, Firefox) mais sans :focus-visible ; navigateur sans :focus-visible → on garde le panneau (prudence). */
    function keyboardFocusInside(item) {
        var a = document.activeElement;
        if (!a || !item.contains(a)) { return false; }
        try { return a.matches(':focus-visible'); } catch (err) { return true; }
    }
    function cancelClose(menu) {
        clearTimeout(menu.closeTimer);
        menu.closeTimer = null;
    }
    function setOpen(menu, open) {
        cancelClose(menu);
        menu.hoverOpened = false;
        menu.item.classList.toggle('is-open', open);
        if (menu.trigger) { menu.trigger.setAttribute('aria-expanded', open ? 'true' : 'false'); }
    }
    function closeAll(except) {
        menus.forEach(function (menu) { if (menu !== except) { setOpen(menu, false); } });
    }
    function anyOpen() { return menus.some(function (menu) { return menu.item.classList.contains('is-open'); }); }

    menus.forEach(function (menu) {
        var item = menu.item;
        var trigger = menu.trigger;
        if (!trigger) { return; }
        function hoverPointer(e) { return e.pointerType === 'mouse' || e.pointerType === 'pen'; }
        /* Survol : événements pointer, souris/stylet seulement — un tap émet aussi mouseenter puis mouseleave
           (synthétiques), ce qui ouvrait puis refermait le panneau dans la même frame. Au toucher, seul le clic agit. */
        item.addEventListener('pointerenter', function (e) {
            if (!hoverPointer(e)) { return; }
            cancelClose(menu);
            if (isDesktop() && !item.classList.contains('is-open')) {
                closeAll(menu); setOpen(menu, true); menu.hoverOpened = true;
            }
        });
        item.addEventListener('pointerleave', function (e) {
            if (!hoverPointer(e)) { return; }
            menu.hoverOpened = false;
            cancelClose(menu);
            if (isDesktop()) {
                menu.closeTimer = setTimeout(function () {
                    // Le pointeur peut sortir alors que le patient parcourt encore les liens au clavier.
                    if (isDesktop() && !keyboardFocusInside(item)) { setOpen(menu, false); }
                }, 150);
            }
        });
        item.addEventListener('focusin', function () { cancelClose(menu); });
        trigger.addEventListener('click', function (e) {
            e.preventDefault();
            cancelClose(menu);
            if (item.classList.contains('is-open') && menu.hoverOpened) {
                /* Le panneau vient d'être ouvert par le survol : ce clic le confirme au lieu de le refermer ;
                   le clic suivant le ferme. */
                menu.hoverOpened = false;
                return;
            }
            var willOpen = !item.classList.contains('is-open');
            closeAll(menu);
            setOpen(menu, willOpen);
        });
        /* Échap sur un panneau desktop : ferme le panneau et rend le focus au bouton.
           Dans le tiroir mobile, Échap ferme tout le tiroir (gestionnaire global). */
        item.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && isDesktop() && item.classList.contains('is-open')) {
                e.stopPropagation();
                setOpen(menu, false);
                trigger.focus();
            }
        });
        /* Tab-out : le panneau se ferme quand le focus quitte l'entrée (desktop) */
        item.addEventListener('focusout', function (e) {
            if (!isDesktop()) { return; }
            var next = e.relatedTarget;
            if (next && item.contains(next)) { return; }
            setOpen(menu, false);
        });
    });

    /* Clic hors du menu (desktop) */
    document.addEventListener('click', function (e) {
        if (!isDesktop()) { return; }
        menus.forEach(function (menu) { if (!menu.item.contains(e.target)) { setOpen(menu, false); } });
    });

    /* ---------- Tiroir mobile ---------- */
    function inertTargets() {
        return Array.prototype.slice.call(document.querySelectorAll('main, footer, .sticky-rdv, .topbar'));
    }
    function sizeDrawer() {
        if (!nav || !header || !body.classList.contains('menu-open')) { return; }
        /* TECH32-2026-09-20 : le tiroir ouvert est ancré à la fenêtre, y compris lorsque
           le patient réduit la transparence. Il occupe seulement l’espace sous l’en-tête,
           sans hauteur minimale qui dépasserait de la fenêtre à fort zoom. */
        var r = header.getBoundingClientRect();
        var top = Math.max(0, Math.min(window.innerHeight, r.bottom));
        nav.style.top = top + 'px';
        nav.style.height = Math.max(0, window.innerHeight - top) + 'px';
    }
    function drawerFocusables() {
        var list = nav ? Array.prototype.slice.call(nav.querySelectorAll(FOCUSABLE)) : [];
        list = list.filter(function (el) {
            return el.getClientRects().length > 0 && window.getComputedStyle(el).visibility === 'visible';
        });
        if (toggle) { list.push(toggle); }
        return list;
    }
    function openMenu() {
        if (isDesktop()) { return; }
        if (header) {
            var headerRect = header.getBoundingClientRect();
            // À fort agrandissement, le bandeau peut occuper toute la place au-dessus
            // du menu. Le faire défiler avant de verrouiller la page libère le tiroir.
            if (headerRect.top > 0 && headerRect.bottom > window.innerHeight - 96) {
                window.scrollBy({ top: headerRect.top, behavior: 'instant' });
            }
        }
        body.classList.add('menu-open');
        if (toggle) { toggle.setAttribute('aria-expanded', 'true'); toggle.setAttribute('aria-label', 'Fermer le menu'); }
        inertTargets().forEach(function (el) { el.setAttribute('inert', ''); });
        sizeDrawer();
        var first = drawerFocusables()[0];
        if (first) { first.focus({ preventScroll: true }); }
    }
    function closeMenu(restoreFocus) {
        body.classList.remove('menu-open');
        if (toggle) { toggle.setAttribute('aria-expanded', 'false'); toggle.setAttribute('aria-label', 'Ouvrir le menu'); }
        inertTargets().forEach(function (el) { el.removeAttribute('inert'); });
        if (nav) { nav.style.top = ''; nav.style.height = ''; }
        closeAll(null);
        if (restoreFocus && toggle) { toggle.focus(); }
    }
    if (toggle) {
        toggle.addEventListener('click', function () {
            if (body.classList.contains('menu-open')) { closeMenu(true); } else { openMenu(); }
        });
    }
    if (overlay) { overlay.addEventListener('click', function () { closeMenu(true); }); }

    /* Boucle de focus dans le tiroir : Tab après le dernier élément → premier ; Maj+Tab avant le premier → bouton menu */
    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Tab' || !body.classList.contains('menu-open') || isDesktop()) { return; }
        var list = drawerFocusables();
        if (!list.length) { return; }
        var first = list[0], last = list[list.length - 1];
        var active = document.activeElement;
        var inside = list.indexOf(active) !== -1;
        if (!inside) { e.preventDefault(); first.focus(); return; }
        if (e.shiftKey && active === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && active === last) { e.preventDefault(); first.focus(); }
    });

    /* Échap global : tiroir (mobile, un seul appui) ou panneau ouvert au survol (desktop) */
    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Escape') { return; }
        if (body.classList.contains('menu-open')) {
            closeMenu(true);
        } else if (anyOpen()) {
            closeAll(null);
        }
    });

    Array.prototype.forEach.call(document.querySelectorAll('nav.main-nav a'), function (link) {
        link.addEventListener('click', function () {
            // Un lien vers un nouvel onglet doit laisser le focus sur un contrôle encore visible au retour.
            if (body.classList.contains('menu-open')) { closeMenu(true); }
        });
    });
    /* TECH14AD-2026-09-14 : dernier élément du menu focalisé — au changement de format, le navigateur peut avoir déjà
       retiré le focus du menu devenu masqué avant que la bascule ne soit détectée (activeElement = body). Oublié dès
       qu'un élément hors du menu reçoit le focus ou que le focus quitte un élément encore affiché (clic ailleurs). */
    var navFocus = null;
    function inMenu(el) { return !!el && (el === toggle || (nav && nav.contains(el))); }
    document.addEventListener('focusin', function (e) { navFocus = inMenu(e.target) ? e.target : null; });
    document.addEventListener('focusout', function (e) {
        if (e.relatedTarget) { return; }                                   // focusin qui suit décidera
        if (e.target === navFocus && e.target.getClientRects().length > 0) { navFocus = null; }   // vrai retrait du focus
    });
    function updateLayout() {
        if (header) {
            // Même marge de lecture de 19 px, y compris si le nom occupe plusieurs lignes.
            document.documentElement.style.setProperty('--header-scroll-space', Math.ceil(header.getBoundingClientRect().height) + 19 + 'px');
        }
        observeHeroCta();
        var desktop = isDesktop();
        if (desktop !== wasDesktop) {
            var active = document.activeElement;
            var moveFocus = body.classList.contains('menu-open') || inMenu(active) || navFocus !== null;
            wasDesktop = desktop;
            navFocus = null;
            closeMenu(false);
            if (moveFocus) {
                var target = desktop && nav ? nav.querySelector('.nav-list .nav-link') : toggle;
                if (target) { target.focus(); }
            }
        } else { sizeDrawer(); }
    }
    // La police système peut franchir le seuil CSS sans événement resize.
    if (desktopMedia.addEventListener) { desktopMedia.addEventListener('change', updateLayout); }
    else { desktopMedia.addListener(updateLayout); }
    window.addEventListener('resize', updateLayout);
    updateLayout();
    // Le focus peut faire défiler la page jusqu’à l’en-tête pendant l’ouverture.
    window.addEventListener('scroll', sizeDrawer, { passive: true });
    // Suit aussi l’en-tête et l’apparition du bouton mobile : certains changements de police
    // modifient le format CSS sans émettre change ni resize, et sans changer la hauteur de l’en-tête.
    if (header && 'ResizeObserver' in window) {
        var layoutObserver = new ResizeObserver(updateLayout);
        layoutObserver.observe(header);
        // Une police agrandie peut déplacer l’en-tête sans modifier sa propre hauteur.
        var topbar = document.querySelector('.topbar');
        if (topbar) { layoutObserver.observe(topbar); }
        if (toggle) { layoutObserver.observe(toggle); }
        if (stickyRdv) { layoutObserver.observe(stickyRdv); }
    }

    /* ---------- TECH4D-2026-09-06 : façade Google Maps (home) — l'iframe n'existe qu'après le clic ---------- */
    var mapFacade = document.getElementById('map-facade');
    var mapBtn = mapFacade ? mapFacade.querySelector('.map-facade-btn') : null;
    if (mapBtn) {
        mapBtn.addEventListener('click', function () {
            var f = document.createElement('iframe');
            f.src = mapBtn.getAttribute('data-map-src');
            f.title = mapBtn.getAttribute('data-map-title') || 'Carte Google Maps';
            f.setAttribute('allowfullscreen', '');
            f.setAttribute('referrerpolicy', 'no-referrer-when-downgrade');
            f.setAttribute('tabindex', '-1');
            /* même hauteur que la façade (CSSOM, autorisé par la CSP) : aucun décalage au remplacement */
            f.style.minHeight = mapFacade.getBoundingClientRect().height + 'px';
            /* TECH5F-2026-09-06 : « Chargement de la carte… » tant que Google n'a pas répondu */
            var mapWrap = mapFacade.parentNode;
            var mapStatus = document.getElementById('map-status');
            mapWrap.classList.add('map-loading');
            // Une iframe bloquée ne déclenche pas toujours load ou error (Firefox, WebKit).
            // Le délai informe sans interrompre une carte qui pourrait encore finir de charger.
            var loadingTimer = setTimeout(function () {
                mapWrap.classList.remove('map-loading');
                if (mapStatus) {
                    mapStatus.textContent = 'La carte tarde à s’afficher.';
                    mapStatus.appendChild(document.createElement('br'));
                }
            }, 10000);
            f.addEventListener('load', function () {
                clearTimeout(loadingTimer);
                mapWrap.classList.remove('map-loading');
                if (mapStatus) { mapStatus.textContent = ''; }
            });
            mapWrap.replaceChild(f, mapFacade);
            f.focus();
        });
    }

    /* ---------- TECH5F-2026-09-06 : .table-scroll — focalisable et « défilement horizontal possible » seulement si le tableau déborde ---------- */
    var scrollers = Array.prototype.slice.call(document.querySelectorAll('.table-scroll'));
    function fitTables() {
        scrollers.forEach(function (ts) {
            if (ts.scrollWidth > ts.clientWidth + 1) {
                ts.setAttribute('tabindex', '0');
                ts.setAttribute('aria-label', 'Tableau (défilement horizontal possible)');
            } else {
                ts.removeAttribute('tabindex');
                ts.setAttribute('aria-label', 'Tableau');
            }
        });
    }
    if (scrollers.length) {
        fitTables();
        window.addEventListener('resize', fitTables);
        // Le texte peut grandir sans redimensionnement de la fenêtre. Le tableau et son
        // conteneur sont suivis séparément : l'un peut déborder sans élargir l'autre.
        if ('ResizeObserver' in window) {
            var tableObserver = new ResizeObserver(fitTables);
            scrollers.forEach(function (ts) {
                tableObserver.observe(ts);
                var table = ts.querySelector('table');
                if (table) { tableObserver.observe(table); }
            });
        }
    }

    /* ---------- TECH69M-2026-10-26 : /urgences, cabinet ouvert ou fermé à l’heure de Paris (CLAUDE.md §6, piste 5) ----------
       Horaires du cabinet : du lundi au jeudi 9 h-20 h ; vendredi et samedi 9 h-18 h ; fermé le dimanche (rappel du Dr Majoulet, 29/10).
       Le bouton d’appel reçoit un badge « Ouvert » ou « Fermé » et change d’apparence (plein ou contour) ; la consigne
       écrite sous le bouton (appeler, puis les urgences en l’absence de réponse) ne change pas.
       TECH69AI-2026-10-29 : cabinet fermé les jours fériés légaux (Code du travail, art. L3133-1), sauf le lundi de Pentecôte,
       où il est ouvert (Dr Majoulet, 29/10) ; Pâques par l’algorithme de Meeus, d’où le lundi de Pâques (+ 1 j) et l’Ascension (+ 39 j).
       hour12: false plutôt que hourCycle (inconnu avant Safari 13 : l’heure revenait sur 12 h) ; « 24 » ramené à 0 par % 24.
       Sans JavaScript ou sans Intl, le badge reste masqué (attribut hidden) et le bouton garde son apparence pleine. */
    var jourFerie = function (annee, mois, jour) {
        var a = annee % 19, b = Math.floor(annee / 100), c = annee % 100, d = Math.floor(b / 4), e = b % 4;
        var f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
        var i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
        var paques = Date.UTC(annee, Math.floor((h + l - 7 * m + 114) / 31) - 1, ((h + l - 7 * m + 114) % 31) + 1);
        var feries = ['1-1', '5-1', '5-8', '7-14', '8-15', '11-1', '11-11', '12-25'];
        [1, 39].forEach(function (n) {
            var x = new Date(paques + n * 86400000);
            feries.push((x.getUTCMonth() + 1) + '-' + x.getUTCDate());
        });
        return feries.indexOf(mois + '-' + jour) !== -1;
    };
    /* ---------- TECH70D-2026-12-26 : jours où le cabinet ferme à une autre heure que d’habitude ----------
       Jeudi 31 décembre 2026 : 18 h au lieu de 20 h (Dr Majoulet, 26/12). « fin: 0 » vaudrait une fermeture toute la journée. La ligne
       s’affiche avec les horaires (accueil, /contact, page de Boulogne, menu du téléphone) sept jours avant, puis disparaît le
       lendemain : rien à retirer des pages. */
    var HORAIRES_PARTICULIERS = [{ annee: 2026, mois: 12, jour: 31, fin: 18, nom: 'jeudi 31 décembre' }];
    var horaireParticulier = function (annee, mois, jour) {
        return HORAIRES_PARTICULIERS.filter(function (x) { return x.annee === annee && x.mois === mois && x.jour === jour; })[0] || null;
    };
    var etatCabinetParis = function () {
        if (!window.Intl || !Intl.DateTimeFormat) { return null; }
        try {
            var heureParis = {};
            new Intl.DateTimeFormat('en-US', { timeZone: 'Europe/Paris', weekday: 'short', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric', hour12: false })
                .formatToParts(new Date()).forEach(function (p) { heureParis[p.type] = p.value; });
            var fin = { Mon: 20, Tue: 20, Wed: 20, Thu: 20, Fri: 18, Sat: 18 }[heureParis.weekday];
            var annee = parseInt(heureParis.year, 10), mois = parseInt(heureParis.month, 10), jour = parseInt(heureParis.day, 10);
            if (jourFerie(annee, mois, jour)) { fin = 0; }
            var particulier = horaireParticulier(annee, mois, jour);
            if (particulier) { fin = particulier.fin; }
            var h = parseInt(heureParis.hour, 10) % 24;
            return { ouvert: Boolean(fin && h >= 9 && h < fin), fin: fin || 0, date: Date.UTC(annee, mois - 1, jour), minute: parseInt(heureParis.minute, 10) || 0, seconde: parseInt(heureParis.second, 10) || 0 };
        } catch (e) { return null; /* fuseau inconnu */ }
    };
    /* ---------- TECH69AH-2026-10-29 : barre fixe selon l’heure de Paris (demande du Dr Majoulet, 29/10) ----------
       Cabinet ouvert : « Appeler le cabinet » passe en bouton principal, le rendez-vous en ligne en second.
       Cabinet fermé : le bouton d’appel disparaît, seul reste le rendez-vous en ligne (décision du Dr Majoulet, 29/10).
       Sans JavaScript ou sans Intl : la barre d’origine (rendez-vous en ligne en principal, appel à côté).
       Recalculé au retour sur l’onglet et toutes les 5 minutes ; jours fériés fermés (TECH69AI).
       TECH69AP-2026-11-21 : le numéro du cabinet ne s’affiche qu’aux heures d’ouverture, sur toutes les pages (demande du
       Dr Majoulet, 21/11). body.cabinet-ouvert ou body.cabinet-ferme est posée partout. Cabinet fermé : main.css masque à
       l’écran les liens tel: du cabinet et les éléments [data-tel-cabinet] (le numéro avec la ponctuation qui l’entoure) ;
       les éléments [data-si-ferme], masqués par l’attribut hidden dans le HTML, apparaissent. Dans les encadrés d’alerte que la
       page désigne — data-ferme="urgences" : un signe à examiner le jour même —, les urgences ophtalmologiques 24h/24 de Paris
       puis le 15 s’ajoutent en fin d’encadré ; data-ferme="rothschild" (OACR) : la seule Fondation Rothschild, sans le 15 ;
       les encadrés « sous 24-48 h » ne reçoivent rien. La barre fixe de ces fiches reçoit « Urgences 24h/24 » (pas celle de
       l’accueil). Sur /urgences, le bloc écrit dans la page
       ([data-urgences-ferme], TECH69AM) joue ce rôle. Sans JavaScript ou sans Intl : le numéro reste affiché, à côté des
       horaires. Les numéros des hôpitaux sont ceux de /urgences-ophtalmologiques (check_static compare les deux). */
    var CABINET_FERME = 'Cabinet actuellement fermé';
    var URGENCES_PARIS = [
        ['Quinze-Vingts (Paris 12', '+33140021680', '01 40 02 16 80', 'des Quinze-Vingts'],
        ['Fondation Rothschild (Paris 19', '+33148036884', '01 48 03 68 84', 'de la Fondation Rothschild'],
        ['Hôpital Cochin (Paris 14', '+33158412300', '01 58 41 23 00', 'de l’Hôpital Cochin']
    ];
    var ADRESSE_URGENCES = '/urgences-ophtalmologiques#ou-consulter-en-urgence-en-ile-de-france';
    var lienTel = function (numero, texte, nom) {
        var a = document.createElement('a');
        a.href = 'tel:' + numero;
        a.textContent = texte;
        /* un lien fait de seuls chiffres ne dit pas qui l’on appelle (WCAG 2.4.9) ; le libellé lu contient le texte affiché */
        if (nom) { a.setAttribute('aria-label', 'Appeler ' + nom + ', ' + texte.replace(/\u00a0/g, ' ')); }
        return a;
    };
    var consigneQuinze = function () {
        var p = document.createElement('p');
        p.className = 'urgences-ferme-15';
        p.appendChild(document.createTextNode('Si vous ne pouvez pas vous déplacer : appelez le '));
        p.appendChild(lienTel('15', '15', 'le 15 (SAMU)'));
        p.appendChild(document.createTextNode('.'));
        return p;
    };
    var blocUrgencesFerme = function (mode) {
        var rothschild = mode === 'rothschild';
        var bloc = document.createElement('div');
        bloc.className = 'urgences-ferme';
        bloc.setAttribute('data-nosnippet', '');   /* TECH69BA : posé à la création, avant l’insertion dans la page */
        var titre = document.createElement('p');
        var fort = document.createElement('strong');
        fort.textContent = CABINET_FERME + '.';
        titre.appendChild(fort);
        titre.appendChild(document.createTextNode(rothschild ? ' Urgences ophtalmologiques 24h/24 :' : ' Urgences ophtalmologiques 24h/24 à Paris :'));
        bloc.appendChild(titre);
        var liste = document.createElement('ul');
        liste.className = 'maintenant-tels';
        URGENCES_PARIS.forEach(function (u) {
            if (rothschild && u[1] !== '+33148036884') { return; }
            var li = document.createElement('li');
            var nom = document.createElement('span');
            var exposant = document.createElement('sup');
            exposant.textContent = 'e';
            nom.appendChild(document.createTextNode(u[0]));
            nom.appendChild(exposant);
            nom.appendChild(document.createTextNode(')'));
            li.appendChild(nom);
            li.appendChild(document.createTextNode(' '));
            li.appendChild(lienTel(u[1], u[2], 'les urgences ' + u[3]));
            liste.appendChild(li);
        });
        bloc.appendChild(liste);
        if (!rothschild) { bloc.appendChild(consigneQuinze()); }
        return bloc;
    };
    /* TECH69BA-2026-12-12 : « Cabinet actuellement fermé » n’est plus écrit dans les pages. Google l’affichait sous l’accueil, dans les
       résultats, à toute heure. Le texte est posé ici, dans des éléments vides qui portent data-nosnippet dès le HTML (Google demande de
       ne pas ajouter cet attribut après coup à un élément existant). */
    var MENTIONS_FERME = {
        bandeau: CABINET_FERME + ' · ',
        menu: CABINET_FERME + '. Ouvert',
        accueil: CABINET_FERME + '. Téléphone\u00a0: aux heures d’ouverture.',
        urgences: CABINET_FERME + '.'
    };
    Array.prototype.forEach.call(document.querySelectorAll('[data-mention-ferme]'), function (el) { el.textContent = MENTIONS_FERME[el.getAttribute('data-mention-ferme')] || ''; });
    /* TECH70D : la ligne de l’horaire particulier, recalculée avec le reste (une page peut rester ouverte plusieurs jours) */
    var lignesParticulieres = [];
    var afficherParticulier = function (etat) {
        lignesParticulieres.forEach(function (el) { if (el.parentNode) { el.parentNode.removeChild(el); } });
        lignesParticulieres = [];
        if (!etat) { return; }
        HORAIRES_PARTICULIERS.forEach(function (x) {
            var avant = (Date.UTC(x.annee, x.mois - 1, x.jour) - etat.date) / 86400000;
            if (avant < 0 || avant > 7) { return; }
            var poser = function (parent, el, suivant) { parent.insertBefore(el, suivant || null); lignesParticulieres.push(el); };
            var creer = function (balise, texte) { var el = document.createElement(balise); el.textContent = texte; return el; };
            var nom = x.nom.charAt(0).toUpperCase() + x.nom.slice(1);
            var heures = x.fin ? '9\u00a0h – ' + x.fin + '\u00a0h' : 'fermé';
            Array.prototype.forEach.call(document.querySelectorAll('.cv12-hours'), function (liste) {
                var li = document.createElement('li');
                li.setAttribute('data-horaire-particulier', '');
                li.appendChild(creer('span', nom));
                var h = creer('span', heures);
                h.className = 'cv12-h';
                li.appendChild(h);
                poser(liste, li, liste.lastElementChild);
            });
            Array.prototype.forEach.call(document.querySelectorAll('[data-place-horaire]'), function (place) {
                var el = creer('span', nom + '\u00a0: ' + heures);
                el.setAttribute('data-horaire-particulier', '');
                el.insertBefore(document.createElement('br'), el.firstChild);
                poser(place, el);
            });
            Array.prototype.forEach.call(document.querySelectorAll('.drawer-horaires'), function (p) {
                var el = creer('span', ' · ' + x.nom + ' ' + (x.fin ? '9\u00a0h-' + x.fin + '\u00a0h' : 'fermé'));
                el.setAttribute('data-horaire-particulier', '');
                poser(p, el);
            });
        });
    };
    var etatCabinet = document.querySelector('[data-etat-cabinet]');
    var urgencesFerme = document.querySelector('[data-urgences-ferme]');
    var lblTel = stickyRdv ? stickyRdv.querySelector('.sticky-tel .lbl') : null;
    var lienRdv = stickyRdv ? stickyRdv.querySelector('.sticky-doctolib') : null;
    var texteRdv = lienRdv && lienRdv.firstChild && lienRdv.firstChild.nodeType === 3 ? lienRdv.firstChild : null;
    var libellesOrigine = { tel: lblTel ? lblTel.textContent : '', rdv: texteRdv ? texteRdv.nodeValue : '' };
    var encadresAppel = Array.prototype.slice.call(document.querySelectorAll('.alert-urgence[data-ferme]'));
    var blocsFerme = [];
    var stickyUrgences = null;
    var fermeInstalle = false;
    var prochaineHeure = null;
    var appliquerHoraires = function () {
        var etat = etatCabinetParis();
        var ouvert = Boolean(etat && etat.ouvert);
        var ferme = Boolean(etat) && !ouvert;
        body.classList.toggle('cabinet-ouvert', ouvert);
        body.classList.toggle('cabinet-ferme', ferme);
        afficherParticulier(etat);
        if (lienRdv) {
            if (lblTel) { lblTel.textContent = ouvert ? 'Appeler le cabinet' : libellesOrigine.tel; }
            if (texteRdv) { texteRdv.nodeValue = ouvert ? 'Rendez-vous' : libellesOrigine.rdv; }
        }
        Array.prototype.forEach.call(document.querySelectorAll('[data-si-ferme]'), function (el) { el.hidden = !ferme; });
        /* /urgences (TECH69M, TECH69AM) : badge « Ouvert » sur le bouton d’appel ; cabinet fermé, les urgences 24h/24 à sa place */
        if (etatCabinet && etat) {
            var boutonCabinet = etatCabinet.closest('.btn-etat-cabinet');
            etatCabinet.textContent = ouvert ? 'Ouvert' : 'Fermé';
            if (boutonCabinet) {
                boutonCabinet.classList.toggle('est-ouvert', ouvert);
                boutonCabinet.classList.toggle('est-ferme', !ouvert);
            }
            etatCabinet.hidden = false;
        }
        if (urgencesFerme && etat) {
            urgencesFerme.hidden = ouvert;
            var consigne = document.querySelector('.etat-consigne');
            if (consigne) { consigne.hidden = !ouvert; }   /* « En l’absence de réponse… » : sans objet cabinet fermé */
        }
        /* Encadrés d’alerte des autres pages : le bloc n’est créé qu’à la première fermeture constatée */
        if (ferme && !fermeInstalle) {
            fermeInstalle = true;
            /* La page liste déjà les trois urgences sous l’encadré, avec leurs adresses (404, /decollement-retine) : on ne les répète pas,
               seule la consigne du 15 s’ajoute à cette liste, et « Urgences 24h/24 » y mène. */
            var listeEcrite = document.querySelector('.hors-horaires');
            encadresAppel.forEach(function (encadre, i) {
                if (encadre.querySelector('[data-urgences-ferme]')) { return; }
                var actions = encadre.querySelector('.alert-actions');
                var bloc;
                if (listeEcrite) {
                    if (!listeEcrite.id) { listeEcrite.id = 'urgences-ferme-liste'; }
                    if (!listeEcrite.querySelector('.urgences-ferme')) {
                        bloc = consigneQuinze();
                        bloc.classList.add('urgences-ferme');
                        listeEcrite.appendChild(bloc);
                        blocsFerme.push(bloc);
                    }
                    bloc = listeEcrite;
                } else {
                bloc = blocUrgencesFerme(encadre.getAttribute('data-ferme'));
                bloc.id = 'urgences-ferme-' + (i + 1);
                /* En fin d’encadré, avant la ligne des horaires : sur téléphone, sous le premier écran, donc sans décaler ce qui est déjà lu */
                var horaires = encadre.querySelector('.alert-horaires');
                var avant = null;
                if (horaires && horaires.parentNode === encadre) {
                    avant = horaires.previousElementSibling && horaires.previousElementSibling.tagName === 'BR' ? horaires.previousElementSibling : horaires;
                } else if (actions && actions.parentNode === encadre && !encadre.classList.contains('alert-urgence--niveaux')) {
                    avant = actions;
                }
                encadre.insertBefore(bloc, avant);
                blocsFerme.push(bloc);
                }
                /* Encadré à deux niveaux : « Appeler le cabinet » est seul en tête (TECH69AO) ; « Urgences 24h/24 » prend sa place, au même
                   endroit et à la même taille, et mène à la liste. Rien ne bouge à l’écran au moment de la bascule. */
                if (actions && actions.children.length === 1 && actions.querySelector('a[href="tel:+33184191166"]')) {
                    var versListe = document.createElement('a');
                    versListe.className = 'btn-alert-tel';
                    versListe.href = '#' + bloc.id;
                    versListe.textContent = 'Urgences 24h/24';
                    versListe.setAttribute('data-si-ferme', '');
                    actions.appendChild(versListe);
                }
            });
            /* La barre de l’accueil garde le seul rendez-vous en ligne (décision du 29/10) : « Urgences 24h/24 » ne s’ajoute que sur les fiches */
            if (lienRdv && encadresAppel.length && !body.classList.contains('page-index')) {
                stickyUrgences = document.createElement('a');
                stickyUrgences.className = 'sticky-urgences';
                stickyUrgences.href = ADRESSE_URGENCES;
                stickyUrgences.textContent = 'Urgences 24h/24';
                stickyRdv.insertBefore(stickyUrgences, lienRdv);
            }
        }
        blocsFerme.forEach(function (bloc) { bloc.hidden = !ferme; });
        if (stickyUrgences) { stickyUrgences.hidden = !ferme; }
        Array.prototype.forEach.call(document.querySelectorAll('[data-si-ferme]'), function (el) { el.hidden = !ferme; });
        /* Le focus ne reste pas sur un lien que la bascule vient de masquer */
        var actif = document.activeElement;
        if (actif && actif !== body && actif.getClientRects && !actif.getClientRects().length && typeof actif.blur === 'function') { actif.blur(); }
        /* L’état ne change qu’à l’heure juste (9 h, 18 h, 20 h, minuit) : on y revient à la seconde près, sans attendre les 5 minutes */
        window.clearTimeout(prochaineHeure);
        if (etat) { prochaineHeure = window.setTimeout(appliquerHoraires, ((59 - etat.minute) * 60 + (60 - etat.seconde)) * 1000 + 500); }
    };
    appliquerHoraires();
    window.setInterval(appliquerHoraires, 300000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) { appliquerHoraires(); } });

    /* ---------- TECH69BF-2026-12-12 : confort de lecture (audit du 12/12) ----------
       Trois tailles de texte (A, A+, A++ : 100, 115 et 130 %) et un contraste renforcé. Le choix est une suite de classes sur <html>,
       gardée dans localStorage (« confort ») et reposée par le script du <head> avant le premier affichage : pas de flash. Revenir au
       réglage d’origine efface la clé. Page revenue du cache (bfcache), préchargée ou autre onglet : le choix est relu. */
    var racineDoc = document.documentElement;
    var barresConfort = document.querySelectorAll('.confort');
    var lireConfort = function () { try { return window.localStorage.getItem('confort') || ''; } catch (e) { return null; } };
    var poserConfort = function (choix) {
        var classes = choix.split(' ');
        ['texte-2', 'texte-3', 'contraste'].forEach(function (c) { racineDoc.classList.toggle(c, classes.indexOf(c) !== -1); });
        var taille = racineDoc.classList.contains('texte-3') ? '3' : racineDoc.classList.contains('texte-2') ? '2' : '1';
        Array.prototype.forEach.call(barresConfort, function (barre) {
            Array.prototype.forEach.call(barre.querySelectorAll('[data-texte]'), function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-texte') === taille)); });
            barre.querySelector('[data-contraste]').setAttribute('aria-pressed', String(racineDoc.classList.contains('contraste')));
        });
    };
    if (barresConfort.length) {
        document.addEventListener('click', function (e) {
            var bouton = e.target.closest ? e.target.closest('.confort button') : null;
            if (!bouton || bouton.hasAttribute('data-ecouter')) { return; }   /* « Écouter la page » : ecoute.js (TECH70C) */
            var taille = bouton.getAttribute('data-texte');
            var contraste = racineDoc.classList.contains('contraste');
            if (!taille) { contraste = !contraste; taille = racineDoc.classList.contains('texte-3') ? '3' : racineDoc.classList.contains('texte-2') ? '2' : '1'; }
            var choix = [taille === '1' ? '' : 'texte-' + taille, contraste ? 'contraste' : ''].filter(Boolean).join(' ');
            /* la barre reste sous le doigt : agrandir le texte au-dessus d’elle la décalerait */
            var avant = bouton.getBoundingClientRect().top;
            poserConfort(choix);
            var decalage = bouton.getBoundingClientRect().top - avant;
            /* le choix est enregistré avant de compenser le défilement : un navigateur qui refuserait « instant » ne doit pas le perdre */
            try { if (choix) { window.localStorage.setItem('confort', choix); } else { window.localStorage.removeItem('confort'); } } catch (err) { /* stockage refusé : le choix vaut pour la page */ }
            if (nav && nav.contains(bouton)) { sizeDrawer(); nav.scrollTop += bouton.getBoundingClientRect().top - avant; }
            else { try { window.scrollBy({ top: decalage, behavior: 'instant' }); } catch (err2) { window.scrollBy(0, decalage); } }
        });
    }
    var relireConfort = function () { var choix = lireConfort(); if (choix !== null) { poserConfort(choix); } };
    relireConfort();
    window.addEventListener('pageshow', function (e) { if (e.persisted) { relireConfort(); } });
    document.addEventListener('prerenderingchange', relireConfort);
    window.addEventListener('storage', function (e) { if (e.key === 'confort' || e.key === null) { relireConfort(); } });

    /* ---------- TECH69W-2026-10-27 : frise du parcours opératoire, « Imprimer ce parcours » (CLAUDE.md §6, piste 4) ----------
       Le bouton reste masqué sans JavaScript. Au clic, html.imprimer-frise limite l’impression à la frise (main.css),
       puis la classe est retirée après l’impression. */
    var boutonsFrise = document.querySelectorAll('[data-imprimer-frise]');
    if (boutonsFrise.length && typeof window.print === 'function') {
        Array.prototype.forEach.call(boutonsFrise, function (bouton) {
            var parent = bouton.closest('.frise-imprimer');
            if (parent) { parent.hidden = false; }
            bouton.addEventListener('click', function () {
                document.documentElement.classList.add('imprimer-frise');
                window.print();
            });
        });
        window.addEventListener('afterprint', function () {
            document.documentElement.classList.remove('imprimer-frise');
        });
    }

    /* ---------- TECH69AG-2026-10-29 : questions fréquentes en volets (demande du Dr Majoulet, 29/10) ----------
       La question et la réponse restent dans le HTML : Google, les assistants, l’impression et la lecture sans
       JavaScript voient tout. Avec JavaScript, la question (h3.q) reçoit un bouton plein largeur (aria-expanded,
       aria-controls) qui ouvre ou ferme la réponse, regroupée dans div.qr-reponse ; les réponses partent fermées.
       Une ancre de l’adresse qui vise une réponse ouvre son volet. */
    var blocsQR = document.querySelectorAll('.qr-block');
    Array.prototype.forEach.call(blocsQR, function (bloc, i) {
        var question = bloc.querySelector('h3.q');
        if (!question || question.querySelector('.qr-bascule')) { return; }
        var suite = [];
        for (var n = question.nextElementSibling; n; n = n.nextElementSibling) { suite.push(n); }
        if (!suite.length) { return; }
        var reponse = document.createElement('div');
        reponse.className = 'qr-reponse';
        reponse.id = 'qr-reponse-' + (i + 1);
        suite.forEach(function (el) { reponse.appendChild(el); });
        bloc.appendChild(reponse);
        var bascule = document.createElement('button');
        bascule.type = 'button';
        bascule.className = 'qr-bascule';
        bascule.setAttribute('aria-expanded', 'false');
        bascule.setAttribute('aria-controls', reponse.id);
        // Le texte de la question dans un seul span : un exposant (1<sup>re</sup>) ne devient pas une colonne du bouton flex.
        var libelle = document.createElement('span');
        while (question.firstChild) { libelle.appendChild(question.firstChild); }
        bascule.appendChild(libelle);
        question.appendChild(bascule);
        reponse.hidden = true;
        bloc.classList.add('qr-volet');
        bascule.addEventListener('click', function () {
            var ouvert = bascule.getAttribute('aria-expanded') === 'true';
            bascule.setAttribute('aria-expanded', ouvert ? 'false' : 'true');
            reponse.hidden = ouvert;
        });
    });
    /* ---------- TECH69AS-2026-11-22 : volets du second étage des fiches (« Pour aller plus loin ») et du détail technique
       de « Ma pratique » (maquette du gabarit). Même principe que les questions fréquentes : sans JavaScript et à l’impression,
       tout reste ouvert ; avec, le titre (.volet-titre) reçoit un bouton qui ouvre ou ferme la suite, regroupée dans div.volet-contenu. */
    Array.prototype.forEach.call(document.querySelectorAll('.volet'), function (volet, i) {
        var titre = volet.querySelector('.volet-titre');
        if (!titre || titre.parentNode !== volet || titre.querySelector('.volet-bascule')) { return; }
        var suite = [];
        for (var n = titre.nextElementSibling; n; n = n.nextElementSibling) { suite.push(n); }
        if (!suite.length) { return; }
        var contenu = document.createElement('div');
        contenu.className = 'volet-contenu';
        contenu.id = 'volet-contenu-' + (i + 1);
        suite.forEach(function (el) { contenu.appendChild(el); });
        volet.appendChild(contenu);
        var bascule = document.createElement('button');
        bascule.type = 'button';
        bascule.className = 'volet-bascule';
        bascule.setAttribute('aria-expanded', 'false');
        bascule.setAttribute('aria-controls', contenu.id);
        var libelle = document.createElement('span');
        while (titre.firstChild) { libelle.appendChild(titre.firstChild); }
        bascule.appendChild(libelle);
        titre.appendChild(bascule);
        contenu.hidden = true;
        bascule.addEventListener('click', function () {
            var ouvert = bascule.getAttribute('aria-expanded') === 'true';
            bascule.setAttribute('aria-expanded', ouvert ? 'false' : 'true');
            contenu.hidden = ouvert;
        });
    });
    var ouvrirVoletCible = function () {
        if (!location.hash) { return; }
        var cible = document.getElementById(decodeURIComponent(location.hash.slice(1)));
        var volet = cible && cible.closest ? cible.closest('.qr-volet, .volet') : null;
        if (!volet) { return; }
        var b = volet.querySelector('.qr-bascule, .volet-bascule');
        var r = volet.querySelector('.qr-reponse, .volet-contenu');
        if (b && r) { b.setAttribute('aria-expanded', 'true'); r.hidden = false; }
    };
    ouvrirVoletCible();
    window.addEventListener('hashchange', ouvrirVoletCible);

    /* ---------- Barre RDV fixe : un bouton entièrement accessible dans la zone de lecture ---------- */
    function observeHeroCta() {
        if (!heroCta || !('IntersectionObserver' in window)) { return; }
        // L’observateur ne voit pas les éléments fixes qui recouvrent le bouton.
        // Réserver leurs hauteurs évite aussi de masquer/afficher la barre en boucle.
        var top = header ? Math.ceil(header.getBoundingClientRect().height) : 0;
        var bottom = stickyRdv && window.getComputedStyle(stickyRdv).display !== 'none'
            ? Math.ceil(stickyRdv.getBoundingClientRect().height) : 0;
        var margin = '-' + top + 'px 0px -' + bottom + 'px 0px';
        if (heroObserver && margin === heroMargin) { return; }
        heroMargin = margin;
        if (heroObserver) { heroObserver.disconnect(); }
        body.classList.remove('hero-cta-visible');
        heroObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (en) {
                body.classList.toggle('hero-cta-visible', en.isIntersecting && en.intersectionRatio >= 1);
            });
        }, { threshold: 1, rootMargin: margin });
        heroObserver.observe(heroCta);
    }

    /* ---------- TECH69D-2026-10-25 : barre RDV fixe repliée pendant la lecture ----------
       Elle se retire quand on fait défiler vers le bas, revient dès qu'on remonte, en haut et en fin de page,
       et au clavier (Tab). Sans animation demandée par le système, elle reste fixe. */
    if (stickyRdv) {
        var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
        var lastY = window.pageYOffset;
        var ticking = false;
        var updateFold = function () {
            ticking = false;
            var y = window.pageYOffset;
            if (reduceMotion.matches) { body.classList.remove('sticky-rdv-repli'); lastY = y; return; }
            var delta = y - lastY;
            var nearEnd = y + window.innerHeight >= document.documentElement.scrollHeight - 160;
            if (y < 240 || nearEnd || delta < -12) {
                body.classList.remove('sticky-rdv-repli');
            } else if (delta > 12 && !body.classList.contains('menu-open')) {
                body.classList.add('sticky-rdv-repli');
            }
            if (Math.abs(delta) > 12) { lastY = y; }
        };
        window.addEventListener('scroll', function () {
            if (!ticking) { ticking = true; window.requestAnimationFrame(updateFold); }
        }, { passive: true });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Tab') { body.classList.remove('sticky-rdv-repli'); lastY = window.pageYOffset; }
        });
    }

    /* ---------- TECH70J-2026-12-28, TECH70M-2026-12-29 : les vidéos sur un téléphone tenu droit ----------
       Le texte des vidéos s’affiche à l’écran : dans une vidéo horizontale réduite à la largeur d’un téléphone, il serait illisible. On lit donc la verticale.
       Les vidéos sont en début de page (demande du Dr Majoulet du 29/12) : à l’arrivée, une image horizontale peu haute laisse le texte à portée ;
       le cadre ne devient vertical qu’à la lecture. Sur iPhone, la lecture se fait en plein écran : le cadre ne change pas.
       Le choix se fait au chargement et ne change plus (tourner le téléphone n’interrompt pas la lecture). Sans JavaScript : vidéo horizontale.
       On écrit video.src, jamais video.load() : Chrome oublierait preload="none" et téléchargerait la vidéo avant la lecture.
       Vidéos placées plus bas (data-affiche) : l’image n’est demandée qu’à leur approche ; en attendant, une image vide laisse voir le fond clair. */
    var videos = document.querySelectorAll('video[data-vertical]');
    if (videos.length) {
        var telephone = window.matchMedia('(max-width: 40em) and (orientation: portrait)').matches;
        var pleinEcran = /iPhone|iPod/.test(navigator.userAgent);
        var poserAffiche = function (video) { video.poster = video.getAttribute('data-affiche'); };
        var guetAffiche = 'IntersectionObserver' in window ? new IntersectionObserver(function (entrees) {
            entrees.forEach(function (e) { if (e.isIntersecting) { poserAffiche(e.target); guetAffiche.unobserve(e.target); } });
        }, { rootMargin: '800px 0px' }) : null;
        Array.prototype.forEach.call(videos, function (video) {
            if (telephone) {
                video.src = video.getAttribute('data-vertical') + '.mp4';
                video.addEventListener('play', function () {
                    if (pleinEcran || video.height === 1920) { return; }
                    video.width = 1080;
                    video.height = 1920;
                    video.scrollIntoView({ block: 'center', behavior: 'instant' });
                });
            }
            if (video.hasAttribute('data-affiche')) {
                if (guetAffiche) { guetAffiche.observe(video); } else { poserAffiche(video); }
            }
            /* Au clavier : les commandes, en bas de la vidéo, passent au-dessus de la barre fixe */
            video.addEventListener('focus', function () {
                if (video.matches(':focus-visible')) { video.scrollIntoView({ block: 'end', behavior: 'instant' }); }
            });
        });
    }

    /* ---------- TECH70H-2026-12-27 : la lecture suivie (maquette) ----------
       Accueil : la coupe de l’œil éclaire la partie dont parle la ligne survolée, au clavier ou au milieu de l’écran.
       Fiches : le sommaire indique la partie en cours ; sur téléphone, il se replie en une barre qui reste sous l’en-tête. */
    var atlas = document.querySelector('.atlas-cadre');
    if (atlas) {
        var lignesOeil = Array.prototype.slice.call(document.querySelectorAll('.accueil-ligne[data-zone]'));
        /* Sur ordinateur, l’œil vient se placer en face de la ligne lue (demande du 28/12) ; sur téléphone, en petit, en haut à droite de son texte
           (demande du 31/12 ; main.css le passe alors en position absolue) ; entre les deux, il reste collé en haut de l’écran */
        var ligneLue = null;
        var enPetit = function () { return getComputedStyle(atlas).position === 'absolute'; };
        var placerOeil = function () {
            var ligne = (ligneLue || lignesOeil[0]).getBoundingClientRect();
            var petit = enPetit();
            var ecart = (petit ? ligne.top + 18 : ligne.top + ligne.height / 2 - atlas.offsetHeight / 2) - atlas.parentNode.getBoundingClientRect().top;
            atlas.style.transform = petit || window.matchMedia('(min-width: 64em)').matches ? 'translateY(' + Math.round(ecart) + 'px)' : '';
        };
        var eclairer = function (ligne) {
            /* En petit, il ne glisse pas par-dessus le texte : il réapparaît en fondu à sa nouvelle place */
            if (ligne !== ligneLue && atlas.animate && enPetit() && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
                atlas.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 450, easing: 'ease-out' });
            }
            ligneLue = ligne;
            atlas.setAttribute('data-zone', ligne.getAttribute('data-zone'));
            lignesOeil.forEach(function (l) { l.classList.toggle('lue', l === ligne); });
            placerOeil();
        };
        /* La ligne sous la souris, ou choisie au clavier et visible, passe avant celle du milieu de l’écran */
        var ligneTenue = function () {
            var survol = window.matchMedia('(hover: hover)').matches;
            return lignesOeil.some(function (l) {
                var r = l.getBoundingClientRect();
                return (survol && l.matches(':hover')) || (l === document.activeElement && r.bottom > 0 && r.top < window.innerHeight);
            });
        };
        lignesOeil.forEach(function (l) {
            l.addEventListener('mouseenter', function () { eclairer(l); });
            l.addEventListener('focus', function () { eclairer(l); });
        });
        if ('IntersectionObserver' in window) {
            var guetteur = new IntersectionObserver(function (entrees) {
                entrees.forEach(function (e) { if (e.isIntersecting && !enPetit() && !ligneTenue()) { eclairer(e.target); } });
            }, { rootMargin: '-55% 0px -44% 0px' });
            lignesOeil.forEach(function (l) { guetteur.observe(l); });
        }
        /* En petit : la dernière ligne commencée dans la moitié haute de l’écran ; quand la place de l’œil y passe sous l’en-tête, la suivante.
           L’œil reste ainsi visible d’un bout à l’autre de la section */
        var entete = document.querySelector('header.site-header'), suiviPrevu = false;
        var suivreEnPetit = function () {
            suiviPrevu = false;
            if (!enPetit() || ligneTenue()) { return; }
            var hauts = lignesOeil.map(function (l) { return l.getBoundingClientRect().top; });
            var rang = Math.max(0, hauts.filter(function (h) { return h <= window.innerHeight / 2; }).length - 1);
            if (hauts[rang] + 18 < entete.getBoundingClientRect().bottom && rang < lignesOeil.length - 1) { rang += 1; }
            if (lignesOeil[rang] !== ligneLue) { eclairer(lignesOeil[rang]); }
        };
        window.addEventListener('scroll', function () {
            if (!suiviPrevu) { suiviPrevu = true; window.requestAnimationFrame(suivreEnPetit); }
        }, { passive: true });
        atlas.classList.add('atlas-cadre--suit');
        placerOeil();
        suivreEnPetit();
        window.addEventListener('resize', placerOeil);
        window.addEventListener('load', placerOeil);
    }

    var plan = document.querySelector('article.pathology-content > .toc');
    if (plan) {
        var liensPlan = Array.prototype.slice.call(plan.querySelectorAll('.toc-list a[href^="#"]'));
        var ciblesPlan = liensPlan.map(function (a) { return document.getElementById(decodeURIComponent(a.hash.slice(1))); });
        var listePlan = plan.querySelector('.toc-list');
        var boutonPlan = document.createElement('button');
        var rangPlan = document.createElement('span');
        var nomPlan = document.createElement('span');
        var fleche = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        var trait = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        listePlan.id = listePlan.id || 'toc-liste';
        boutonPlan.type = 'button';
        boutonPlan.className = 'plan-bouton';
        boutonPlan.setAttribute('aria-expanded', 'false');
        boutonPlan.setAttribute('aria-controls', listePlan.id);
        rangPlan.className = 'plan-rang';
        nomPlan.className = 'plan-nom';
        nomPlan.textContent = 'Sommaire';
        rangPlan.textContent = liensPlan.length + ' parties';
        [['viewBox', '0 0 24 24'], ['fill', 'none'], ['stroke', 'currentColor'], ['stroke-width', '2'], ['stroke-linecap', 'round'], ['aria-hidden', 'true'], ['focusable', 'false']].forEach(function (a) { fleche.setAttribute(a[0], a[1]); });
        trait.setAttribute('d', 'M6 9.5l6 6 6-6');
        fleche.appendChild(trait);
        boutonPlan.appendChild(nomPlan);
        boutonPlan.appendChild(rangPlan);
        boutonPlan.appendChild(fleche);
        plan.insertBefore(boutonPlan, listePlan);
        var ouvrirPlan = function (ouvert) {
            plan.classList.toggle('toc--ouvert', ouvert);
            boutonPlan.setAttribute('aria-expanded', ouvert ? 'true' : 'false');
        };
        boutonPlan.addEventListener('click', function () { ouvrirPlan(boutonPlan.getAttribute('aria-expanded') !== 'true'); });
        listePlan.addEventListener('click', function (e) { if (e.target.closest('a')) { ouvrirPlan(false); } });
        document.addEventListener('click', function (e) { if (!plan.contains(e.target)) { ouvrirPlan(false); } });
        plan.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && plan.classList.contains('toc--ouvert')) { ouvrirPlan(false); boutonPlan.focus(); }
        });
        var partieLue = -1;
        var attente = false;
        var suivre = function () {
            attente = false;
            var ligne = (header ? header.getBoundingClientRect().height : 0) + 120;
            var i = -1;
            ciblesPlan.forEach(function (c, n) { if (c && c.getBoundingClientRect().top <= ligne) { i = n; } });
            if (i === partieLue) { return; }
            partieLue = i;
            liensPlan.forEach(function (a, n) { if (n === i) { a.setAttribute('aria-current', 'location'); } else { a.removeAttribute('aria-current'); } });
            nomPlan.textContent = i < 0 ? 'Sommaire' : liensPlan[i].textContent;
            rangPlan.textContent = i < 0 ? liensPlan.length + ' parties' : (i + 1) + '/' + liensPlan.length;
        };
        window.addEventListener('scroll', function () {
            if (!attente) { attente = true; window.requestAnimationFrame(suivre); }
        }, { passive: true });
        suivre();
    }
})();
