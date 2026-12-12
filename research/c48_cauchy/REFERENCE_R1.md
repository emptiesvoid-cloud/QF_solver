# C48×4×4 — Origine de l’écart de contrainte au pas 471

**Le remplacement de la seule déformation élimine les 768 dépassements, sans en créer.** Le maximum passe de 307,244 à 3,241 µPa dans le contraste qui conserve la contrainte initiale comme point de départ. Le verdict direct historique reste **FAIL**. La nouvelle référence de diagnostic **C48-R1-fixed-H** est conservée séparément. Elle ne constitue ni une nouvelle sortie DOLFINx ni une qualification.

## 1. Provenance établie avant le calcul

Base locale `14dfb1eb`, dossier `C:/qf_c48_cauchy_diag/research/c48_cauchy`. Le dossier de preuve est `E:/qf_c48_cauchy_replay_030/R1-sealed`. Le producteur historique se trouve dans `E:/QFC24Independent3D`. Son registre `CONSUMED / COMPLETE / CONVERGED` lie le manifeste du dossier `.codex/development-runs/c24-dolfinx-c48x4x4-degree4-p15-r1` et le préflight. Le commit de base `343e6735` ne suffit pas à restituer les modifications locales de l’époque.

**46 fichiers sur 49** correspondent directement. J’ai reconstitué les trois autres dans `historical/` par suppression ciblée des ajouts ultérieurs et restitution des fins de ligne LF. Chacun retrouve exactement son SHA-256 historique. Le script refuse toute divergence avant d’écrire `provenance.json` puis de comparer les champs. Aucun fichier reconstitué n’est exécuté.

| Fichier | Rôle et différence constatée |
|---|---|
| `development_autonomous_policy.json` | Enregistre le périmètre, le contrat et le nombre d’essais. La version actuelle ajoute trois enregistrements F36 après C48. |
| `scripts/development_autonomous.py` | Aiguille la commande C48 vers `main_c48_degree4`. La version actuelle ajoute deux routes F36. Ces deux premiers fichiers ne calculent aucun tenseur. |
| `research/c24_independent_3d/solve_c24.py` | Pilote le prédicteur sécant, Newton et l’archivage. La version actuelle rend le prédicteur optionnel et ajoute `predictor_enabled` au journal. La version historique impose le prédicteur après le premier pas. Son `archive_state` réordonne u, évalue les expressions aux cellules et conserve E, σ, J, coordonnées et identifiants. |

| Fichier | SHA-256 historique retrouvé | SHA-256 actuel |
|---|---|---|
| Politique | `a2c856ece2d9e17bcffd22ae798955873b7d074524fa619b220c815363dd5c44` | `aa46bd2aa0682ab91d1e72cc43b01d9915bfa6bd9e7e665dede1427e0fe2a204` |
| Lanceur | `f1d79136093a6a3d67fb1116fd28539c815d2b1b97918c76e2670a319a232f19` | `4c7ba824ce801d182d9a94a8e3d350e0af9cdf1bd21bcb3044e6ef8248f01f56` |
| Campagne | `d2a7483aa253d9aa337212665c946a5ef7c0fe6351614b973d5ef8f8095aabcf` | `7517c6a6c3f28731fad7cc525b6b399c1ab6eb9e5f9566b4c07573dfd483b83b` |

Les 49 empreintes sont ainsi justifiées. Les versions scellées de `forms.py` et `degree4_problem.py` établissent la formulation UFL et les expressions évaluées aux 14 points Basix. Les exécutables compilés et les intermédiaires de cette évaluation ne sont pas établis par ces 49 empreintes.

## 2. Contrôle du gradient et des arrondis

Au pas accepté 471, p = 1,5, facteur 1, les 23 571 composantes de u sont identiques bit à bit entre l’état et la capture. Le contrôle porte sur les 7 857 nœuds, les 4 608 TET10 et 64 512 sites. La connectivité retrouve l’ordre QF après échange des deux derniers nœuds Gmsh. Les arêtes suivent 01, 12, 20, 03, 13, 23. La bijection par cellule puis position de référence permute 4 606 lignes et aucun indice local. L’écart maximal de position vaut 1,11 × 10⁻¹⁵ m pour 2 × 10⁻¹² m admis. Les deux tenseurs sont comparés en axes globaux XYZ, sans moyenne ni facteur deux sur les contraintes de cisaillement. Les neuf entrées sont comptées.

On différencie séparément X et u par interpolation P2 isoparamétrique, en ajoutant à la partie affine les écarts des six milieux. On forme `H = (∂u/∂ξ)(∂X/∂ξ)⁻¹`, `F = I + H` et `J = det F`. Le minimum de det(∂X/∂ξ) vaut 1,27157 × 10⁻⁶ m³. Le second calcul, par dérivées des fonctions de forme centrées en X et u, reproduit F v8 bit à bit. Les deux H diffèrent au plus de 2,01820 × 10⁻¹⁵. J reconstruit diffère de J archivé d’au plus 1,89404 × 10⁻¹³. L’archive primaire ne contient pas H ou F DOLFINx.

Pour **un même H binary64**, A = (FᵀF − I)/2 et B = (H + Hᵀ + HᵀH)/2 sont évaluées en flottants puis en arithmétique entière exacte. Avec H = V/d, on compare les numérateurs sur 2d² avant tout arrondi. Ils sont égaux sur les 580 608 entrées. Seule la conversion finale du résultat exact est arrondie pour R1.

| Mesure | Maximum absolu |
|---|---:|
| A − B en binary64 | 2,34188 × 10⁻¹⁶ |
| A − E exact à H fixé | 2,34188 × 10⁻¹⁶ |
| B − E exact à H fixé | 3,99139 × 10⁻¹⁷ |
| A − B en arithmétique exacte | 0 |
| E archivé − E exact à H fixé | **1,88334 × 10⁻¹³** |
| Effet du seul choix A ou B sur σ | 0,49174 µPa |

Les maxima de l’écart de déformation sont de 1,88334 × 10⁻¹³ en ZZ et 9,17120 × 10⁻¹⁴ en YZ. L’écriture de Green–Lagrange à gradient fixé est insuffisante pour expliquer l’écart observé. La différence se situe dans la cinématique qui alimente la déformation de référence. Les données disponibles ne départagent pas les arrondis de tabulation, du Jacobien ou de la contraction avec les déplacements. La précision accrue à H fixé ne reconstitue pas le gradient interne historique.

## 3. Contraste à transformation identique

La loi StVK isotrope avec ν = 0 et module 2,1 GPa donne la transformation linéaire en E, `T(E) = F (2,1 × 10⁹ E) Fᵀ / J`. F et J reconstruits restent fixes. La limite est toujours `10⁻⁴ Pa + 10⁻¹⁰ |σ_archive,ij|`, égalité admise. La sortie comparée est la capture native QF v8 au déplacement imposé.

| Référence utilisée | Hors seuil | Sites | Max. absolu (µPa) | Max. / limite |
|---|---:|---:|---:|---:|
| σ archivée, historique | **768** | **424** | 307,244 | 2,33713 |
| T(E archivé), témoin | 767 | 423 | 307,220 | 2,33695 |
| T(A binary64) | 0 | 0 | 3,242 | 0,02725 |
| T(B binary64) | 0 | 0 | 3,237 | 0,02720 |
| T(E exact à H fixé), référence R1 | **0** | **0** | 3,247 | 0,02728 |
| σ archivée + T(E R1 − E archivé) | **0** | **0** | 3,241 | 0,02724 |

**Pourquoi deux décomptes avant correction ?** Reformer la transformation de la référence avec F et J reconstruits change déjà une entrée frontière, ZZ de la cellule 3255 au point 11. Son rapport passe de 1,000576 à 0,999992. Le contraste entre les deux champs entièrement recalculés retire donc 767 dépassements. La dernière ligne conserve le résidu initial `σ_archive − T(E_archive)` et modifie uniquement la contribution de E. Elle élimine **768 sur 768**, sans nouveau dépassement. Ce contrôle ne définit pas la nouvelle référence.

Les 104 entrées XZ/ZX, 428 YZ/ZY et 236 ZZ du masque historique disparaissent toutes. Le pire écart résiduel reste en ZZ, cellule 3376, point 9, à (0,74790569, 0,00624177, 0,01641037) m, indices à partir de zéro. Il vaut 3,241 µPa dans le contraste ancré, pour 118,989 µPa admis. Le L² relatif de R1 directe face à v8 vaut 3,93857 × 10⁻¹⁴. R1 diffère du calcul rationnel complet de `14dfb1eb` d’au plus 1,29524 µPa.

**Contre-vérification Terra.** Terra a relu les primaires et refait le gradient P2 avec un ordre de contraction indépendant. À F et J v8 fixés, il retrouve 767 dépassements avec E archivé et zéro avec E reconstruit, maximum 3,63705 µPa. Il confirme sur les champs R1 le contraste ancré à 3,24103 µPa, les trois SHA historiques restaurés et l’identité octet par octet de l’agrégat. Le paquet final ajoute l’empreinte du vérificateur à la provenance. Tous les tableaux du NPZ revu par Terra sont identiques octet par octet à ceux du paquet final, hormis le champ de liaison `provenance_sha256`.

**Décision.** Le contraste ferme l’écart sur l’état scellé. Aucun calcul sous charge n’est nécessaire pour cette attribution. Aucune résolution, modification de seuil ou promotion de qualification. Une éventuelle étude du trajet QF sous charge reste une question distincte.

## 4. Preuve séparée et rejeu

| Pièce | SHA-256 |
|---|---|
| Manifeste DOLFINx | `f4e0d59d09084d406f3053d929b956ddc139215a42b25ffcdeaa7c6d1f4d0c2a` |
| `capture/state-0471.npz` | `10d691318607ad2afb3e923bb5c608ee11e08d541e5795731dd6d5345e295d83` |
| `E:/QF-C48-Relative-Jacobian-Capture/site-observables-step-0471.npz` | `622f78302a9028aaecf38d3de2fad152a3dc480a3e0b1dec29ee2c1095e8213c` |
| `aggregate-14dfb1eb.json` | `29a84c4a5423d8f51691bd548f2b6b2efea29389bbcb9ee7720c2d1d9d9bceb8` |
| `provenance.json` | `70d51b350216dcf59f90f74fe82677c172cf771e66198dc58dd32acc3c8c9571` |
| `C48-R1-fixed-H.npz` | `b53c1eb29e999f44e50a0151d16623e5d0c1623ea2332b02c8e1211f6c202979` |
| `contrast.json` | `fdc0136db76ff9ca924bc033575184467999464dd486aa9dfc5b02b9b26ac81b` |

Le NPZ identifie séparément le champ R1, H, F, J, E, les sites, la carte, le témoin et le masque historique. Le contrôle ancré est calculé à la relecture. Le dossier de provenance lie les scripts et les protocoles de `C:/qf_solids030_evidence/c48-relative-jacobian-wheel-luna`. Les empreintes du paquet intègrent les octets des scripts et les versions Python et NumPy.

```powershell
Set-Location -LiteralPath 'C:/qf_c48_cauchy_diag'
$py = 'E:/QF-Solids-030-runtime-a8eb5616-c48-center/Scripts/python.exe'
$dir = 'research/c48_cauchy'
$out = Join-Path 'E:/qf_c48_cauchy_replay_030' ([guid]::NewGuid().ToString('N'))
& $py -I -B "$dir/reference_r1.py" --out $out
& $py -I -B "$dir/check_r1.py" $out
Get-ChildItem -LiteralPath $out -File | Get-FileHash -Algorithm SHA256
```

Pour vérifier directement le paquet livré, utiliser `E:/qf_c48_cauchy_replay_030/R1-sealed` comme argument de `check_r1.py`. Le générateur exige un répertoire neuf et n’écrit pas dans les archives.
