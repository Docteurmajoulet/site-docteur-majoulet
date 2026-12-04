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
