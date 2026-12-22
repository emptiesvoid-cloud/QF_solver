# Relecture des sorties natives

## Résidu libre en norme infinie

Les multiplicateurs et les sommes sont dyadiques sur les opérandes binary64 archivés. Seul l’affichage du rapport est arrondi. Le numérateur et le dénominateur rationnels sont conservés dans `S1/audit.json`.

| Cellule | CSR binary64 | Dyadique | Ligne du maximum | Limite de 1e-8 |
|---|---:|---:|---:|---|
| MITC3-P-R | 9.507777e-15 | 8.327694e-15 | 78 | OK |
| MITC4-P-R | 8.024369e-15 | 7.773313e-15 | 109 | OK |
| MITC3-P-D | 8.035048e-15 | 7.897186e-15 | 79 | OK |
| MITC4-P-D | 3.021696e-15 | 2.885877e-15 | 79 | OK |
| MITC3-T2-N1 | 2.493663e-12 | 2.365404e-12 | 182 | OK |
| MITC4-T2-N1 | 4.473357e-10 | 4.624051e-10 | 188 | OK |
| MITC3-T20-N1 | 1.14062e-12 | 1.220959e-12 | 344 | OK |
| MITC4-T20-N1 | 6.05864e-12 | 5.76669e-12 | 308 | OK |
| MITC3-T200-N1 | 7.983426e-14 | 8.005989e-14 | 314 | OK |
| MITC4-T200-N1 | 1.065243e-13 | 1.068037e-13 | 422 | OK |
| MITC3-T2-N2 | 3.050732e-11 | 3.03205e-11 | 980 | OK |
| MITC4-T2-N2 | 2.364328e-09 | 2.361683e-09 | 1106 | OK |
| MITC3-T20-N2 | 1.864445e-11 | 1.942618e-11 | 956 | OK |
| MITC4-T20-N2 | 5.282139e-11 | 5.237641e-11 | 1784 | OK |
| MITC3-T200-N2 | 2.914166e-13 | 2.907103e-13 | 926 | OK |
| MITC4-T200-N2 | 3.753724e-13 | 3.720313e-13 | 1034 | OK |
| MITC3-T2-N3 | 9.561308e-10 | 9.426761e-10 | 3644 | OK |
| MITC4-T2-N3 | 1.197639e-09 | 4.36634e-10 | 5234 | OK |
| MITC3-T20-N3 | 1.145959e-10 | 1.15111e-10 | 1082 | OK |
| MITC4-T20-N3 | 2.846873e-10 | 2.817095e-10 | 5606 | OK |
| MITC3-T200-N3 | 8.604375e-13 | 7.827834e-13 | 4868 | OK |
| MITC4-T200-N3 | 7.182537e-13 | 7.461724e-13 | 5258 | OK |
| MITC3-T20-D | 2.04741e-11 | 2.091481e-11 | 1082 | OK |
| MITC4-T20-D | 2.228613e-11 | 2.445407e-11 | 1496 | OK |

## Patchs et repère commun

Les vecteurs du nœud intérieur 12 sont donnés en microdéformations, avec cisaillement d’ingénieur. Le repère XY donne pour cible (1, −0,2, 0,5). Les trois dernières colonnes sont des maxima relatifs sur les 25 nœuds.

| Cas | Nœud 12, export brut | Nœud 12, rotation avant moyenne | Export / moyenne locale | Brut lu en XY | Moyenne XY / cible |
|---|---|---|---:|---:|---:|
| MITC3-P-R | (0.643902, 0.156098, -0.140244) | (1, -0.2, 0.5) | 0 | 1.2805 | 8.3645e-15 |
| MITC4-P-R | (1, -0.2, 0.5) | (1, -0.2, 0.5) | 0 | 8.1527e-15 | 8.1527e-15 |
| MITC3-P-D | (0.615531, 0.184469, 0.0095438) | (1, -0.2, 0.5) | 0 | 1.2032 | 1.0588e-14 |
| MITC4-P-D | (0.966443, -0.166443, 0.472036) | (1, -0.2, 0.5) | 0 | 0.2195 | 3.5999e-15 |
