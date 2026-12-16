# Conditionnement privé

Le premier conditionnement a créé une archive publique intermédiaire puis échoué en préparant le ZIP64 Owner. La sélection récursive des entrées privées comprenait le ZIP de transit lui-même, auparavant déplacé dans le dossier de conditionnement. Ce fichier est resté dans package-initial. Le reçu package porte le code 1. Aucun résultat de cette livraison intermédiaire ne fait autorité.

Le dossier privé est restitué directement depuis les mêmes primaires, avec identité exigée des deux index privés. Le deuxième passage ajoute seulement private.json à la liste des pièces intermédiaires. Le dossier package-final validé est ensuite nommé package pour le rejeu. Les archives définitives doivent satisfaire l’inventaire et la relecture SHA-256 de chaque membre. Le temps des deux passages est comptabilisé. Aucun calcul mécanique n’est relancé par cette opération.
