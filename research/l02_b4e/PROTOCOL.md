# L02-B4e · Protocole prospectif

15 décembre 2026 · GRID48x4 désigne le seul maillage. BIS2 désigne la bissectrice. L'étude porte sur des dérivées par rapport à une amplitude homogène en mètres. A est en N/m. On publie A, et non A/2. Les fonctions d'essai ne sont pas des réponses d'équilibre.

## Intégrité et porte A

Les identités de départ figurent dans execution.json et PROVENANCE.json. Les archives sont authentifiées avant toute mesure. Le premier gel Git inclut le présent protocole, les conventions, les critères et les condensats des entrées. Toute réparation d'instrumentation sera conservée. Aucun ajustement de critère d'après les mesures.

* Reprendre les tableaux difference2 et bisector2 signés au nœud 242. Restituer les deux vecteurs principaux par inversion des normes somme et différence, avec choix du signe relatif par appartenance aux deux espaces archivés. Vérifier la réciprocité des projections, l'angle et les normes. Aucune recherche propre.
* Vérifier les 245 positions, la carte des 1 470 DDL, l'encastrement des 30 premiers, les éléments et les deux matrices creuses par charge. Reformer les quatre blocs de travail par rotation puis transport dans le bon ordre et comparer aux 192 lignes B4d par opérateur et par direction. Vérifier les formes globales, réduites, les projections de force et p²/ρ. Retrouver la variation de compliance restreinte sur D₂, sans addition avec d'autres restrictions.
* Tolérance de reproduction 10⁻⁸ relative, grandeur par grandeur. Pour les zéros géométriques, les composantes vectorielles et les cartes locales, on utilise respectivement L, la norme du vecteur et le travail total du **bloc considéré sur le champ considéré**. Les coefficients matriciels sont rapportés au maximum absolu de leur matrice après homogénéisation des DDL. Les charges sont comparées à P, les projections non nulles à elles-mêmes. Une divergence irrésolue arrête le diagnostic avec BLOCKED_PROVENANCE_OR_REPRODUCTION.

## Portes B à D

Employer L = 0,3048 m, b = 0,02794 m, E, ν et t des deux modèles. Les deux références géométriques sont la surface bilinéaire des sommets physiques (PHYS) et l'hélicoïde du contrat. Aucune épaisseur excentrée. Les déplacements de la surface moyenne proviennent uniquement des translations physiques.

Sur l'hélicoïde, croiser trois interpolateurs cartésiens tensoriels avec trois traitements de la rotation. LIN est bilinéaire par cellule, NAK est cubique C² sans nœud actif à la première et à la dernière jonction intérieure, NAT est cubique C² à dérivées secondes nulles aux extrémités. RAW conserve Iu sans correction. SEC ajoute Ω(s) × (X − IX), où Ω est interpolé aux stations à partir de la pente centrée de la ligne moyenne (unilatérale au bord) et de la pente entre les rives. FIT ajoute le même terme pour la rotation rigide constante de meilleur ajustement sur les 245 translations, poids égaux. Voir DERIVATION.md. RAW mesure la fuite d'interpolation, sans participer au vote des reconstructions objectives. SEC et FIT ont le même statut. PHYS, les trois SEC et les trois FIT constituent l'ensemble comparatif. Aucune sélection selon l'accord avec un produit.

* Gauss tensoriel à 4, 8 et 12 points par axe sur chaque cellule des références. Q12 est la valeur publiée. Vérifier les normales, la métrique, les nœuds et l'accord Q8–Q12. K0 et K1 conservent leurs quatre points natifs. Calculer directement DD, MM, DM, ++, −−, puis polariser. M signifie ici BIS2. Ventiler par élément et quart de portée. Comparer les cartes B4d et les travaux B4c sur leurs champs respectifs.
* Tester TX, TY, TZ d'amplitude L, RX, RY, RZ unitaires autour de l'origine, superposition de L(1/4,−1/2,1) et (2,−1,3)/√14 aux deux directions, rotation propre non axiale du repère avec changement d'origine, facteurs 1/2 et 2, passage à L/2 et 2L avec retour aux DDL physiques sans renormaliser. Témoin plan limité au plan de calcul de la première facette existante à bras nuls. K0 et RAW sont des témoins, leurs défauts d'objectivité sont mesurés et conservés.
* Tolérance 10⁻⁸ sur travaux positifs et superpositions, échelle √(DD MM) pour DM et la polarisation. Pour les rigidités nulles, rapporter la fuite à Et b/L et publier les valeurs absolues. Écart nodal divisé par la norme maximale du champ. Signaler toute variation de classe ou non-fermeture. Pour l'accord entre codes, contrôler les totaux et le maximum des différences locales à l'échelle de la forme globale correspondante. Un second processus recalcule les cinq travaux avec des dérivées indépendantes et la contraction métrique isotrope. Lecture complémentaire à 50 chiffres sur les facettes 0, 191, du maximum de |K0−K1| et du plus fort rapport d'annulation dans la polarisation PHYS. Aucun échantillon ne remplace la comparaison complète.

## Porte E et seuils diagnostiques

r = (A_R − A₁)/(A₀ − A₁). Employer les contractions B4d non arrondies et publier aussi le résultat avec 63,417463 et 12,800103. Jamais de troncature. Proximité K1 pour |r| ≤ 0,10, proximité K0 pour |r−1| ≤ 0,10, intermédiaire pour 0,10 < r < 0,90, extérieure ailleurs. Enveloppe numérique par référence égale à la somme des écarts absolus Q8–Q12, entre lecteurs et d'arrondi des ancres, en unités de r. Q4 contrôle le chemin de quadrature. L'enveloppe des reconstructions n'est pas probabiliste.

| Hypothèse | Règle prospective |
|---|---|
| H1 | Suppression essentiellement parasite étayée si les sept références restent proches de K1 et si K0 échoue à la superposition. Appui partiel si une partie seulement est proche de K1 et K0 échoue. |
| H2 | Perte substantielle étayée sur le champ si toutes les bornes basses dépassent 0,10. Appui partiel si seules certaines le font. |
| H3 | Écart déterminant si PHYS et LIN_RAW changent de classe à interpolation identique, avec |Δr| > 0,10 et le même déplacement de classe pour les deux LIN objectifs. Appui partiel si seul le contraste géométrique ou le contraste corrigé franchit 0,10. |
| H4 | Couplage substantiel si |DM|/√(DD MM) ≥ 0,10 sur les sept références. Partiel si présent sur une partie des lectures, produits inclus. Publier aussi 2DM/(DD+MM). |
| H5 | Attribution sensible si les classes objectives diffèrent ou si une enveloppe numérique traverse une frontière. Appui partiel pour une dispersion > 0,10 dans une même classe. |

Une hypothèse sans signal prend NOT_SUPPORTED_IN_SCOPE, une comparaison non résolue INCONCLUSIVE, une étape non atteinte NOT_EXECUTED. Les seuils de 0,10 sont des repères descriptifs. Une classe commune K1 avec non-objectivité K0 soutient la suppression parasite. Une classe commune K0 ou des bornes toutes au-dessus de 1,10 soutiennent la perte physique. Une classe commune intermédiaire soutient MIXED_MECHANISM. Des classes incompatibles, une référence extérieure basse ou une incertitude changeant la décision conduisent à REFERENCE_SENSITIVE_INCONCLUSIVE. Une rupture d'intégrité entraîne BLOCKED. Les classes individuelles restent descriptives si l'attribution commune est inconclusive.

## Isolement

Aucune résolution chargée, invocation publique, recherche spectrale, factorisation globale, conversion dense des matrices globales ou réduites, ni nouveau maillage. Les seuls systèmes auxiliaires sont d'interpolation ou d'ajustement à trois inconnues. Job Object Windows, 2 Gio de commit, un fil BLAS, 1 800 s cumulées avec préparation, incidents et relecture, zéro descendant final. Les CI automatiques sont distinctes. Ni extension du domaine de qualification ni intégration de #200.
