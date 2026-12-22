> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../../docs/evidence/g03_public_projection/NOTICE.md).

# Témoin expérimental MITC3 modal 24×6

Sur la console isotrope plane de R2 `dev-e96b4a59bec7`, le modèle chargé doit
correspondre à l’empreinte gelée avec pour seul ajout
`experimental_exact_mitc3_modal_guard=true`. Le parcours est `modal/eigh`,
avec sept paires (six modes cibles et le mode de garde), zéro raffinement
et le seuil natif par défaut. Le garde vérifie aussi les deux empreintes
des buffers CSR réduits, en conservant l’ordre des entrées, les zéros
explicites et les répétitions. Tout changement des buffers numériques
retourne `INCONCLUSIVE`. Le modèle avec cette option reste
`EXPERIMENTAL_ROUTE`. Sans l’option, le plafond général de 128
coordonnées s’applique.

## Rejeu et limites

Le calcul partage l’arithmétique dyadique exacte du témoin MITC4. Il
compare, sur les coefficients binary64 représentés,
`||Kφ − λMφ||₂² ≤ t² max(||Kφ||₂², ||λMφ||₂²)`, avec
`t = 1e-7` (`0x1.ad7f29abcaf48p-24`). L’égalité passe.
Une référence nulle produit `INCONCLUSIVE`. Les sept rapports au carré
concordent exactement avec l’oracle rationnel indépendant du lot R2.
Le maximum (mode 1) est `4,42886362794e-8`. La comparaison mécanique de
R2 avec Code_Aster reste attachée à son exécution d’origine.

| Mesure hors FEM | Valeur observée | Borne proposée |
|---|---:|---:|
| Coordonnées et paires | 840 × 7 | 840 × 7 |
| Termes CSR K + M | 122 372 + 13 584 | 140 000 |
| Travail arithmétique estimé pour les paires | 1 962 205 | 2 100 000 |
| Plus grand entier contrôlé | 652 bits | 1 024 bits |
| Temps total du garde, sept répétitions | 0,542 à 0,585 s par modèle | 5 s |
| Mémoire de travail estimée | 74 757 280 octets | 80 Mio |

L’estimation de travail compte `7 × (2 × termes + 10 × 840 + 3)`.
Elle décrit les produits, décalages et accumulations dominants sur les
paires. La préparation des coefficients est bornée par les dimensions et
les termes CSR et vérifie aussi l’échéance. Le pic d’augmentation RSS
échantillonné est de 14,65 Mio, avec un pic total de 131,42 Mio dans le
processus de rejeu. L’estimation mémoire s’applique aux allocations
du garde hors entrées, et l’échéance est contrôlée à des points de
passage. Ce sont des contrôles logiciels coopératifs. Le rejeu couvre
l’épuisement de chaque borne, y compris une échéance après le premier
mode. Un budget épuisé donne `INCONCLUSIVE` sans décision partielle.

La CLI et l’API installées ont reçu les opérandes R2 via des adaptateurs
de rejeu qui remplacent l’assemblage, la réduction, la résolution des
paires et l’audit d’élément. Le chargement du JSON, les contrôles de portée,
le routage et l’évaluation du garde sont ceux de la wheel. Les deux
parcours donnent la même décision sur les sept paires et refusent les
variantes d’entrée testées avant assemblage. Les essais distinguent aussi
les opérateurs modifiés, les paires invalides et le budget épuisé.

## Reproduction hors FEM

Depuis un dossier hors checkout et vide pour les nouveaux résultats,
avec la wheel candidate installée dans le venv utilisé par la commande :

```powershell
$python = '[LOCAL_PATH_WITHHELD_001]'
$replay = '[LOCAL_PATH_WITHHELD_002]'
$zip = '[LOCAL_PATH_WITHHELD_003]'
$oracle = '[LOCAL_PATH_WITHHELD_004]'
& $python -B -P $replay --arm numerical --archive $zip --oracle $oracle --output numeric.json
& $python -B -P $replay --arm api --archive $zip --output api-final.json
& $python -B -P $replay --arm cli --archive $zip --output cli-final.json
```

Le rejeu a chargé Python 3.13.1 depuis le venv (base `[LOCAL_PATH_WITHHELD_005]`)
et NumPy 2.2.6 et SciPy 1.15.2 depuis le user-site Python, comme R2.
Les chemins d’importation et les empreintes des modules du garde sont
consignés dans les sorties. La wheel et ses 534 fichiers de paquet ont
été comparés aux fichiers installés et aux sources.

## Preuve restante

Exécuter séparément, sous mandat Owner, le JSON gelé avec l’option
activée par la CLI de la wheel installée. Capturer les deux CSR et les
sept paires réellement produites par `eigh` au point de contrôle,
sceller le résultat public et les décisions du garde, puis refaire le
calcul exact en processus neuf. Il faut retrouver les deux empreintes
R2 et un `PASS_CERTIFIED` dans le budget. Les paires de cette exécution
doivent également satisfaire les critères gelés de fréquence et de
corrélation face à la capture Code_Aster R2, avec le septième mode comme
garde de couverture. Une divergence d’empreinte ou de verdict doit
être conservée pour instruction du périmètre.

## Qualification Owner du modele public

La decision `QUALIFIED_BOUNDED` couvre le seul modele gele du lot
`dev-9ba18475a174` en `modal/eigh`, six modes cibles et un mode de
garde, zero raffinement, avec `experimental_exact_mitc3_modal_guard=true`
au seuil inclusif de `1e-7`. Le registre est embarque dans la wheel.

`qf-solver qualification-scope --input <modele.json>` et
`solveur.compatibility.preflight_model` reconnaissent le meme modele.
Sa readiness vaut `PASS`. Le verdict de calcul reevalue hors FEM reste
`WARNING` pour la maturite experimentale sous le profil `quick`.
Le JSON historique conserve aussi son avertissement de readiness.

Le controle `verify_owner_promotion.py` se lance hors checkout avec
la wheel reconstruite installee. Indiquer l'archive de confirmation
(`--archive`), l'archive Code_Aster R2 (`--reference`), le harnais
`mitc3_modal_wheel_capture.py` du controleur gele (`--harness`), les
deux wheels (`--original`, `--wheel`) et le chemin du recu (`--output`).
Utiliser les variables de threads du manifeste (un thread) pour
reproduire les metriques octet pour octet.
