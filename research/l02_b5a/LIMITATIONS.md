# Portée de la décision et prochain jalon

[Rapport](REPORT.md) · [Règles gelées](PROTOCOL.md) · [Calculs détaillés](DERIVATION.md)

## Ce que permettent les deux états

- Les équations discrètes, bilans et travaux sont vérifiables sur les déplacements connus. La flèche de référence 3D de Krysl et Chen est une estimation numérique en A. Elle ne donne aucun champ local de référence. Deux maillages ne déterminent ni limite asymptotique ni ordre de convergence.
- La part régionale dépend de la partition gelée à la taille N1. Une fluctuation peut représenter un gradient physique, un effet de bord, un changement de normale ou un défaut discret. Les profils T testent des projections précises. Leur travail extérieur nul impose des compensations. Une faible projection peut masquer une composante substantielle dans une autre direction.
- Le passage d'un maillage à l'autre change simultanément la taille, les angles, les cordes, les inconnues, les gradients et la répartition des forces nodales. La corrélation sur des bandes adjacentes non indépendantes a une portée descriptive. La signature H2 ne démontre pas à elle seule une erreur de transfert moyen.
- La reconstruction aux quatre points de Gauss exploite les opérateurs historiques. Le produit archive des champs élémentaires au centre. Les masques B2a restent effectifs. Les 210 puis 781 nœuds de jonction non coplanaire conservent leurs contributions séparées. Seuls 12 puis 22 nœuds ont une moyenne définie. Aucune valeur manquante n'est remplacée par zéro. La récupération native distribuée Q12 reste **NOT_VERIFIED_NATIVE_POST**.
- Les quatre refus de B4 pour moment global sur des quadrilatères gauchis demeurent des refus. Dans B5 les bras de transport de B4a sont nuls à la précision géométrique. Aucun résultat de B4b n'est imputé à ce témoin. Les preuves planes de B1 et Q2 restent bornées aux configurations documentées. Aucune conclusion nouvelle sur MITC3, les stratifiés, les charges ponctuelles ou un domaine industriel.
- L'écart numérique entre deux évaluations de la membrane N2 dépasse le seuil rapporté au seul bloc pour la comparaison croisée brute. L'écart et sa localisation sont publiés. Aucun changement de garde. Les résultats d'API et de CI ne valent pas qualification. La route MITC4 reste **EXPERIMENTAL_ROUTE**.

## B5b proposé au seul arbitrage Owner

**Question discriminante.** Une rotation normale indépendante de la rotation de la génératrice crée-t-elle sur deux facettes un cisaillement et une torsion sensibles à une liberté de perçage qui serait inobservable sur une surface lisse à directeur fixé ?

1. Choisir deux rectangles identiques partageant une génératrice, avec ouverture symétrique autour de la tangente centrale. Conserver les dimensions de corde et de largeur, le matériau, l'épaisseur et la loi historique. Comparer un angle nul et les deux demi-angles du grand arc de B5, en gardant les dimensions fixes pour isoler l'angle.
2. Prescrire les traces aux nœuds, sans chargement ni solveur global. Partir d'une rotation rigide exacte. Ajouter isolément aux deux nœuds de la génératrice une même rotation autour de la normale analytique centrale, avec translations et rotations tangentielles inchangées. Utiliser un champ à amplitude fixée et son opposé. Sur la surface lisse cette rotation ne change pas le directeur au premier ordre. Sur les facettes, ses projections peuvent modifier les termes physiques. Le témoin plat sépare le coût de perçage pur.
3. Avant calcul, fixer l'oracle local par différentiation géométrique indépendante. Comparer les signes du saut de cisaillement lié, sa loi en sinus, la variation de courbure de torsion, les couples normaux, les quatre énergies et les termes croisés. À dimensions fixes, séparer la projection de la rotation sur chaque directeur discret de l'effet d'une interpolation MITC. Contrôler annulation rigide, symétrie en signe et disparition des termes physiques de la perturbation à angle nul.
4. Si les identités sont satisfaites, comparer le même champ à un modèle de directeur commun dérivé indépendamment avant de discuter d'un défaut de formulation. Si elles échouent, isoler d'abord la transformation ou le terme d'attache en cause. Même un résultat positif ne quantifierait pas l'erreur de flèche du crochet.

Proposition uniquement. Aucun assemblage B5b n'a été créé. Aucun recalibrage du perçage, aucune troisième résolution et aucune décision de promotion.
