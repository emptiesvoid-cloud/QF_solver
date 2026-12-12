# J7 distordu 16×2×2 sous traction répartie · observation native 0.3.0

**QUALIFIED_BOUNDED** pour une seule grandeur de l'[état natif archivé](data/state.npz) du [JSON exact](model.json). La flèche pondérée signée D vaut **−493,336395462386 m**. La borne supérieure de son erreur relative est **0,897870 %**, pour une limite inclusive de 2 %. La [déclaration par observable](../../../src/solveur/compatibility/j7_hex8_l1_16_030_owner_promotion.json) applique le mandat conditionnel Owner après réussite de l'essai surveillé et [contre-vérification indépendante](data/RECU-TERRA.md).

Le modèle entier conserve `EXPERIMENTAL_ROUTE`, `qualified_scope = null` et `NOT_QUALIFIED_BY_SCOPE`. Les autres déplacements, réactions, contraintes, bilans et maillages restent hors portée. Une nouvelle résolution ne reçoit aucune attestation par ce mécanisme. Les qualifications antérieures restent distinctes, notamment le [HEX8-SRI 4×2×2 à divergence moyenne](../j7_distorted_sri_mean_030/) qui conserve son verdict **EXCLU** avec −0,0956563380614 m.

## Rejouer sans assembler ni résoudre sous charge

À la racine du dépôt, avec Python 3.11 ou plus récent et les assertions actives, le premier contrôle utilise exclusivement la bibliothèque standard. Le second reproduit la SVD en NumPy.

```sh
python -I -S -B qualification/studies/j7_distorted_hex8_l1_16_native_030/verify.py
python -B qualification/studies/j7_distorted_hex8_l1_16_native_030/weak_mode.py qualification/studies/j7_distorted_hex8_l1_16/data/operators.npz
```

Avec la wheel contenant la déclaration installée, les deux commandes suivantes interrogent uniquement la portée.

```sh
qf-solver qualification-scope --input qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json
python -c "import qf_solver; print(qf_solver.qualification_scope('qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json'))"
```

Seul le bloc `observable_qualification` désigne la flèche. Le code de sortie CLI vaut 0 pour cette observation. L'empreinte du fichier et celle du modèle chargé doivent toutes deux correspondre. Une réécriture du JSON change la première. Un changement du modèle physique, de l'ordre des cellules ou des options sort du parcours L1 borné.

## Essai unique et provenance

- [Contrat avant réservation](data/CONTRACT.md), [cas](data/case.json), [manifeste](data/manifest.json.gz), [préflight](data/preflight-receipt.json), [double](data/double-receipt.json), [READY](data/READY.json), [réservation](data/reservation.json), [ledger final](data/ledger-final.json).
- [Inventaire de l'archive](data/archive.json), [capture](data/capture.json), [sortie publique à deux mots](data/public-result.json), [relecture](data/readback.json.gz), [validation](data/validation.json), [coûts](data/process.json), [empreintes de diffusion](SHA256SUMS.txt).
- Le commit numérique `3801e7d25d7c336654a4ed3bba238113ff66deb0` produit la wheel SHA-256 `6ac218b31290dc95e67ba59c61b014daa63caeb7c0afbdb2862f92f61cc43e11`. Deux constructions sur des checkouts propres distincts donnent la même empreinte et les mêmes 565 fichiers installés vérifiés. Les [reçus de construction](data/build.json.gz) et de [reconstruction](data/rebuild.json.gz) gardent les versions, horodatage source et empreintes des membres. CPython 3.13.1 sur Windows, setuptools 84.2.1, wheel 0.48.0, packaging 26.4, `SOURCE_DATE_EPOCH=1797101682`, `PYTHONHASHSEED=0`, avec `setuptools.build_meta.build_wheel`. La déclaration publique est postérieure à la wheel de calcul.
- La wheel installée hors checkout a exécuté `qf_solver.solve_model` → `AnalysisRouter` → `LinearStaticSolver` → `solve_paired` → `_solve_reduced`. Une LU SciPy binary64, départ nul, huit mises à jour dont sept corrections, résidus et accumulation à 70 chiffres. Dernier résidu interne 5,877 × 10⁻²⁵ N pour 10⁻²² N. Le lecteur distinct utilise les deux mots rendus par `qf_solver.save_result`. Le résidu après sérialisation est contrôlé séparément.
- Même entrée native avant substitution pour les trois étapes. Le préflight s'y arrête. Le double fournit un état synthétique hors équilibre dont le refus physique est attendu. Il vérifie le sceau et le refus d'une copie avec un mot bas effacé. Le [contrôle des refus](data/refus.json) couvre aussi manifeste, budget, enregistrement et réservation consommée.
- Essai `COMPLETE` 1/1 sans reprise, `ARCHIVE_VALID`, 38,618 s incluant la première relecture, 437 964 800 octets de RSS cumulée de l'arbre au pic, quatre processus, un fil BLAS. Limites 240 s et 1 Gio observé. La capture publique renvoie `PASS` numérique, avec `run_verdict=WARNING`. Le profil engineering signale toujours « Maturity 'experimental' is used under profile 'engineering'. » et « Qualification scope 'unscoped' is not readiness PASS. ». Aucun blocage. Cette inscription ne modifie aucun contrôle de maturité.
- Le lecteur vérifie chaque membre par son SHA-256 d'origine. Les fichiers identiques du double et du préflight sont partagés avec la capture. Les quatre pièces identiques `operators.npz`, `positive.npz`, `reduced.json.gz` et `spectrum.json` proviennent du [dossier de recherche de la PR 161](../j7_distorted_hex8_l1_16/data/). Les chemins machine des reçus sont de la provenance. Aucune lecture externe n'est requise. Les sources archivées de capture et contrôle restent des textes inertes. Aucun lancement n'est disponible via le rejeu.

## Transfert à la déclaration publique

La [wheel de contrôle de la déclaration](data/public-build.json.gz) a été reconstruite sur le commit `e8cfc317952d33bf8f44eeeeaade9af8a0691de6`, puis installée dans un autre environnement isolé. Son SHA-256 est `57f191e6ebbbea8f79f2f8de81d2b1c18e36459d27b3e218f6ef5ee59270742d`. Les seuls écarts de contenu avec la wheel d'essai sont la lecture des portées, l'ajout du JSON de décision et le fichier RECORD. Les fichiers numériques, dont les douze modules suivis dans la capture, sont identiques. Les pièces scientifiques restent dans le dépôt.

Les [requêtes de départ](data/trial-scopes.json) et les [requêtes après inscription](data/public-scopes.json) concordent sur les 16 cas précédents et les 14 variantes de J7 hors portée. Une seule observation apparaît pour le cas supplémentaire. La [revue de publication](data/REVUE-PUBLICATION.md.gz) porte sur ce commit. Les métadonnées et contrôles d'empaquetage ultérieurs n'entrent pas dans le calcul archivé.

## Champ et critère

La géométrie nominale en mètres est x = 1,25 i, y = j/2, w = k/2, z = 0,04 w + 0,0003 x(y−1/2), avec i de 0 à 16 et j,k de 0 à 2. Les coordonnées binary64 ont un écart maximal de 3,50 × 10⁻¹⁸ m à cette géométrie. E = 1 MPa, ν = 0,495, encastrement des neuf nœuds à x = 0. Les 27 translations imposées sont nulles sur les deux mots. Les 64 briques ont 124 faces communes. À x = 20 m, la traction −400 |y−1/2| |w−1/2| e_z en N/m² s'intègre avec dS = 0,04 dy dw. Les chapeaux Q1 donnent trois poids de 1/3 dans chaque direction. Les neuf forces portent chacune −1/9 N suivant z, pour une résultante nominale de −1 N suivant z et un moment en O de (−1/2, 20, 0) N·m.

La lecture D somme les neuf UZ avec le poids rationnel 1/9 par site. Les forces JSON ont l'échelle s = 9 fl(1/9) = (2⁵⁴−1)/2⁵⁴. Le travail extérieur vaut −sD. Le mot haut seul donnerait un résidu de 1,116 × 10⁻⁴ N et 3/4. Les deux mots natifs reproduisent exactement l'état de recherche, sans injection de cet état.

| Contrôle sur la relecture | Numérateur | Dénominateur | Ratio, environ |
|---|---:|---:|---:|
| Énergie | 1,202 × 10⁻²² J | 246,6682 J | 4,873 × 10⁻²⁵ |
| Résidu libre | 2,427 × 10⁻²¹ N | 1 N | 2,427 × 10⁻²¹ |
| Force | 6,058 × 10⁻²⁵ N | 1 N | 6,058 × 10⁻²⁵ |
| Moment en O | 1,054 × 10⁻²³ N·m | 6,6667 N·m | 1,581 × 10⁻²⁴ |

Les quatre contrôles passent à 10⁻¹⁰ sur l'action récupérée, l'action condensée et par intervalles. La convention de travail est uᵀKu. Le critère d'énergie compare les demi-travaux. Les [fractions du certificat continu Hxy](../j7_distorted_hex8_l1_16/data/certificat-Hxy.json.gz) encadrent le module entre 488,946295052500320811 et 493,821700198167070863 m, arrondis vers l'extérieur. Pour d = −D, le minimum de |d−t|/t sur cet intervalle est nul. Son maximum aux deux extrémités, arrondi vers le haut, est de 0,897869654460484 %. Les deux inégalités 0,98 U ≤ d ≤ 1,02 L sont vérifiées en fractions exactes. Hxy et les intégrales par intervalles à 512 bits sont des entrées scellées du rejeu.

## Liaison, stabilité et limites

Chaque paire de briques successives est comptée une fois. Les deux briques ont chacune six amplitudes et huit points de Gauss, avec divergence moyenne et un mode ζ limité à xz. La courbure κ est (2U₀−U₋−U₊)/h², où U est la moyenne des quatre déplacements verticaux de la section et h = 1,25 m. Pour chaque brique, q = 8 α₀ d_z/h². La condition Σ Vh²(q−κ) = 0 conserve une différence libre. La condensation porte donc sur onze coordonnées par paire. La récupération différencie aussi la partie liée à κ. Reconstituer uniquement les forces à amplitudes figées omet ce terme de travail virtuel.

Les [coefficients au point de Gauss](data/operators.json.gz) permettent de refaire la contraction à 90 chiffres indépendamment du solveur. Sur les 32 paires, le calcul natif donne au plus 1,619 × 10⁻⁶¹ N de défaut de stationnarité, 2,454 × 10⁻⁶⁷ m⁻¹ sur la liaison, 1,886 × 10⁻⁵⁸ N d'écart d'action local et 1,599 × 10⁻⁵⁷ N après assemblage. Les 27 réactions sont contrôlées comme termes de bilan.

La SVD de K arrondie en binary64 signale **431/432** à 432 ε σmax ≈ 2,2593 × 10⁻⁴ N/m. La plus petite valeur singulière vaut environ 5,243 × 10⁻⁵ N/m. Le [mode faible](data/weak-native.json) calculé sur le facteur de déformation G est une flexion. Les déplacements verticaux portent 99,9995 % de la norme nodale au carré. La moyenne croît régulièrement de l'appui au bout. L'écart relatif entre pente de corde et rotation moyenne est de 3,22 × 10⁻⁵. Pour une norme nodale de 1 m, le travail est positif, 5,2420 × 10⁻⁵ J, dont 5,0655 × 10⁻⁵ J déviatoriques normaux. Le facteur G est de rang 432.

Le contrôle borné à L1 établit **432/432** sur la réduction assemblée. Pour B = arrondi binaire de A et W témoin de congruence, les produits dyadiques exacts donnent ρ ≥ ‖WBWᵀ−I‖F et ρ < 1. La borne (1−ρ)/‖W‖F² − ‖A−B‖∞ reste supérieure à 5,06071976438 × 10⁻⁵ N/m. L'écart supplémentaire aux 32 matrices d'intervalles est au plus 1,127 × 10⁻⁵⁹ N/m. Chaque bloc local a le rang 11, chaque paire le rang 30/36 et six mouvements rigides. Les [tests locaux](../../../tests/unit/test_j7_hex8_l1.py) rejouent les déformations constantes, les champs de flexion et de cisaillement et deux exemples réellement singuliers. Les tolérances génériques restent inchangées.

Deux restrictions empêchent une extrapolation. Sur la paire droite, une pente de cisaillement inversée entre briques peut donner la même trace qu'une flexion alternée. Le travail xz physique de 4,35479 mJ est alors supprimé. Sur la flexion gauchie imposée, L1 donne 1,523485 µJ contre 114,837403 µJ avec la loi complète, soit un déficit de **98,67 %**. Ces [contre-exemples](../j7_distorted_hex8_l1_16/) restent applicables.
