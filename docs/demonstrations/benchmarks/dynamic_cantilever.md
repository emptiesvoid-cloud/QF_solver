---
doc_id: DOC-BM-DYNAMIC-001
revision: 0.2
status: draft technique
applicable_version: 0.2.0
reviewer: ""
approver: ""
---

# Porte-a-faux 3D modal, Newmark et harmonique

<span class="maturity reinforced">stable apres tests renforces</span>

`BM-DYN-CANTILEVER-001` reutilise une unique matrice de rigidite et une masse
coherente TET4 pour trois analyses vibratoires independantes.

## Modal

Le probleme generalise est

$$
\mathbf K\boldsymbol\phi_i=\omega_i^2\mathbf M\boldsymbol\phi_i.
$$

Chaque paire propre est controlee par son residu relatif. Les orthogonalites
de masse et de rigidite ainsi que les masses modales effectives sont exportees.
La premiere frequence est comparee a Euler-Bernoulli a titre indicatif.

### Limite de la comparaison avec la poutre analytique en 0.3.1

Le solide est un prisme de 4 m de long et de section carrée 0,5 m × 0,5 m.
La face à x = 0 est encastrée sur ses trois translations. La face opposée
est libre pour le calcul des modes. La masse est répartie, sans masse
concentrée en bout. La masse cohérente du solide vaut 7 800 kg aux trois
niveaux. Les données SI sont E = 210 GPa, ν = 0,3 et ρ = 7 800 kg/m³.

Pour une poutre uniforme encastrée et libre, Euler-Bernoulli donne
f₁ = 1,875104² √(EI / (ρA)) / (2πL²) = 26,19345 Hz.
Les valeurs propres du solide sont des pulsations au carré. Le tableau
utilise leur racine divisée par 2π et l'écart de la première fréquence,
sans moyenne sur la paire.

| Taille cible (m) | TET4 | DDL libres | Flexion 1 (Hz) | Flexion 2 (Hz) | Écart du premier mode |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0,48 | 192 | 240 | 38,31072 | 40,85388 | +46,26 % |
| 0,24 | 652 | 708 | 31,32231 | 31,69854 | +19,58 % |
| 0,14 | 2 009 | 1 809 | 28,87576 | 29,13117 | +10,24 % |

Les deux premiers modes correspondent à la flexion dans les deux directions
transverses. La somme des projections massiques au carré sur les deux formes
de poutre dépasse 0,993 pour chacun. Le résidu relatif maximal des 18 paires
vaut 5,67 × 10⁻¹¹ au plus. Le calcul modal est non amorti. L'amortissement
de Rayleigh concerne la réponse forcée et ne corrige aucune fréquence propre.

La baisse de l'écart et le rapprochement des deux fréquences montrent
l'effet de la discrétisation. Sur le maillage grossier, les tétraèdres
linéaires représentent mal la courbure et surestiment la rigidité en flexion.
La solution algébrique du modèle discret est contrôlée indépendamment.
Le modèle 3D inclut les déformations de cisaillement, le mouvement de la
section et les effets locaux de l'encastrement. La formule de poutre
néglige le cisaillement et l'inertie de rotation. À L/h = 8, ces hypothèses
limitent la comparaison. Les trois maillages ne permettent ni de séparer
quantitativement ces effets de l'erreur résiduelle de discrétisation ni
d'établir la convergence asymptotique. Le cas vérifie la résolution du
système discret. Il ne qualifie pas la fréquence physique du porte-à-faux.

[Étude bornée sur la source 8aa038b647d4](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/52058150641)

## Newmark

Le premier mode initialise une vibration libre. Le schema moyen constant
$(\beta,\gamma)=(1/4,1/2)$ doit conserver l'energie mecanique en absence
d'amortissement, a la tolerance numerique du calcul.

## Harmonique

La reponse complexe resout

$$
(\mathbf K+i\omega\mathbf C-\omega^2\mathbf M)\hat{\mathbf u}=\hat{\mathbf f}.
$$

Le point a 0 Hz doit retrouver la solution statique. Le balayage traverse la
premiere resonance avec un amortissement de Rayleigh explicite.

![Porte-a-faux maille](../../assets/generated/benchmarks/bm-dyn-cantilever-001_deformation.png){ .result-figure }

![Champ statique associe](../../assets/generated/benchmarks/bm-dyn-cantilever-001_von_mises.png){ .result-figure }

![Deformation equivalente statique associee](../../assets/generated/benchmarks/bm-dyn-cantilever-001_strain_measure.png){ .result-figure }

![Reponse harmonique](../../assets/generated/benchmarks/bm-dyn-cantilever-001_response.png){ .result-figure }

![Criteres normalises](../../assets/generated/benchmarks/bm-dyn-cantilever-001_checks.png){ .result-figure }

--8<-- "docs/generated/benchmarks/bm-dyn-cantilever-001_results.md"

## Reproduction

```powershell
qf-solver benchmark --case BM-DYN-CANTILEVER-001 --output results/benchmarks
```

Reference: [REF-NEWMARK-1959](../../reference/references.md#ref-newmark-1959).
Exigences: `REQ-MOD-001`, `REQ-DYN-001`, `REQ-DYN-002`, `REQ-HAR-001`.
