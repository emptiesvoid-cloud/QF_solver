# L03-A · Transfert J23 et résidu Newmark

**PASS_TRANSFER pour le problème discret J23.** La distribution construite depuis `dfdd3cfd053312ab2da4d66870b8cc31c782d1c0` satisfait les huit comparaisons prospectives sur les deux sondes et les deux parties du torseur d'appui. La résolution publique a renvoyé **PASS** et la politique de vérification **WARNING**. L'avertissement de résidu L01 demeure lui aussi justifié sur les nombres stockés. Aucune qualification ne change.

| Question | Conclusion | Portée |
|---|---|---|
| Distribution | Une wheel neuve, installée hors dépôt, un seul appel public | Windows, Python 3.13.1, SciPy 1.15.2, NumPy 2.2.6 |
| Reprise L01 | 16 paires identiques sur les suffixes archivés | 8 couples OS/Python, 2 voies de fabrication, aucun nouveau calcul L01 |
| Cause du WARNING L01 | ARCHIVED_STATE_EQUILIBRIUM_ERROR_DOMINANT | Le résidu exact de l'état stocké excède déjà la limite |
| J23 | 8 comparaisons sur 8 sous les limites | 800 instants UZ et 100 torseurs communs, sans interpolation |
| Mouvement | Garde de pas respectée, audit final WARNING | Maillage et vérification de disponibilité de la qualification également signalés |
| Précision temporelle et spatiale | Écarts décrits à un seul pas et sur un seul maillage | Aucun ordre de convergence établi |
| Qualification | UNCHANGED | Aucune modification du produit, des gardes ou des campagnes L02 |

[Rapport HTML autonome](REPORT.html) · [Contrat gelé](J23_TRANSFER_CONTRACT.md) · [Protocole](PROTOCOL.md) · [Preuves et rejeu](EVIDENCE.md) · [Provenance](PROVENANCE.json)

## 1. Ce que la distribution peut exécuter

La [matrice de capacités](DYNAMIC_CAPABILITY_MATRIX.csv) croise 13 familles ou variantes avec cinq méthodes. L'inventaire s'appuie sur le registre de la wheel installée et les restrictions du code. Un descripteur favorable ne suffit pas lorsqu'un second contrôle du routeur est plus strict. Une mention « stable » dans [la matrice historique](../../qualification/element_analysis_matrix.json) reste rattachée à sa portée antérieure.

| Route | Disponibilité effective | Limite principale |
|---|---|---|
| Modale, harmonique directe et Newmark direct | TET4, TET10, HEX8 standard et HEX20 implémentés. BEAM2, MITC3, MITC4 et entités discrètes classés expérimentaux par le contrôle générique installé | WEDGE6 dispose de la modale. Ses deux autres routes directes restent des candidates internes expérimentales |
| Harmonique réduite et Newmark modal | EXPERIMENTAL_ROUTE pour TET4, TET10, HEX8, HEX20 et BEAM2 isotropes | Base préparée, densité positive. Pas de coques, MPC, RBE ou contact. Ressorts et masses additionnels seulement sur DDL structurels admissibles |
| Masse | Consistante pour les éléments dynamiques. Des masses nodales explicites peuvent être ajoutées | La sélection d'une masse élémentaire concentrée est refusée par settings.py, même lorsque des utilitaires locaux existent pour HEX8 ou HEX20 |
| Rayleigh et mouvement de base | Amortissement αM+βK. Excitation uniforme de translation WP07 limitée aux deux routes réduites | Appuis homogènes solidaires du mouvement de base. Avec perçage condensé, Newmark direct de coque exige β de Rayleigh nul |
| Contraintes | Champ solide à partir de u et récupération réduite aux fréquences ou états sélectionnés pour TET4, TET10, HEX8 et HEX20. Contraintes complexes de faces et sondes temporelles des coques | Les historiques de contraintes ne sont pas acquis par la sortie summary de J23. Aucune conclusion de précision sur les contraintes |
| Sauvegarde | Newmark direct avec état physique et signature v2. Newmark modal avec identité de base, d'excitation et d'amortissement | L03-A transfère la production de checkpoints J23. La reprise reste attestée sur les témoins L01 archivés |
| HEX8-L1 | **NOT_IMPLEMENTED en dynamique** | Le descripteur est statique, sans masse. Le registre renvoie à l'assembleur apparié J7. Aucun transfert de J7 |
| Autres | HEX8-EAS statique uniquement. PYRAMID5 et HEX8-SRI sans route publique dynamique déclarée | La présence isolée d'une matrice locale ne rend pas la route accessible |

Les méthodes directes et les restrictions sont vérifiables dans [settings.py](../../src/solveur/core/analyses/settings.py), le [routeur](../../src/solveur/core/router.py), les [descripteurs](../../src/solveur/compatibility/descriptors.py), le [système réduit](../../src/solveur/core/analyses/prepared_dynamic_system.py) et la [récupération](../../src/solveur/post/dynamic_stress.py). Les décisions 0.3.0 bornées concernent seulement les entrées gelées identifiées dans la colonne bounded_030_only. Elles ne couvrent pas par extension toutes les géométries d'une famille. Aucune autre route n'a été exécutée.

## 2. L01 · un équilibre imparfait malgré une reprise identique

Au dernier pas du TET4 libre en UX, deux forces opposées d'environ 3,468 MN laissent **13,038516 nN** en binary64. La limite d'audit équivaut numériquement à 10 nN, le chargement libre étant nul. Le calcul rationnel exact donne **12,939051 nN**. L'erreur de la lecture finale est de 0,099465 nN. Environ 99,24 % du résidu natif est donc déjà présent dans l'état représenté. Les erreurs des produits et de l'addition finale prises isolément ne suffisent pas à expliquer le dépassement.

Les termes de formation du système effectif, de résolution et de récupération d'accélération se compensent partiellement. L'erreur rétrograde physique est de 1,866 × 10⁻¹⁵. Les récurrences binary64 redonnent les valeurs archivées sur les 999 transitions observables. Les 32 WARNING sont conservés avec leur dépassement de **30,385 %**. Aucune défaillance de la reprise ni faute de programmation n'est établie. La [décomposition exacte L01](L01_RESIDUAL_DIAGNOSTIC.md) distingue les deux séries publiques antérieures des sorties du run #49284142140.

![Forces opposées, résidus et décomposition du pas terminal L01](figures/l01.png)

## 3. J23 · prévol et appel natif

Le rejeu hors FEM de [l'archive J23](../../examples/j23_tet10_transient/README.md) a retrouvé les trois tableaux de référence avant l'assemblage. Les 28 membres du ZIP sont authentifiés. La console en acier de 2 × 0,1 × 0,1 m regroupe 768 TET10 droits, 1 377 nœuds, 81 appuis XYZ et 3 888 DDL libres. Les coordonnées, les connectivités et les sondes correspondent aux deux références. L'entrée utilise la charge publique de transfer.npz. La force archivée QF J13 diffère sur 36 composantes à hauteur de 8,882 × 10⁻¹⁶ N au maximum. Cette différence est conservée, sans ajustement du chargement. Les 32 faces quadratiques restituent exactement la charge de transfert, de crête 100 N selon +Z, de moment (5, −200, 0) N·m et d'impulsion 1 N·s.

Les milieux d'arêtes sont exacts et le déterminant minimal échantillonné vaut 1,5625 × 10⁻⁴ m³. Les 768 alertes de qualité des tétraèdres élancés sont maintenues. La masse de translation atteint 156 kg selon chaque axe. Les écarts relatifs de Frobenius avec le second assemblage par moments barycentriques valent **1,2373 × 10⁻¹⁵ pour K** et **1,0153 × 10⁻¹⁵ pour M**.

Le [catalogue Code_Aster 18.1.0](https://gitlab.com/codeaster/src/-/raw/18.1.0/catalo/cataelem/Elements/meca_3d.py#L1562) prescrit FPG5 et FPG15 pour MECA_TETRA10. Les formules de référence R3.01.01, édition v12, pp. 13–14 (voir aussi la [notice R3.01.01, édition v17](https://code-aster.org/doc/v17/manuals/man_r/r3/r3.01.01/index.html)) ont été vérifiées par intégration de monômes. La géométrie affine, E, ν et ρ constants rendent les intégrandes de raideur et masse polynomiaux de degrés 2 et 4. Hammer4 et Duffy d'ordre 5 de [QF](../../src/solveur/elements/solid/tet10.py) et les deux règles Aster conviennent dans ce cas. L'écart maximal relatif aux moments exacts est de 1,11 × 10⁻¹⁵. Le premier prévol avait inversé l'association des deux poids à radical de FPG15 dans le banc de lecture. Son rejet à 3,037 % a précédé tout assemblage. Les versions et les reçus restent disponibles.

L'appel public avec politique active a duré 248,51 s. Le Job a duré 253,03 s et atteint 935 096 320 octets de commit, avec un pic RSS échantillonné de 814 153 728 octets et zéro descendant en sortie. Le produit a utilisé SciPy, la factorisation creuse effective réutilisée sur 800 pas et aucun repli. La préparation, les contrôles et les relectures ne comportent aucune factorisation globale. Les trois seuils de contrôle dense (180, 200 et 256 DDL) sont inatteignables sur ces matrices. Les 800 triplets u,v,a et la copie terminale sont conservés.

## 4. Accord des historiques, sans décalage temporel

L'écart maximal de temps est de 1,388 × 10⁻¹⁷ s pour une limite de 10⁻¹² s. Les rapports utilisent la crête absolue de chaque sonde ou la crête de la norme euclidienne du vecteur de référence. Les différences sont orientées courant moins référence. La colonne RMS donne la racine de la moyenne des carrés de l'écart, en unités de la grandeur.

| Grandeur | Référence | Maximum absolu | RMS | Temps du maximum | Rapport à la crête |
|---|---|---:|---:|---:|---:|
| UZ mi-portée (m) | QF historique | 6,526 × 10⁻¹⁷ | 2,133 × 10⁻¹⁷ | 68,0 ms | 1,148 × 10⁻¹² |
| UZ mi-portée (m) | Code_Aster | 2,521 × 10⁻¹³ | 1,237 × 10⁻¹³ | 80,0 ms | 4,433 × 10⁻⁹ |
| UZ bout (m) | QF historique | 1,657 × 10⁻¹⁶ | 5,846 × 10⁻¹⁷ | 65,3 ms | 9,885 × 10⁻¹³ |
| UZ bout (m) | Code_Aster | 7,498 × 10⁻¹³ | 3,692 × 10⁻¹³ | 80,0 ms | 4,472 × 10⁻⁹ |
| Force (N) | QF historique | 9,745 × 10⁻⁹ | 3,912 × 10⁻⁹ | 67,2 ms | 4,688 × 10⁻¹¹ |
| Force (N) | Code_Aster | 8,118 × 10⁻⁷ | 3,962 × 10⁻⁷ | 78,4 ms | 3,905 × 10⁻⁹ |
| Moment en O (N·m) | QF historique | 9,589 × 10⁻¹⁰ | 4,166 × 10⁻¹⁰ | 78,4 ms | 3,515 × 10⁻¹² |
| Moment en O (N·m) | Code_Aster | 1,180 × 10⁻⁶ | 5,830 × 10⁻⁷ | 80,0 ms | 4,326 × 10⁻⁹ |

L'archive donne 2,51991 × 10⁻¹³ et 7,49680 × 10⁻¹³ m pour les deux maxima historiques QF/Code_Aster. Les crêtes courantes sont de 56,858 et 167,647 µm. Les maxima signés courant moins Aster sont négatifs aux deux sondes. Les limites prospectives sont 10⁻⁶ pour chaque sonde et 10⁻⁵ pour chaque vecteur. Les [comparaisons complètes](J23_COMPARISONS.csv) incluent les six composantes avec maxima signés et RMS. Les courbes en femtomètres et picomètres rendent visibles des écarts indiscernables à l'échelle de la réponse.

![Déplacements signés et différences aux deux sondes](figures/deplacements.png)

![Forces et moments de réaction en O aux 100 temps communs](figures/torseurs.png)

![Écarts signés entre torseurs au même instant](figures/ecarts_torseurs.png)

## 5. Équations du mouvement et travail

Le calcul a renvoyé un résultat exploitable sous le profil engineering, sans erreur bloquante. Les 770 avertissements d'audit se répartissent en 768 indicateurs de qualité, une synthèse de maillage et un résidu terminal. La portée tet10-transient-dynamic n'est pas déclarée prête par la politique installée.

| Mesure | Observation |
|---|---:|
| Résidu physique libre maximal ‖Ma+Ku−f‖₂ | 1,33150 × 10⁻⁷ N, pas 691 |
| Rapport maximal de garde par pas | 1,39114 × 10⁻⁸, limite 10⁻⁷ |
| Maximum relatif du système effectif | 7,39948 × 10⁻¹³ |
| Résidu libre terminal, f nul | **1,15971 × 10⁻⁸ N**, WARNING |
| Résidu libre terminal du QF historique | 1,12347 × 10⁻⁸ N, observation archivée |
| Défauts maximaux des identités intégrées u et v | 6,51 × 10⁻²² m et 1,73 × 10⁻¹⁸ m/s |
| Écart des récurrences binary64 de v et a | Zéro sur les 800 pas |
| Maximum de la résultante de f+R−Ma | 1,082 × 10⁻⁷ N |
| Maximum de son moment en O | 1,291 × 10⁻⁷ N·m |

Les réactions sont extraites uniquement aux appuis. Les DDL bloqués restent nuls. Les opérandes du prévol redonnent exactement les 800 normes libres et les énergies natives. Le torseur de f+R−Ma est séparé du torseur de f+R−Ma−Ku utilisé dans la comparaison J13. En arithmétique finie, l'action interne a une petite résultante. Sur les 100 temps communs, les maxima du second bilan sont 2,846 × 10⁻⁷ N et 3,975 × 10⁻⁷ N·m, contre 2,745 × 10⁻⁷ N et 3,941 × 10⁻⁷ N·m à l'origine. Le doublon terminal de J13 est identique et compté une seule fois. [Composantes et bilans aux mêmes instants](J23_BALANCE_CONTEXT.csv).

Un contre-calcul descriptif ajouté après la résolution a évalué exactement en rationnels les 3 888 lignes libres finales des matrices CSR du prévol. Ces matrices retrouvent terme à terme les forces natives finales. La norme des nombres représentés est **1,05188 × 10⁻⁸ N**. Le vecteur d'écart d'évaluation a pour norme 4,95914 × 10⁻⁹ N. Ces normes ne sont pas additives. Le terme croisé signé est −7,4354 × 10⁻¹⁹ N². Le WARNING persiste aussi dans cette lecture, sans transposer la proportion de 99,24 % de L01 à J23.

![Bilans dynamiques et rapports aux échelles de référence](figures/bilans.png)

La somme des énergies cinétique et de déformation culmine à 9,56367 mJ. Les travaux cumulés sont calculés séparément. La convention J13 interpole linéairement forces et vitesses puis intègre leur produit par Simpson. Le maximum de |E−W| vaut 1,55938 × 10⁻⁷ J, soit 1,63049 × 10⁻⁵ de la crête. Avec le travail discret Σ (fₙ+fₙ₋₁)·(uₙ−uₙ₋₁)/2, le maximum vaut 1,67957 × 10⁻¹¹ J, soit 1,75620 × 10⁻⁹. Pour un pas constant de Newmark moyen, Δu=Δt(vₙ+vₙ₋₁)/2. Le travail de Simpson diffère donc du travail discret de Δt Δf·Δv/12 par pas à l'arrondi près. L'écart historique reste visible. Aucun bilan n'est utilisé pour remplacer le contrôle natif.

![Énergies, deux conventions de travail et norme libre](figures/energie.png)

## 6. Limites et prochaine décision

**Temps.** Les [références historiques J13](J23_REFERENCE_CONTEXT.csv) incluent une réponse modale semi-discrète à M et K QF fixées. Avec la normalisation historique par la crête de poutre, les écarts maximaux du calcul courant valent 0,06554 % à mi-portée et 0,04524 % au bout. Une seule grille de 0,1 ms ne permet pas de mesurer un ordre. Les [vitesses et accélérations](J23_KINEMATIC_CONTEXT.csv) sont comparées à QF historique. Les séries équivalentes de Code_Aster ainsi que ses énergies et ses résidus complets ne sont pas acquis dans les observations comparables.

**Espace.** La référence de poutre Euler–Bernoulli à 64 modes donne des différences maximales de 10,948 % et 10,488 % rapportées à ses propres crêtes. Elle omet notamment cisaillement, inertie rotatoire et couche tridimensionnelle d'encastrement. Ces écarts mélangent modèle et discrétisation. La concordance de deux solveurs sur le même TET10 ne borne pas l'erreur par rapport au solide continu et ne constitue aucune validation physique expérimentale.

**Décision.** Conserver les WARNING et la qualification existante. Le premier jalon proposé est une vérification d'un mode simple et d'un doublet sur un système discret connu. [La feuille de route L03-B](ROADMAP_L03_B.md) précise les calculs minimaux et leurs préconditions. Aucune de ces campagnes n'a été lancée.
