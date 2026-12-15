# Contrat de transfert J23 · décision avant calcul

La cible est le TET10 droit de l'archive publique [tentative-002](../../examples/j23_tet10_transient/README.md), empreinte SHA-256 `60ccd57b91454098284c1bdaf03a268790af0fde44e3f89ab51cd7d761c0f384`. Le modèle JSON vaut `5d2529623546177e61afacf5147e43e33c649e59a89751aa54a9be253276a525`. La wheel neuve qf_solver-0.3.0-py3-none-any.whl vaut `0240b8fbcd046798e231a9b898e27ac82e0dd73bec70ca6b85a651b217725793`.

## Entrée et sorties

Copier sans remailler les trois tableaux de case/transfer.npz. Vérifier les cartes de nœuds et de connectivités, les tableaux J13, les 81 appuis XYZ à x=0, les 768 jacobiens positifs, les 1 377 nœuds, les 4 131 DDL et les 3 888 libres. Prendre E=210 GPa, ν=0,30, ρ=7 800 kg/m³, dimensions 2 × 0,1 × 0,1 m. Masse consistante 156 kg par translation unitaire. Les champs de coordonnées et les indices coïncident avec J13. Le vecteur J23 de Code_Aster est repris bit à bit. Sa différence documentée avec les forces J13 vaut au plus 8,882 × 10⁻¹⁶ N par composante, dans la tolérance historique de 10⁻¹³ N. Vérifier aussi le chargement à partir des 32 faces TRI6 et conserver la différence. Les efforts de crête sont (0,0,100) N et (5,−200,0) N·m en O=(0,0,0).

Repos initial, C=0, facteurs (0,1,0,0) à (0,10,20,80) ms, β=1/4, γ=1/2, Δt=0,1 ms, 800 pas constants. Appel public `qf_solver.solve_model(model)` sur le JSON relu, méthode newmark directe, gardes par défaut. Même sortie summary et mêmes sondes qu'en J13, sauvegarde de tous les pas au lieu d'un sur huit, sans reprise. Les paramètres de sauvegarde sont exclus de la signature physique par dynamic.py. Conserver les réactions R=(Ma+Ku−f) sur les seuls indices fixés, leur moment en O et les résidus sur les seuls indices libres. Les sondes UZ signées sont 112 et 116 (indices QF, N113 et N117), y=z=0,05 m.

## Comparaisons prescrites

Pour chaque référence séparément (QF historique et Code_Aster 18.1.0), apparier strictement le rang des pas. Aucun décalage temporel, interpolation des réponses ni normalisation par valeur instantanée.

| Mesure | Couverture | Limite inclusive |
|---|---:|---:|
| Écart absolu des temps natifs, chaque série | 800 ou 100 | 10⁻¹² s |
| max abs(courant − référence) / max abs(référence), par sonde | 800 temps positifs | 10⁻⁶ |
| max ‖F courant − F référence‖₂ / max ‖F référence‖₂ | 100 pas multiples de 8 | 10⁻⁵ |
| Même rapport pour M en O | 100 pas multiples de 8 | 10⁻⁵ |

Publier aussi chaque composante, la valeur signée au premier maximum absolu, l'instant et la RMS non pondérée. Les composantes ne constituent pas six nouvelles portes. Le transfert requiert les deux séries complètes, des dénominateurs non nuls, la politique native recevable et les limites ci-dessus. Toute violation quantitative est un FAIL de la comparaison concernée. Un refus avant appel est BLOCKED, une acquisition partielle est PARTIAL. Conserver chaque WARNING et FAIL du produit indépendamment. Conserver les gardes de calcul à 10⁻⁷ et l'audit final (PASS ≤10⁻⁸, WARNING jusqu'à 10⁻⁶). La comparaison J23 d'origine reste descriptive.

Relire les équations et les identités de Newmark sur les 800 pas. Comparer le travail historique (Simpson sur puissance des interpolants linéaires de charge et vitesse) au travail discret des forces moyennes sur l'incrément de déplacement. Documenter les écarts d'énergie, les bilans et les historiques QF accessibles sans établir un seuil a posteriori. Aucune extrapolation à une erreur de continuum ou à une autre grille.

## Intégration et ressources

Contrôler les moments barycentriques des quadratures de K jusqu'au degré 2 et de M jusqu'au degré 4, puis les matrices creuses assemblées par une deuxième voie (écart relatif de Frobenius ≤10⁻¹⁰, masse totale à 10⁻⁹ kg près). Ces contrôles instrumentaux précèdent l'appel et ne changent aucune limite du produit. Le contrôle de rang du maillage s'arrête au-delà de 180 DDL. Le contrôle SPD éventuel en politique est borné à 256 DDL, l'audit spectral à 200. Les matrices de cette route dépassent ces trois tailles. Seules les matrices locales, les coordonnées et les vecteurs d'état sont représentés par des tableaux ordinaires. Le banc n'effectue aucune factorisation globale. Les 800 triplets occupent 79 315 200 octets avant compression. Une seule résolution est admise sous le Job décrit dans PROTOCOL.md.


