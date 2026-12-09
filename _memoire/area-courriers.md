# Courriers Area (Soletys) et Lifen — fonctionnement

État au 09/12/2026, établi à partir de la liste des variables et du modèle
« dossier cataracte » montrés par le Dr Majoulet. Dépôt public : aucune donnée
patient, aucun tarif, aucun nom de confrère dans ce fichier.

Modèles en cours : `_memoire/area-modeles-courriers.txt` (v3).

## 1. Documents, pages, entêtes

- Un **document** Area est une liste de **pages** (« Liste des pages du
  document ») : « Ajouter page », « Prévisualiser », crayon « Edition » par
  page, flèches pour l'ordre, corbeille pour supprimer.
- Chaque page reçoit une **entête / pied de page** (panneau de droite, case
  « Select »). Entêtes par praticien (colonne « Util. » = initiales ; Dr
  Majoulet = `am`) :
  - 51 Entête de compte-rendu
  - 50 **Entête de lettre** → à utiliser pour les courriers
  - 49 Entête d'ordonnance
  - 52 Entête vide
- Rendu de l'entête vu sur le dossier cataracte : bloc praticien à gauche
  (titres, secteur 2, RPPS/AM), logo et coordonnées du Cabinet Ophtalife à
  droite, puis « Boulogne-Billancourt, le `<acte_date>` » et la ligne
  `<patient_prefix> <patient_nom> <patient_prenom>` à l'emplacement de
  l'adresse ; pied de page « En cas d'urgence, contacter le 15. »
- Contenu exact de l'entête 50 (lettre) : **non vérifié**.

## 2. Variables

- Syntaxe : `<nom_de_variable>`, copiée depuis « Liste des variables »
  (bouton « Copier »). Catégories : Patient, Agenda, Contact, Commun, Acte,
  Item médical.
- Les items médicaux qui ont un bouton dans la colonne « Détails » ont des
  sous-variables (noms non relevés à ce jour).
- Dans la liste, les noms longs sont tronqués (signalés ici par « … »).

**Patient** : `patient_prefix` (Monsieur, madame), `patient_nom`,
`patient_prenom`, `patient_prenom_minuscule`, `patient_nomdenaissance`,
`patient_datedenaissance`, `patient_age`, `patient_genre`, `patient_id`,
`patient_ipp`, `patient_secunum`, `patient_profession`, `patient_pratdescription`,
`patient_email`, `patient_adresse1`, `patient_adresse1b`, `patient_adresse2`,
`patient_adresse2b`, `patient_codepostal`, `patient_codepostalb`,
`patient_ville`, `patient_villeb`, `patient_toutes_addresses`,
`patient_tel1`, `patient_tel1b`, `patient_tel2`, `patient_tel2b`,
`patient_telp`, `patient_telpb`, `patient_contact1` à `3`.
INS : `patient_ins_cartouche_1`, `patient_ins_cartouche_2`,
`patient_ins_data_matrix`, `patient_ins_matricule`, `patient_ins_oid`,
`patient_ins_oid_type_ins`, `patient_ins_nom_naissance`,
`patient_ins_nom_utilise`, `patient_ins_prenom1_naissa…` à `prenom4_naissa…`,
`patient_ins_prenoms_naissa…`, `patient_ins_prenom_utilise`,
`patient_ins_date_naissance`, `patient_ins_code_lieu_naiss…`,
`patient_ins_sexe`, `patient_ins_numero_secu`.

**Agenda** : `rdv_futur_1` à `5`, `rdv_futur_date_heure_1` à `5`.

**Contact** (destinataire du courrier) : `contact_titre`, `contact_nom`,
`contact_titre_nom`, `contact_formule`, `contact_adresse1`,
`contact_adresse2`, `contact_codepostal`, `contact_ville`, `contact_tel1`,
`contact_autre`, `contact_liste_copie`.

**Commun** : `datedujour`, `dateheuredujour`, `heuredujour`,
`dmp_annule_et_remplace`, `e` (sans description ; peut-être l'accord
féminin, à tester), `utilisateur_alias_connecte`,
`utilisateur_description_conn…`.

**Acte** : `acte_date`, `acte_heure`, `acte_id`, `acte_iep` (n° de séjour),
`acte_cote_oeil`, `acte_pratnom`, `acte_pratprenom`, `acte_pratalias`,
`acte_pratdescription`, `acte_praticien_signature`,
`acte_praticien_remplacant_…`, `acte_pratvar_ligne1` à `20`,
`acte_rempdescription`, `acte_rempvar_ligne1` à `20`, `acte_auxdescription`,
`acte_auxvar_ligne1` à `20`, `acte_site_adresse1`, `acte_site_adresse2`,
`acte_site_codepostal`, `acte_site_ville`, `acte_site_tel`,
`acte_site_email`, `acte_site_numero_facturatio…`, `acte_sitedescription`,
`prat_rpps`, `prat_rpps_cb`, `prat_ad`, `prat_ad_cb` (ADELI), `prre_rpps`,
`prre_rpps_cb`, `prre_ad`, `prre_ad_cb` (praticien ou remplaçant).
Facturation : `acte_cotation`, `acte_cotation_1` à `4`,
`acte_cotation_avec_modific…`, `acte_cotation_libelle_secu`,
`acte_cotation_sans_hn`, `acte_montant…` (cotation, dépassement, sécu, tiers
payant, impayé, reste à charge, mode de paiement), `acte_modedepaiement_1`
et `2`.

**Items médicaux** (variable — description) :
`aber-penta` Aberromètre-Pentacam · `adt` Aides techniques possédées ·
`allbloc` Allergie bloc · `ampfus` Amplitude de fusion · `anes` Anesthésie ·
`anesth` Anesthésiste · `ang` Angiographie · `angio-i` Angiographie ICG
(images) · `antico` Anticoagulant · `aptit` Aptitude · `assis` Assistant bloc
· `atcd` Antécédents · `atcdo` Antécédents ophtalmologiques · `autredata`
Autre donnée médicale · `autreort` Autre examen orthoptique · `av` Acuité
visuelle · `bf` Bilan fonctionnel · `bio-i` Biométrie (images) · `bm` Bilan
moteur · `bs` Bilan sensoriel · `bv` Basse vision · `cat` Conduite à tenir ·
`cclinf` Conclusion infirmière · `cclsec` Conclusion secrétariat · `ccoph` CC
ophtalmologique · `ccort` CC orthoptique · `chi` Chirurgie · `chir`
Chirurgien · `ci-allerg` Contre-indication, allergie · `cim10` CIM-10 · `co`
Correction prescrite · `co2` Correction prescrite 2 · `codagediv` Codage
divers · `code5` Code 5 · `com` Commentaire · `comchir` Commentaire chirurgie
· `consbloc` Consigne pour le bloc · `consent` Consentements · `coteop` Côté
opération · `coteop2` Côté opération 2 · `cp` Correction portée · `cro`
Compte rendu opératoire · `cv` Champ visuel · `cv-i` Champ visuel (images) ·
`cxl` Devis · `Devis` Devis · `dvcons` Devis + consentement · `dateadmi` Date
d'admission · `dateinte` Date d'intervention · `dateinte2` Date de la 2e
intervention · `datesort` Date de sortie · `depbloc`, `depbloc2` Dépassement
· `dessin` Dessin · `diversadmi` Divers administratif · `dmp-i` Documents
importés du DMP · `docmed-i` Documents médicaux joints · `dtpo` Date
post-opératoire · `dtpo2` Date post-opératoire 2 · `echo-i` Échographie
(images) · `elec` Électrophysiologie · `elec-i` Électrophysiologie (images) ·
`esadt` Essai d'aide technique · `ese` Examen sous écran · `fga` FSC Glare
Adapt · `fgac-i` FSC Glare Adapt couleur (images) · `fo` Fond d'œil · `form`
Formulaire d'examen · `gc` Grille chirurgie · `gdx-i` GDx (images) · `gonio`
Gonioscopie · `heured`, `heured2` Heure de début · `heureent` Heure d'entrée
· `heuref` Heure de fin · `hg` Hémoglobine glyquée · `hm` Histoire de la
maladie · `hrt-i` HRT (images) · `huecouleur` Vision des couleurs · `ima-i`
Images diverses · `impl` Implant · `impl2` Implant 2 · `info.acte` Info acte
du jour · `inter` Interrogatoire · `ivt` IVT · `j` Javal · `ker`
Kératométrie · `la` Longueur axiale · `laf` Lampe à fente · `lancast`
Lancaster · `laser` Laser · `le` Lentilles d'essai · `len` Lentilles · `let`
Lettre administrative et/ou médicale · `lp` Lentilles portées · `lpr2`
Lentilles prescrites 2 · `m` Motif · `medig-a` Medigest (archive) · `mes`
Message secrétaire · `mot` Motilité oculaire · `motcle` Mot clé · `mouv`
Mouvement · `neuro` Neuro-ophtalmologie · `numimpl` Numéro d'implant · `nys`
Nystagmus · `oct` OCT, OCT-A, IR, AF · `oct-i` OCT (images) · `ofix` Œil
fixateur · `orb` Orbite · `ord` Ordonnance type · `ort` Orthoptie · `pachy`
Pachymétrie · `pans` Panseuse · `paup` Paupières · `pdt` Photothérapie
dynamique · `pers` Perso · `pho-i` Photos externes, paupières (images) ·
`pimpl` Puissance de l'implant · `pres-a` Prescription (archive) · `presc-i`
Prescription (images) · `psycho` Ressenti psychologique · `ra` Réfractomètre
automatique · `rdc` Réflexe de convergence · `reedortho` Rééducation
orthoptique · `refcib` Réfraction cible · `reflet` Reflets · `rep` Réponse ·
`ret-i` Rétinographie (images) · `risqatnc` Risque ATNC · `rpv` Réflexes
psychovisuels · `scan-i` Documents scannés médicaux · `scanadm` Documents
scannés administratifs · `schirmBUT` Schirmer, BUT · `scor-i` Documents
scannés SCOR · `secre` Rubrique secrète · `sf` Signes fonctionnels ·
`siteint` Site d'intervention · `sk` Skiascopie · `spec-i` Spéculaire
(images) · `strab` Strabisme · `test-quest` Test, questionnaire · `timpl`
Toricité de l'implant · `tnvqdv-i` Test neurovision, questionnaire (images) ·
`to` Tonus oculaire · `topo-i` Topographie (images) · `tt` Traitements ·
`tt-med` Traitement médicamenteux · `tt-div`, `tt-div2` Traitement divers ·
`tta` Traitement antérieur · `typehos` Type d'hospitalisation · `typeint`
Type d'intervention · `vb` Vision binoculaire · `vl` Voies lacrymales ·
`vog-pup-i` VOG (images) · `vogstrat` VOG.

Suffixe `-i` = images de l'examen.

## 3. Règles retenues pour les courriers

- Courrier au médecin traitant : bloc **EN BREF** (diagnostic, décision,
  « pour vous », suite) puis **DÉTAIL**. EN BREF alimenté par `<ccoph>`
  (conclusion, à rédiger en clair), `<cat>` (décision) et
  `<rdv_futur_date_heure_1>` (générer le courrier après la prise du
  rendez-vous).
- Entête 50 (lettre) ; le modèle commence au bloc destinataire
  (`<contact_titre_nom>`, adresse), puis « Objet » avec nom et date de
  naissance, cartouche INS. Formule d'appel `<contact_formule>`, copies
  `<contact_liste_copie>`.
- Le courrier au médecin traitant est un **document séparé** : Lifen reçoit
  le document entier par son imprimante virtuelle ; une page dans le dossier
  patient enverrait aussi ordonnances et devis au correspondant et au DMP.
- Ne jamais insérer `<secre>`, `<mes>` ni `<cclsec>` dans un courrier.
- Ligne patient de l'entête : à garder sur l'entête d'ordonnance, à retirer
  de l'entête de lettre si elle y figure (place du destinataire).
- Tester tout nouveau modèle sur un patient fictif, sans envoi Lifen.

## 4. Dossier cataracte existant (document Area de 7 pages)

1 Anesthésiste (courrier à la consultation d'anesthésie de la clinique
Jouvenet) · 2 Convocation chirurgie · 3 Ordonnance préopératoire ·
4 Ordonnance postopératoire · 5 Devis chirurgical · 6 Conseils
postopératoires · 7 Fiche SFO cataracte.

- Pages 1 et 2 : versions révisées dans les modèles v3 (variables `<coteop>`,
  `<anes>`, `<dateinte>`, `<dtpo>`, `<antico>`, `<tt>`, `<ci-allerg>` au lieu
  des choix surlignés en jaune).
- Signalé le 09/12 : une page vide (entête seule) sort entre le devis et les
  consignes ; les consignes postopératoires parlent d'« anticoagulant à
  réajuster avec votre médecin traitant », alors que le courrier au médecin
  traitant indique des anticoagulants poursuivis.

## 5. Lifen

- Connexion au logiciel métier par imprimante virtuelle ; envoi selon la
  préférence du destinataire (MSSanté, Apicrypt, papier mis sous pli par
  Lifen) ; alimentation du DMP au même envoi ; INS qualifiée nécessaire au
  dépôt DMP / Mon espace santé.

## 6. Encore inconnu (à demander plutôt que supposer)

- Contenu exact de l'entête 50 (date, ligne patient ?).
- Rendu réel de `<av>`, `<to>`, `<oct>`, `<ivt>`, `<coteop>`, `<anes>`,
  `<contact_formule>`, `<acte_praticien_signature>`, des cartouches INS 1 et 2
  et du datamatrix ; sous-variables de la colonne « Détails ».
- Choix du destinataire et des copies à la génération ; impression vers Lifen.
- Mise en forme possible dans l'éditeur de page (gras, puces, tableaux).
