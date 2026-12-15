# L02-B4c · Méthodes de lecture

## Traçabilité

La branche de recherche part de 451b6e124701248142513a3226d949123c7c0b9d sur 0.3.0. Les identités Git, ZIP, wheels et modules sont dans [execution.json](execution.json) et [PROVENANCE.json](PROVENANCE.json). Les objets de B4b sont consultés hors produit. La branche ne dépend pas du contenu produit de la PR #200.

| Objet historique | Révision ou empreinte |
|---|---|
| B4 · #193 | 9b42c0659ed2922c2ce07d22b9ddc0316b67cffd |
| B4a · #197 | 824a450b40c9bfb6e297783ea2be4abb373fd016 |
| B4b · #200 | eb74dff1184d3f1d2af7645fa0c63a6c048891d8 |
| B4b synchronisée | 4a8e2f90cba1cd23b87fbdca4ee1889f06369b92 |
| Produit B2a | 0bf5612c2a99108897b9654d5383bd568d784457 |
| Wheel K₀ | ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39 |
| Produit B4b | a334b82235fde9315cbe4e9a9be98cfd1b4004b7 |
| Wheel K₁ | c7a7c688ff05f939e3b6b05aa977e1b3552660ba1447eca0401dd39c11430176 |

Le lecteur [inputs.py](inputs.py) compare les manifestes des ZIP, les octets entre archives, le modèle, les états, les opérandes, les extractions natives et les six modules des wheels avec Git. Il ne substitue aucune version installée. Les découpages publics des états natifs conservent les empreintes des fichiers complets, statuts, contrôles d’équilibre, repères et DDL. Les objets complets sont dans la livraison Owner. Les conventions continues de B5a sont lues au commit 54d844d3654759026ace03508d5db586992af06e.

Le [protocole](PROTOCOL.md) précède les mesures au commit 92a4ef92d3bddfe2f48eb0bc7ae6f9b90f4cc73f. Le premier gel des entrées et lecteurs est 67590df8b05732ac8b4f2ca13350e642448600bc. Les corrections instrumentales ont été gelées avant reprise. La [liste finale](freeze.json) est celle du commit f53bdab1b05e943586fe6519c44fecd2ee5a80ea. La lecture complémentaire des cordes, des produits croisés rigide-déformant et des angles entre espaces est descriptive. Elle n’introduit aucun critère rétrospectif.

## Lecteur principal

Python 3.13.1, NumPy 2.2.6, SciPy 1.15.2, OpenBLAS 0.3.29 et 0.3.28 à un fil. Installation dédiée depuis [les versions figées](requirements-windows.txt). Le lecteur charge seulement constants, material et element extraits de chaque wheel dans deux espaces distincts. Aucune entrée API publique. Des contrôles d’égalité vérifient les translations, rotations, charges, contraintes, axes, projections, blocs et DDL. Les matrices globales et réduites restent creuses. Les calculs denses portent sur les éléments, les ajustements à six inconnues et les petits espaces de Ritz.

1. [study.py](study.py) et [mechanics.py](mechanics.py) reconstruisent les quatre opérateurs constitutifs élémentaires avec les quadratures d’origine. E vaut 199,9479615 GPa, ν vaut 0,22 et t vaut 8,128 mm. Le coefficient de cisaillement vaut 5/6. Les 30 premiers DDL sont bloqués. La résultante de 4,4482216152605 N est répartie sur les cinq derniers nœuds. Les travaux, torseurs, réactions, énergies et écarts de rigidité sont recalculés aux DDL enregistrés. La symétrisation native de la réduction est distinguée de la restriction brute.
2. [traces.py](traces.py) examine les 188 arêtes transversales et 144 longitudinales. Les colonnes e et g se rapportent aux deux facettes dans l’ordre de [EDGE_GEOMETRY.csv](EDGE_GEOMETRY.csv). Le paramètre s suit l’index nodal croissant. Cinq abscisses et huit lectures donnent 13 280 enregistrements. Les indicateurs tangentiels sont évalués dans le même support physique. Les composantes locales de rotation normale sont également conservées.
3. Les 768 voisinages comprennent 192 facettes, 332 paires, 141 fenêtres 2×2, 48 bandes transversales, 47 bandes doubles, quatre couloirs longitudinaux et quatre quarts. Les 49 sections donnent aussi des rotations ajustées dans le repère continu. L’action rigide est rapportée au produit de la norme du mouvement homogénéisé et de la somme des normes de Frobenius des rigidités homogénéisées du voisinage. Sur ces supports, le pic rotationnel passe de 1,4822 × 10⁻³ à 5,67 × 10⁻¹⁷ au plus. Les translations restent sous 9,02 × 10⁻¹⁷. Ce rapport diffère des mesures élémentaires B4b sur 14 géométries.
4. Les actions nodales de perçage sont comparées à l’intégration des travaux virtuels. La décomposition pondérée sépare moyenne et fluctuation. Les regroupements par bande, pied, bord et quarts ne sont additionnés que s’ils forment une partition. [report.py](report.py) produit les diagnostics complémentaires. [spectral.py](spectral.py) conserve le nombre exact de produits, les sondes et les résidus.
5. [independent.py](independent.py) repart des tableaux des archives sans importer QF ni le premier lecteur. Il réécrit géométrie, produits vectoriels, fonctions de forme, cisaillement lié, rigidités, assemblage, bilans et ajustements. Il relit aussi les vecteurs de Ritz par actions élémentaires. Le [reçu](review.json) donne des écarts maximaux de 1,88 × 10⁻¹⁵ pour les matrices, 6,84 × 10⁻¹¹ pour l’attribution, 1,06 × 10⁻¹⁰ pour les énergies de voisinage et 2,49 × 10⁻¹⁰ pour les 52 quotients. Les 13 280 traces, 6 144 ajustements avec opérateur et 6 144 points de perçage sont contrôlés. Indépendance d’implémentation et de processus uniquement.

## Incidents conservés

Le premier lecteur a demandé l’égalité exacte de la restriction libre brute avec la matrice réduite stockée. La réduction historique utilise (Kff + Kffᵀ)/2. Le défaut relatif brut atteint 2,3421 × 10⁻¹⁷. Le commit a78604d06b08746161ccc15fa9b1b5849393e182 vérifie la réduction native et conserve les deux lectures. Le reçu study reste en échec.

La lecture study-checked s’est arrêtée sur une vérification additionnelle à l’échelle de l’énergie locale. La contraction directe de grands termes presque compensés dépasse 10⁻⁸ localement sur 15 couples voisinage-champ parmi 3 072. Maximum 3,245 × 10⁻⁸ local et 8,96 × 10⁻¹¹ sur l’énergie totale. Le gel final conserve ces contractions et recalcule la forme bilinéaire en déformations aux points de Gauss, avant sommation. Le même seuil local est satisfait avec un maximum de 7,29 × 10⁻¹³. Voir [ROUNDING.csv](ROUNDING.csv), [versions antérieures](incidents/) et les deux journaux d’erreur. Le seuil global initial reste 10⁻⁸.

La lecture réussie porte le reçu study-stable et le dossier study. Le premier dessin a été conservé localement avant déplacement d’une légende, la série publiée porte le reçu figures-final. Le script report exécuté est conservé dans incidents, la copie de lecture omet un import inutilisé. Ces opérations n’ont recalculé aucune réponse mécanique.
