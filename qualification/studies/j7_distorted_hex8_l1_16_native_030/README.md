# J7 distordu 16×2×2 sous traction répartie · observation native 0.3.0

**QUALIFIED_BOUNDED** pour une seule grandeur de l'[état natif archivé](data/state.npz) du [JSON exact](model.json). La flèche pondérée signée D vaut **−493,336395462386 m**. La borne supérieure de son erreur relative est **0,897870 %**, pour une limite inclusive de 2 %. La [déclaration par observable](../../../src/solveur/compatibility/j7_hex8_l1_16_030_owner_promotion.json) applique le mandat conditionnel Owner après réussite de l’essai surveillé et la contre-vérification indépendante.

Le modèle entier conserve `EXPERIMENTAL_ROUTE`, `qualified_scope = null` et `NOT_QUALIFIED_BY_SCOPE`. Les autres déplacements, réactions, contraintes, bilans et maillages restent hors portée. Une nouvelle résolution ne reçoit aucune attestation par ce mécanisme. Les qualifications antérieures restent distinctes, notamment le [HEX8-SRI 4×2×2 à divergence moyenne](../j7_distorted_sri_mean_030/) qui conserve son verdict **EXCLU** avec −0,0956563380614 m.

## Rejouer sans assembler ni résoudre sous charge

La consultation de portée porte sur le fichier JSON exact et l’empreinte du modèle chargé. Avec la déclaration installée, la commande suivante interroge la portée sans lancer de résolution.

~~~sh
qf-solver qualification-scope --input qualification/studies/j7_distorted_hex8_l1_16_native_030/model.json
~~~

Seul le bloc `observable_qualification` désigne la flèche. Le code de sortie est 0 pour cette observation. Une réécriture du JSON change son empreinte. Les anciens contrôles de relecture et de mode faible dépendaient de pièces scellées qui ne sont pas toutes redistribuées. Leur rejeu intégral n’est pas disponible depuis ce seul dossier.

## Essai unique et provenance

L’essai historique unique est COMPLETE, 1/1 sans reprise et ARCHIVE_VALID. Le résultat numérique est PASS avec `run_verdict=WARNING`. Les avertissements de maturité expérimentale et de portée générale non qualifiée restent applicables.

La capture a utilisé la route de statique linéaire et une factorisation LU en binary64 avec accumulation à 70 chiffres. Le lecteur distinct a contrôlé la restitution à deux mots. Le préflight et le double ont aussi contrôlé les refus attendus. Les reçus de construction, de réservation et de rejeu ne sont pas tous redistribués. La reproduction de cet essai exige les pièces scellées et une autorisation distincte.

## Transfert à la déclaration publique

La comparaison historique entre la wheel d’essai et celle de la déclaration a confirmé l’identité des fichiers numériques suivis. Les écarts concernaient la lecture des portées, la déclaration et le fichier RECORD. La comparaison des requêtes n’ajoutait qu’une observation pour ce cas exact. Les autres cas restaient hors portée. Les contrôles d’empaquetage ultérieurs ne font pas partie du calcul archivé.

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


## Extraits publics de la préparation

- [État de préparation du témoin natif](../../../docs/evidence/g03_public_projection/14568265ebc626bba4ad.json)
- [Contrôle de la double réception](../../../docs/evidence/g03_public_projection/5442b2247808c82da930.json)
- [Contrôle préalable du témoin natif](../../../docs/evidence/g03_public_projection/0805293ab0b5a9aeb3df.json)

Ces extraits JSON ont leurs propres empreintes. Ils décrivent les contrôles historiques sans restituer les fichiers d’origine, les journaux ou le contexte d’exécution. Ils ne permettent aucun rejeu à l’identique.


**Portée des documents publics.** Consulter [`RECU-TERRA.md`](data/RECU-TERRA.md). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`data/CONTRACT.md`](data/CONTRACT.md)
- [`data/case.json`](data/case.json)
- [`data/reservation.json`](data/reservation.json)
- [`data/ledger-final.json`](data/ledger-final.json)
- [`data/archive.json`](data/archive.json)
- [`data/capture.json`](data/capture.json)
- [`data/public-result.json`](data/public-result.json)
- [`data/readback.json.gz`](data/readback.json.gz)
- [`data/validation.json`](data/validation.json)
- [`data/process.json`](data/process.json)
- [`SHA256SUMS.txt`](SHA256SUMS.txt)
- [`data/refus.json`](data/refus.json)
- [`data/trial-scopes.json`](data/trial-scopes.json)
- [`data/public-scopes.json`](data/public-scopes.json)
- [`data/REVUE-PUBLICATION.md.gz`](data/REVUE-PUBLICATION.md.gz)
