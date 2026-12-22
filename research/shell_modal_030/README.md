> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# Qualification des trois routes dynamiques ouvertes

Base distante observée `de837f9460bcdd0dccd3469935832b40723ea299`. Revue pilotée par Astra, avec deux contre-vérifications Sol distinctes. Le dossier contient les rejeux et la préparation scientifique. Le registre produit et les décisions historiques conservent leurs identités.

## Matrice de décision

| Route plane isotrope sur 0.3.0 | Preuve transférable | Écart mesuré ou critère ouvert | Portée défendable |
|---|---|---|---|
| MITC4, masse cohérente, `modal/eigh`, console WP13 16×4, 4 modes | Quatre digests globaux et réduits reproduits. Appuis, condensation, fréquences, formes, Gram et résidus vérifiés sur les modes archivés. | Mode 1 à 2,63166229e−8 contre 1e−8. Modes 2 à 4 à 1,379e−9, 9,948e−10 et 2,635e−10. La route stricte actuelle rencontre aussi `dimension_budget`. | `KEEP_EXPERIMENTAL` pour WP13 et `EXPERIMENTAL_ROUTE` au préflight public. Premier mode de flexion corrélé à la poutre élancée. |
| MITC3+, `modal/eigh`, console DKT-026 24×6 | Géométrie, propriétés et appuis traçables. L’Owner historique rapporte 0,673329 % sur les fréquences au niveau fin. | Fréquences seules et agrégat historique insuffisants pour rejouer l’appariement de formes indépendantes. Les modes QF du contrôle interne emploient son propre opérateur. | Décision historique bornée conservée. WP04 maintient la combinaison expérimentale. La comparaison intersolveurs des formes reste ouverte. |
| MITC3+, `transient_dynamic/newmark`, même console | Géométrie et répartition de la charge vérifiables. Au niveau fin le dossier DKT-026 rapporte 0,174158 % sur le déplacement moyen. Le contrôle temporel interne est distinct. | Aucun couple complet de séries signées portant les temps physiques des deux solveurs retrouvé pour cette preuve. L’ancien export d’indices et le rapprochement par longueur ne permettent pas de vérifier la phase. | Même portée historique, route expérimentale sur 0.3.0. Une comparaison par instant et par sonde est préparée. |

Le témoin harmonique public `MITC3-FRF-030-24x6` conserve sa décision `QUALIFIED_BOUNDED` sur les quatre points et le garde exact activé. Sa topologie a servi au contrôle de transfert MITC3. Ses réponses forcées en fréquence ne fournissent ni des modes spatiaux indépendants ni un historique Newmark.

## Cause du dépassement MITC4

Le premier mode porte sur 85 nœuds, 510 DDL globaux, 30 DDL encastrés, 80 rotations de perçage sans masse condensées et 400 équations retenues. Sur ces équations les deux matrices reconstruites sont symétriques et leurs coefficients ont les empreintes exactes de WP13. Au numérateur la norme vaut 1,9012365562e−5 et le dénominateur vaut 722,447011616. Le critère WP13 emploie la norme 2 de `Kφ−λMφ` divisée par `max(||Kφ||, |λ| ||Mφ||, 1)`. Le contrôle d’acceptation a aussi été réécrit en fractions exactes sur les valeurs binaires stockées, en comparant les carrés.

| Vérification sur le premier mode | Résultat |
|---|---:|
| Même produit creux que le calcul historique | 2,6317020430528298e−8 |
| Produit dense double précision | 2,631688525516191e−8 |
| Produits à 70 chiffres, confirmés par fractions exactes | 2,6316622889354633e−8 |
| Norme de l’erreur vectorielle du produit dense `Kφ`, rapportée au dénominateur | 1,75615e−10 |
| Borne inférieure du résidu pour tout λ, avec ce vecteur fixé | 2,63039e−8 |
| Paire dense de comparaison archivée, même opérateur, évaluation à 70 chiffres | 3,20655e−8 |

Le vecteur restitué explique le dépassement sur les coefficients représentés. L’identité de l’opérateur exclut une dérive de transfert. La précision du dernier produit et la correction de la seule valeur propre ne suffisent pas. Le couplage entre translations en plan et flexion est exactement nul dans les deux matrices réduites. La composante en plan du vecteur représente 1,46e−13 de sa norme. Elle produit 64,15 % de la norme résiduelle au carré. La mise à zéro diagnostique de cette composante donne encore 1,576e−8. La projection supplémentaire sur la symétrie du mode donne 1,243e−8. Ces deux manipulations localisent le défaut sans changer la paire jugée. Les traces ne distinguent pas une étape LAPACK particulière et ne mesurent pas l’erreur de discrétisation de l’opérateur continu.

Le solveur modal et des fichiers d’assemblage diffèrent entre le producteur `eb027850` et la base. Le réducteur `dynamic_reduction.py`, les sources du répertoire élémentaire MITC4 et le constructeur WP13 sont identiques dans Git. Le contrôle des quatre matrices établit le transfert de l’opérateur pour ce modèle. Sur la base actuelle, le préflight de compatibilité renvoie `EXPERIMENTAL_ROUTE` et le précontrôle du validateur exact renvoie `dimension_budget` (400 coordonnées, plafond 128). Le paramètre interne historique du modèle est `modal_residual_failure_tolerance=1e−6`. Le gate scientifique WP13 reste à 1e−8.

## Références mécaniques et appariement

| Mode 16×4 | Fréquence QF, Hz | Référence analytique, Hz | Écart relatif à la référence | MAC du champ UZ aux nœuds |
|---:|---:|---:|---:|---:|
| 1, flexion 1 | 8,33936 | 8,22522 | +1,388 % | 0,999979 |
| 2, flexion 2 | 52,65787 | 51,54656 | +2,156 % | 0,999717 |
| 3, torsion 1 | 82,87713 | 78,84575 | +5,113 % | 0,997837 |
| 4, flexion 3 | 150,34862 | 144,33186 | +4,169 % | 0,998647 |

L’appariement maximise le MAC nodal UZ sur la matrice complète. Euler–Bernoulli fournit les trois formes de flexion. Pour la torsion, l’approximation de barre mince uniforme utilise `J ≈ bt³/3`, l’inertie polaire de section et le champ `UZ ∝ y sin(πx/2L)`. Ces modèles 1D ignorent les effets de largeur et de bord de la coque. Seuls la fréquence et le MAC de la **première flexion** relèvent des critères analytiques WP13. Les trois autres lignes caractérisent l’écart à ces limites mécaniques.

Les quatre modes de la console sont séparés. L’appariement massique au second jeu de vecteurs WP13 conserve les quatre identités et l’angle principal maximal des deux sous-espaces vaut 5,62e−11 rad. Cette comparaison partage K et M. Sur une plaque carrée réellement quasi dégénérée, le checkpoint indépendant J5B 16×16 donne 122,752199851 et 122,752199853 Hz face à 121,016809820 Hz pour le doublet analytique de Navier. Les quatre MAC individuels se partagent entre 0,4953 et 0,5047, tandis que le carré du plus petit cosinus principal atteint 0,9999999232. Le doublet représente le bon sous-espace dans une base tournée. Le lot J5B `j5b-6bb4e32988af` garde son statut `INCONCLUSIVE`. Sa plaque simplement appuyée est un contrôle distinct de la console.

## Un seul calcul à soumettre

**MITC4-MODAL-030-16x4-REFINE1** éprouve sur le même opérateur le raffinement inverse/Rayleigh existant avec `modal_eigenpair_refinement_iterations=1`. Une extraction de quatre modes comprend alors quatre systèmes décalés internes. Le bras de référence relit WP13. Budget proposé de 180 s, 2 Gio de RSS surveillée, 64 Mio d’archive, quatre processus, une tentative, zéro retry. Le dossier contient le nodeid, les identités de source, de modèle et d’environnement, les critères, le comparateur et les conditions d’arrêt. Le double a exercé la capture avant/après, la propagation du rejet natif et la détection d’une discordance sur les modes relus. La collecte pytest a identifié un seul nodeid.

L’inscription physique et le préflight officiel du lanceur restent à faire après mandat d’exécution. Le témoin conserve la politique stricte. Un refus natif de budget peut laisser les paires et l’exception archivées. Le comparateur vérifie alors les 4 paires contre cette sortie native et évalue séparément le critère mécanique. Une réussite locale du raffinement ne tranche ni les autres maillages ni la qualification publique. [Manifeste prospectif](trial_manifest.json)

Les deux préparations MITC3 sont en réserve. Leurs critères prospectifs, leurs jeux d’entrée générables, les limites des sources indépendantes et les observables sont détaillés dans le [dossier MITC3](mitc3/README.md). La [contre-vérification Sol du MITC4](mitc4/contre_verification_wp13_08.md) donne les quatre empreintes des matrices, les deux producteurs historiques et le contrôle de tous les niveaux de maillage.

## Rejeux locaux hors résolution

Depuis la racine du worktree, avec Python 3.13.1, NumPy 2.2.6 et SciPy 1.15.2, utiliser un chemin de sortie neuf pour l’export NPZ. Le premier script vérifie les archives puis reconstruit uniquement les opérateurs 16×4 pour appliquer les modes stockés.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -B research/shell_modal_030/mitc4/replay_wp13_08.py --export-operators "$env:TEMP/mitc4-modal-16x4-rejeu.npz"
python -B -m research.shell_modal_030.assess_trial --historical-operators "$env:TEMP/mitc4-modal-16x4-rejeu.npz"
python -B research/shell_modal_030/equation_partition.py "$env:TEMP/mitc4-modal-16x4-rejeu.npz"
python -B research/shell_modal_030/beam_reference.py
python -B research/shell_modal_030/beam_reference.py --j5b [LOCAL_PATH_WITHHELD_001]
python -B research/shell_modal_030/mitc3/offline_reference.py audit
python -B -m research.shell_modal_030.trial_double "$env:TEMP/mitc4-modal-16x4-rejeu.npz"
```
