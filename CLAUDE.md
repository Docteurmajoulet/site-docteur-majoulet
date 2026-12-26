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

## Deux dépôts : le public et les brouillons

Décision du 26/12/2026 : les brouillons du Dr Majoulet restent privés.

- **`site-docteur-majoulet`** (remote `origin`) est public et Netlify publie
  `main`. Il ne reçoit que ce que le Dr Majoulet a validé.
- **`site-docteur-majoulet-brouillons`** (remote `brouillons`) est privé. Toute
  branche de travail y va, et seulement là : `git push brouillons <branche>`.
  C'est aussi la destination d'un `git push` sans argument.
- Un hook git refuse de pousser une branche de travail vers `origin`. Seule
  exception : le Dr Majoulet demande un aperçu en ligne. Lui rappeler alors que
  la branche sera lisible par tous sur GitHub, puis
  `APERCU_DEMANDE=1 git push origin <branche>` et ouvrir la PR. Sinon, montrer
  le rendu par des captures à 390 et 1 366 px dans la conversation.
- Une session a besoin des deux dépôts. Si `brouillons` est injoignable, le dire
  et demander de l'ajouter ; ne jamais se rabattre sur `origin`.
- Mise en ligne sur accord explicite : `git fetch origin`, fusionner la branche
  dans `main`, lancer les contrôles, puis `git push origin main`.

## Rien ne doit rester en suspens entre deux sessions

Les sessions de travail partent de `main` et leur espace temporaire est effacé
à la fin : en décembre 2026, une planche n'existait plus que dans une
conversation passée, et trois branches (anneau de Weiss, rupture de Bruch…)
attendaient sans être en ligne.

Les règles ci-dessus n'ont pas suffi : le 15/12, une page (hémorragie
prépapillaire) a été perdue parce que la session a été interrompue avant le
commit de fin de tâche. Depuis le 21/12, la sauvegarde est donc automatique.

- **Sauvegarde automatique** : des hooks (`.claude/settings.json`, script
  `.claude/hooks/sauvegarde.py`) commitent la branche de travail et la poussent
  dans le dépôt privé au fil de l'eau (au plus toutes les 2 minutes), à chaque fin de tour, à
  l'interruption et en fin de session. Les commits « wip: sauvegarde
  automatique » sont normaux ; le commit final garde un message descriptif.
  Ne jamais désactiver ces hooks. S'ils signalent un push en échec ou des
  fichiers non sauvegardés, régler cela avant toute autre chose.
- **Travailler dans le dépôt, pas dans l'espace temporaire** : pages et images
  finales sont écrites dans le dépôt dès qu'elles existent. L'espace temporaire
  ne sert qu'aux extractions et aux brouillons. Le dépôt est public : `img/` ne
  reçoit que des images finales (filigranées, anonymisées, sans métadonnées),
  et le hook refuse d'office PDF, documents, textes bruts et images rangées
  hors de `img/`, `video/` ou `fonts/`.
- **Début de session** : le hook liste le travail poussé mais pas fusionné des
  15 derniers jours (branches `claude/*`) ; le signaler avant de commencer. Ne
  pas lister les vieilles branches `chantier/*` et `codex/*`.
- **Toute image produite** (site, planche, cas clinique, cours) est envoyée en
  pièce jointe dans la conversation sous son nom final, et le récapitulatif
  liste les fichiers livrés.
- **Livrables hors site** (staff, cours, présentation) : ils ne vont pas dans
  le dépôt public. Dès qu'une planche est finie, la déposer aussi dans Google
  Drive, dossier « Claude – Livrables cliniques » (le créer s'il n'existe pas),
  sous-dossier `AAAA-MM-JJ sujet`, et donner le lien. Sans connecteur Drive,
  le dire : la pièce jointe reste alors la seule copie.
- **Images et pages du site** : commitées et poussées sur la branche de travail
  (dépôt privé) dans la même réponse, jamais laissées seulement dans l'espace
  temporaire.
- **Fin de tâche sur le site** : dire en une ligne si c'est en ligne ou non ;
  si non, demander l'accord pour fusionner dans `main` (c'est ce qui publie).
  Pas d'autorisation permanente (décision du 05/12) : chaque mise en ligne
  attend un accord explicite du Dr Majoulet (« fusionne », « mets en ligne »).
