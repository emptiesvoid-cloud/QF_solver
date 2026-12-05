# Port expérimental TET10 F36 pour 0.3.0

## Provenance et périmètre du port

Base distante vérifiée directement sur origin/0.3.0, à
`47767e67ff996c94ef81adf67874fce26f071d6e`. La branche isolée
`emptiesvoids-cloud/f36-tet10-experimental-port` part de cette tête.
Le noyau utilisé pour la campagne F36 finale est identifié par
`36cd75a3c828a8b243073485601088c5e24b6db4`.

| Composant | Origine de recherche | Port produit |
|---|---|---|
| Supervision exacte | `bb5536f9` | Profil explicite `f36_hammer4` après le garde historique, limité à TET10/Hammer4 et à Newton géométrique à pas fixes avec SciPy sans raffinement direct |
| Déplacements, Newton, assemblage | `d66b81bd`, `59ea186f` | Opt-in `experimental_tet10_compensated_update`, même opérateur mécanique évalué sur les différences locales high/low, promotion et restauration des deux mots |
| Prédicteur | `012db5f1`, état de référence `36cd75a3` | Prédiction sécante détachée, à partir de deux états acceptés distincts et de leurs charges effectives |
| Transitions | Schéma de recherche `36cd75a3` | Schéma versionné par segment, validation contre les modèles sources et le modèle cible, grille paramétrable |

Le lot produit se limite aux composants ci-dessus et à leurs tests.
La politique Owner, les budgets entre appels, les ledgers, les préflights,
les workers, l’adaptation des pas et la sélection du prédécesseur relèvent
du contrôleur externe. Les identifiants de campagne, numéros d’étape et
empreintes propres à un essai sont fournis comme données.

## API expérimentale et garde-fous

Activation de la compensation par `experimental_tet10_compensated_update:
true`. Sans cette activation, la route conserve le chemin binary64.
Le périmètre est le calcul statique géométrique TET10 à pas fixes, sans
contact ni historique constitutif. Le solveur attend des DDL imposés nuls
et des forces nodales mortes. À la recherche linéaire, le déplacement
d’essai est détaché. La promotion conserve le mot bas avant l’assemblage
suivant. L’énergie, les forces, la tangente, les champs et les contrôles
de déterminant utilisent les différences locales de la paire.

Le résultat public `displacements` contient le mot haut pour conserver
l’API vectorielle. Le tableau `solver.tet10_displacement_low_v1` et le
checkpoint complet donnent accès au mot bas. Un export du seul
`displacements` est une projection binary64, impropre à restaurer
exactement un état compensé.

Pour le profil exact, choisir explicitement
`experimental_newton_exact_residual: true` et
`experimental_newton_exact_residual_profile: "f36_hammer4"`. La valeur
par défaut reste huit contrôles par appel lorsque l’option exacte est
activée, avec un maximum explicite de 48. Les limites standard restent
4 096 DDL et 300 000 termes. Le profil F36 borne les entrées à
12 000 DDL, 1 000 000 de termes, 512 termes par ligne et 16 Mio
de tableaux. Le watchdog du parent est de 20 s par contrôle et la
surveillance de l’enfant échantillonne le RSS avec un seuil de 192 Mio.
Le noyau exact dispose d’un plafond interne de 30 s. La mesure RSS
échantillonnée est une surveillance. Le profil ne réserve aucun budget
au niveau d’une campagne.

Le garde linéaire au seuil historique de 1e-7 s’exécute en premier.
Seul un rejet de borne éligible déclenche le vérificateur de ces mêmes
valeurs A, b et x. Le PASS exact y complète le verdict historique, qui
reste enregistré séparément. Échec, dépassement, entrée modifiée,
réponse invalide ou absence de psutil laissent le refus en vigueur.
La tolérance Newton reste celle du modèle, 1e-9 pour F36.

## Reprise et compatibilité

Pour un segment générique, renseigner `experimental_secant_predictor:
true`, activer l’option exacte et la compensation, fixer
`experimental_pause_after_accepted_increments: 1`,
`checkpoint_interval: 1` et `checkpoint_keep_steps: true`. Fixer
`restart_from` au checkpoint courant et `checkpoint_path` dans un
répertoire dédié distinct des sources.

La valeur de `experimental_fixed_path_extension` est un objet strict
contenant les champs suivants.

| Champ | Sens |
|---|---|
| `schema` | `qf-tet10-compensated-transition/v1` |
| `predecessor_step`, `start_step`, `target_step`, `campaign_target_step` | Entiers ordonnés. La charge appliquée au vecteur nominal vaut étape divisée par `load_increments`, qui reste le dénominateur de référence du modèle |
| `checkpoint_sha256` | Empreinte de `restart_from` |
| `predecessor_checkpoint_path`, `predecessor_checkpoint_sha256` | Chemin et empreinte de l’état précédent sélectionné |
| `source_model`, `predecessor_model` | Objets `{path, sha256}` des modèles exacts ayant produit ces checkpoints |
| `allow_binary64_promotion` | Booléen explicite. Autorise l’ajout d’un mot bas nul à un état historique stateless complet et attesté |

Les deux NPZ sont vérifiés avec leurs modèles sources, les identités
composantes et la marque d’acceptation. Le modèle cible doit conserver
le maillage, la formulation, les charges, les appuis et les paramètres
de calcul, à l’exception des options opérationnelles de reprise,
d’activation de la paire et du plafond exact par appel. La charge
déclarée doit correspondre à la charge stockée. Une borne de segment
inférieure à la cible de campagne donne `PAUSED`. Seule la borne finale
peut donner `CONVERGED`. La réservation et la preuve d’admissibilité
du prédécesseur à l’échelle de la campagne appartiennent au contrôleur.

Le format NPZ v2 existant conserve les deux mots via le composant de
continuation versionné `tet10_displacement_low_v1`. Une paire
incomplète, non finie, non normalisée ou incompatible avec les appuis
est refusée. Les modèles C24 intégrés et leurs checkpoints binary64
conservent leurs chemins existants. Un modèle historique de recherche
sert à vérifier son NPZ, puis le contrôleur construit la nouvelle demande
au format générique. Les vieux checkpoints v1 restent consultables
avec l’API historique de lecture seule.

## Vérifications du port sans résolution FEM

La sélection finale comporte 140 tests réussis. Deux tests de résolution
FEM du module de régression d’état ont été explicitement écartés.

Les tests ciblés couvrent les routes refusées, l’absence de psutil,
la fenêtre de ressources, les identités de réponse, l’expiration et
l’interruption, les budgets, le rollback, les DDL, les écarts de pas,
les formats v1/v2, la promotion high/low et la reprise avec charge
absolue. Les tests de parcours Newton utilisent des opérateurs
algébriques. Les tests de forces, tangentes et champs élémentaires
utilisent le véritable noyau TET10, y compris les perturbations par
différences finies. Le vérificateur exact est exécuté dans un vrai
processus enfant sur des matrices synthétiques. Le test installé
exerce un aller-retour NPZ avec mot bas non nul.

Aucun problème aux limites n’a été résolu. Six états historiques ont
été relus avec leur modèle d’origine, puis évalués à déplacement fixé
avec le candidat. Les deux mots et les forces internes F36 reproduisent
les tableaux capturés bit pour bit. La tangente terminale F36 reproduit
la matrice de l’audit d’opérateurs, avec zéro terme d’écart. Les trois
vecteurs C24 correspondent aux déplacements archivés. L’écart maximal
des réactions d’appui au terminal C24 est de 0 N.

| Témoin et état | Résidu relatif restauré | Mot haut seul avec opérateur compensé | min(det(F)) échantillonné |
|---|---:|---:|---:|
| C24 3780 | 1,9871e-9 | — | 0,987432 |
| C24 4680 | 1,8303e-9 | — | 0,984774 |
| C24 5760 | 7,1212e-10 | — | 0,981797 |
| F36 1630 | 6,8075e-11 | 1,3614e-9 | 0,991016 |
| F36 3745 | 5,3312e-11 | 1,0994e-9 | 0,980946 |
| F36 3768 | 5,1890e-11 | 1,0849e-9 | 0,980849 |

La restauration F36 3598/3745 vers la transition 3768 donne un rapport
sécant de 0,156462585034 et un prédicteur dont le mot bas est non nul.
Le triplet F36 de première correction (10 584 DDL, 753 342 termes)
reproduit `REJECTED_BOUND` avec une borne de 1,731545615522855e-6.
L’écart numérique avec la borne archivée est de l’ordre de 1e-21.
Le profil standard répond `INCONCLUSIVE` à la limite d’entrée.
Le profil F36 répond `PASS` à 7,63474340696e-9, avec environ 3,65 s
supervisées et 119,5 Mio de RSS enfant échantillonnée.

Empreintes SHA-256 des preuves principales.

| Artefact | SHA-256 |
|---|---|
| Checkpoint C24 5760 | `1db633023ca389505658cb68aaa272acd00c710d36e34f6c1ff8af3b149fd5f4` |
| Checkpoint F36 3768 | `31b6c7d2e949df91813b7292da723945a7fe20cf753d80ac00cd77bd40256ffb` |
| NPZ accepté F36 3768 | `cf0eee8adb4c9c22083197955a87359d1bb800fc5e533f0da3bf33ecf7f90d14` |
| Tangente F36 terminale de référence | `07fcb22f92b3a03fe4a198a1b4a331dae846eaeaa280f88924a65fac1506639a` |
| Système et candidat de la première correction F36 | `fe0500736eaa55b65a66238057038d9d4163bdb316d1033d81b073149495d868` |
| Résultats compacts du rejeu local | `97826952db792cea7e213c3260ef4daf70dab5687581741a5a7b492d76fe97b9` |

## Portée des preuves croisées

- **C24, QF et DOLFINx, Hammer4.** Résolutions du même problème
  discret comparées sur 471 charges communes. Écart maximal de
  déplacement par composante de 1,54e-12 m. Le bloc historique C24
  à p = 0,3375 conserve son verdict officiel et son rejeu séparé.
  Rapport `c24-dolfinx-hammer4-p150.md`, SHA-256
  `10c4558bef0bf8412bc1bf8170ded8d3eb9a4dc2ef15c8b3c0caba99258b2792`.
- **F36, QF et DOLFINx, Hammer4.** Accord d’opérateurs à déplacement
  terminal binary64 fixé, avec 5,49e-11 relatif L2 sur la force globale
  et 1,85e-14 relatif de Frobenius sur la tangente. La résolution
  indépendante DOLFINx a accepté 11 charges et s’est arrêtée à la 12e,
  avec un résidu libre de 1,08434e-9 N pour un seuil de 1e-9 N.
  Rapport de diagnostic SHA-256
  `ba8a00fa88060cbaddafcaaafe740c73d5c1f02a85ce2ed00390e185331bda18`.
- **F36, QF et Code_Aster 18.1.0.** Code_Aster a convergé sur les 56
  charges depuis zéro. Il utilise FPG5 et ses propres normes de
  convergence. L’écart de moyenne en bout atteint +2,044 µm et l’écart
  relatif L2 volumique des contraintes de Cauchy, mesuré aux points
  communs Hammer4, vaut 0,02679 %. Rapport SHA-256
  `90b0dd46e9ae7a3f90a95db0b8564457d2f11a893a57892b9f2ccd1d04a4e752`.
  [Catalogue TETRA10 18.1.0](https://gitlab.com/codeaster/src/-/raw/18.1.0/catalo/cataelem/Elements/meca_3d.py)
- **F36 QF, bloc final.** La campagne de recherche a atteint p = 1,5
  avec l’opérateur qui emploie les deux mots. Les 74 corrections des
  19 derniers incréments ont passé le garde historique, avec contrôle
  exact `NOT_RUN`. Le profil exact a une preuve distincte sur des
  rejets ponctuels. Les bilans QF réévalués utilisent son opérateur.

## Matrice prospective de qualification

Geler les entrées physiques, le chemin, les deux options numériques,
le budget exact, les normes, les emplacements et l’arrêt avant chaque
résolution. Comparer les variantes binary64 et high/low au même
problème discret, ainsi que l’état restauré et l’état accepté en
mémoire. Archiver le résidu libre au seuil contractuel, les réactions,
le travail et l’énergie, le signe et la localisation des écarts. Les
champs sont comparés aux mêmes points physiques avec poids de référence,
norme de Frobenius et convention Cauchy ou PK2 déclarée. Les minima de
det(F) sont rapportés avec leur règle d’échantillonnage.

| Modèle | Référence à figer | Observables et critères à vérifier |
|---|---|---|
| Traction d’un prisme à côtés libres, ν = 0 | Saint-Venant–Kirchhoff homogène avec étirement s > 1, P11 = E s(s²−1)/2, énergie volumique E(s²−1)²/8. Charge nominale nodale cohérente et contraintes minimales supprimant les modes rigides | Allongement, contraintes, résultante, énergie, det(F) = s et tangente analytique par dérivation. Écarts évalués par rapport aux erreurs calculées du témoin analytique et au résidu certifié |
| Flexion en porte-à-faux | C24 Hammer4 de référence pour l’identité discrète. F36 Code_Aster FPG5 pour le contraste indépendant à quadrature distincte | Courbes, flèche surfacique, moment de réaction, énergie et contraintes. Appariement aux charges communes, vérification du moment en configuration déformée pour la force morte |
| Torsion d’une barre encastrée sous couples nodaux morts | StVK indépendant dérivé de l’énergie UFL/DOLFINx avec les mêmes points et poids Hammer4. Cas de faible torsion pour la pente linéaire de référence, série indépendante de maillages pour la torsion finie | Couple, angle de section, gauchissement, énergie et contraintes de cisaillement. Vérifier la résultante nulle des couples appliqués, le bilan de moment et la sensibilité aux appuis |
| TET10 distordu droit, puis géométrie à milieux d’arête déplacés | Patch affine StVK à F constant sous tractions cohérentes. Témoin non affine sur la même géométrie avec opérateur indépendant, d’abord Hammer4 puis intégration enrichie | Écart des champs à la solution affine, consistance de la tangente, jacobien de référence et det(F) échantillonnés. Rejeter une orientation invalide et mesurer séparément l’écart lié à l’intégration |

Le banc UFL doit employer l’énergie StVK et différencier cette énergie
pour ses forces et sa tangente. La documentation illustre cette méthode
avec une autre loi matériau. [DOLFINx, dérivation de la forme hyperélastique](https://docs.fenicsproject.org/dolfinx/v0.10.0/cpp/demos/demo_hyperelasticity.html)

Les critères d’arrêt Newton et du garde sont ceux du contrat existant.
Pour l’identité discrète, dériver les limites de comparaison des
résidus des deux opérateurs, de la sensibilité locale et de l’erreur
d’évaluation de la référence. Pour les références à quadratures ou
maillages différents, chiffrer avant jugement la sensibilité de la
référence au raffinement et à l’intégration. Les écarts historiques
C24/F36 servent à documenter les mesures et la conception des futurs
témoins. Les limites numériques de qualification restent à fixer pour
chaque observable à partir de cette incertitude et du besoin mécanique.

## Décision

Candidat recommandé pour revue d’intégration expérimentale locale, avec
activation explicite. Le rejeu démontre la continuité des données F36
et C24 aux états contrôlés, et les doubles exercent les chemins de
réussite et de refus de l’API portée. La campagne F36 réussie reste
attribuée au code de recherche exécuté. La matrice prospective doit
être réalisée sur une version produit gelée avant une qualification
élargie.
