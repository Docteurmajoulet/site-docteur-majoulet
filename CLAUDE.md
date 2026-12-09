# Mémoire du projet — docteurmajoulet.com

## Images cliniques : filigrane obligatoire

Toute image clinique produite pour le Dr Majoulet (images du site, mais aussi
planches et images pour cas cliniques, présentations, staffs, cours) porte son
filigrane. Ne jamais livrer une image clinique sans lui.

- Texte : « Dr Majoulet, Cabinet Ophtalife »
- Position : en bas à droite, incrusté dans l'image ; marge ≈ 1,4 % de la largeur
- Taille : police ≈ 1,8 % de la largeur de l'image (Inter Regular)
- Rendu : blanc légèrement transparent (alpha ≈ 225/255) avec une ombre noire
  floutée, discret
- Dimensions de l'image inchangées, aucune métadonnée
- Référence : commit `fb3c245` (28 images cliniques du site)

## Anonymisation (contrainte HDS)

- Aucune donnée patient identifiante sur une image livrée : pas de nom, date de
  naissance, numéro de patient ni date d'examen, ni dans l'image, ni dans le nom
  de fichier, ni dans les métadonnées. Remplacer les dates par des repères
  relatifs (avant traitement, M1, 4 semaines après la 2e IVT…).
- Rogner les en-têtes des rapports d'imagerie (Spectralis, etc.) et préférer les
  images natives extraites du PDF.
- Ne jamais déposer de document patient source dans le dépôt ; supprimer les
  extractions intermédiaires identifiantes une fois l'image produite.

## Fichiers envoyés : à intégrer au site

Quand le Dr Majoulet envoie des fichiers contenant des images (compte rendu de
consultation ou d'imagerie en PDF, photos, captures), c'est pour les intégrer
au site, même s'il ne le précise pas. Seule exception : s'il dit que c'est pour
un staff, un cours ou une présentation.

- Choisir la page concernée, ou créer la fiche si la pathologie n'en a pas, et
  le dire en une ligne.
- Produire les images selon les règles ci-dessus (filigrane, anonymisation),
  les intégrer dans la page et lancer les contrôles du site.
- Déclarer les nouvelles images dans le sitemap :
  `python3 _tests/sitemap_images.py --write` (check_static.py l'exige).
- Commiter et pousser dans la même réponse.
- Ne poser une question que si le document ne permet pas de trancher (par
  exemple, l'ordre avant/après de deux clichés).

## Rien ne doit rester en suspens entre deux sessions

Les sessions de travail partent de `main` et leur espace temporaire est effacé
à la fin : en décembre 2026, une planche n'existait plus que dans une
conversation passée, et trois branches (anneau de Weiss, rupture de Bruch…)
attendaient sans être en ligne.

- **Début de session** : repérer le travail non fusionné des 15 derniers jours
  (`git cherry origin/main origin/claude/<branche>` : lignes `+`) et le
  signaler avant de commencer ; ne pas lister les vieilles branches
  `chantier/*` et `codex/*`.
- **Toute image produite** (site, planche, cas clinique, cours) est envoyée en
  pièce jointe dans la conversation sous son nom final, et le récapitulatif
  liste les fichiers livrés.
- **Images et pages du site** : commitées et poussées sur la branche de travail
  dans la même réponse, jamais laissées seulement dans l'espace temporaire.
- **Fin de tâche sur le site** : dire en une ligne si c'est en ligne ou non ;
  si non, demander l'accord pour fusionner dans `main` (c'est ce qui publie).
  Pas d'autorisation permanente (décision du 05/12) : chaque mise en ligne
  attend un accord explicite du Dr Majoulet (« fusionne », « mets en ligne »).

## Courriers Area / Lifen

Le fonctionnement d'Area (documents, pages, entêtes, variables `<…>`) et les
modèles de courriers sont dans `_memoire/area-courriers.md` et
`_memoire/area-modeles-courriers.txt`.

- Les lire avant toute demande sur les courriers, modèles Area ou envois Lifen,
  au lieu de redemander des captures déjà fournies.
- Les mettre à jour (et commiter) à chaque nouvelle information sur Area.
- Dépôt public : jamais de donnée patient, de tarif ni de nom de confrère dans
  ces fichiers ; `_memoire/` n'est pas servi par le site (règle `_redirects`).
