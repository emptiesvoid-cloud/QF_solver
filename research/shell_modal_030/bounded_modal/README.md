# Contrôle résiduel expérimental du MITC4 modal 16×4

Ce port est issu de `037491c3ad66174302d5ea4e41fa87cf72815800`. Il prend comme fixture les sorties scellées de `dev-9df432b20fda`, liées au reçu `OFFLINE_VALIDATED` produit avec le contrôleur `2c2ede26`. Aucun assemblage, calcul modal ni raffinement physique n’a été exécuté pour ce port.

## Contrat numérique

Pour chaque paire stockée, évaluer

\[
s=\|K\phi-\lambda M\phi\|_2^2,\qquad d=\max(\|K\phi\|_2^2,\|\lambda M\phi\|_2^2).
\]

Le critère natif utilise la norme euclidienne des équations réduites, le maximum des deux normes, et aucun plancher d’échelle. Une référence nulle est indécidable. Pour le témoin, la décision exacte est \(s\leq t^2d\), avec \(t\) le binary64 `1e-8` (`0x1.5798ee2308c3ap-27`). L’égalité passe. Le modèle gelé conserve le paramètre historique public `modal_residual_failure_tolerance=1e-6` pour la voie par défaut. Le comparateur scientifique d’origine applique le seuil décimal exact 1e-8 avec \(\max(d,1)\). Les deux conventions à 1e-8 classent de façon identique les huit paires archivées. Le plancher y est inactif. Il peut changer la décision sur les contre-exemples de petite amplitude.

Le prototype aligne les puissances de deux des coefficients binary64, fait les produits et les accumulations sur des entiers, puis tranche par produit croisé. Le programme d’essai refait le calcul par produits rationnels de lignes avec `Fraction` et compare les rapports **au carré** exactement. Les valeurs juste en dessous, égale et juste au-dessus du seuil sont aussi contrôlées par le validateur public historique sur des systèmes 2×2. Si une limite est atteinte, le prototype renvoie `INCONCLUSIVE` sans certificat partiel.

| Mode | Résidu initial | Résidu après raffinement | Décision initiale / corrigée à 1e-8 |
|---:|---:|---:|---|
| 1 | 8,86970955e-8 | 3,57133052e-9 | FAIL / PASS |
| 2 | 1,60670587e-9 | 1,18474574e-10 | PASS / PASS |
| 3 | 4,57340831e-10 | 1,76102476e-11 | PASS / PASS |
| 4 | 2,65117292e-10 | 1,80816483e-11 | PASS / PASS |

## Enveloppe proposée

Le contrôle des quatre paires ensemble comprend les vérifications de structure et d’identité des opérateurs. Il a pris 0,091–0,147 s sur sept mesures séquentielles, avec une hausse maximale de RSS échantillonnée de 1 998 848 octets et un pic de processus de 69 668 864 octets. L’estimation de travail est de 281 340 opérations pour les quatre modes. Le plus grand entier observé sur les paires corrigées compte 707 bits.

Le prototype borne l’entrée à 400 coordonnées, quatre paires et 36 000 termes CSR combinés. Les autres limites sont 320 000 opérations estimées, 1 024 bits par entier contrôlé, 24 Mio estimés pour le travail du contrôle seul et 2 s de temps écoulé vérifiées en cours de calcul et avant le verdict. La vérification de mémoire repose sur la taille des objets attendus et les mesures de RSS sont échantillonnées. Le temps est contrôlé à des points de passage du calcul. Ces limites ne constituent pas des quotas du processus. Les plafonds du validateur général, dont les 128 coordonnées, conservent leurs valeurs historiques.

## Port et preuve restante

`experimental_exact_mitc4_modal_guard=true` ouvre le contrôle uniquement avec l’empreinte du modèle 16×4 gelé, le chemin `modal/eigh`, les deux empreintes réduites et une itération effectivement déclarée par le raffinement. Le statut de compatibilité reste `EXPERIMENTAL_ROUTE` et la CLI rend `NOT_QUALIFIED_BY_SCOPE`. Sans l’option, le chemin général rend son `dimension_budget`.

Les processus API et CLI ont importé la même wheel dans un environnement hors checkout, chargé le JSON public et traversé le routage puis le contrôle réel. Le banc remplace l’assemblage, la réduction, l’extraction, le raffinement et l’audit d’élément par des adaptateurs hors FEM. Les deux appels au contrôle ont reçu les opérateurs et les paires de l’archive et rapporté les mêmes ratios exacts. Le banc vérifie aussi le refus avant assemblage des changements de maillage, matériau, appuis, analyse, méthode, nombre de modes, paramètre de seuil, nombre d’itérations et type d’option. Une empreinte d’opérateur différente ou un raffinement absent donne `INCONCLUSIVE`. Les paires initiales injectées au contrôle donnent `FAIL`.

Pour la décision de qualification bornée, il reste une exécution surveillée sur une wheel identifiée et le JSON gelé. Elle doit capturer sans substitution les opérateurs réduits et les paires avant et après correction, établir les empreintes, le passage par `eigh` et la réalisation d’une itération, puis retrouver hors FEM les décisions à 1e-8 et les critères mécaniques gelés de fréquence, d’appariement et de masse. Les variations d’environnement peuvent changer les coefficients ou les paires calculés. Le contrôle actuel refuse tout changement d’empreinte des opérateurs.

## Reproduction hors FEM

Depuis un dossier hors checkout, avec la wheel locale installée et une copie de `probe.py` et `wheel_replay.py` :

```powershell
$python = 'C:/qf_shell030_bound_evidence/venv/Scripts/python.exe'
$zip = 'C:/qf_shell030_evidence/MITC4-MODAL-030-16x4-REFINE1.zip'
$receipt = 'C:/qf_shell030_evidence/MITC4-MODAL-030-16x4-closure/validation-receipt.json'
& $python -B probe.py --archive $zip --receipt $receipt --output numerical-results.json
& $python -B wheel_replay.py --arm api --archive $zip --receipt $receipt --output api-wheel.json
& $python -B wheel_replay.py --arm cli --archive $zip --receipt $receipt --output cli-wheel.json
```

## Décision Owner R2

Le lot `dev-b2bd6ea59a09` a confirmé le parcours CLI sur la wheel installée.
Le registre `src/solveur/compatibility/mitc4_modal_030_owner_promotion.json`
lie `QUALIFIED_BOUNDED` au seul modèle gelé avec ses quatre modes `eigh`,
une itération de raffinement et le garde exact activé à `1e-8`.
Les autres modèles continuent à recevoir leur statut de compatibilité habituel.

Depuis un dossier hors checkout, avec la wheel reconstruite installée dans
un environnement Python 3.13.1 (NumPy 2.2.6, SciPy 1.15.2) et les pièces
scellées à leurs chemins gelés, lancer le contrôle hors FEM :

~~~powershell
$python = 'C:/qf_shell030_modal_owner_evidence/venv/Scripts/python.exe'
& $python -B C:/qf_shell030_modal_owner/research/shell_modal_030/bounded_modal/verify_owner_promotion.py `
  --evidence C:/qf_shell030_wheel_evidence `
  --controller C:/qf_shell030_wheel_ctl/scripts/development_autonomous_mitc4_wheel.py `
  --original C:/qf_shell030_bound_evidence/wheels/qf_solver-0.3.0-py3-none-any.whl `
  --wheel C:/qf_shell030_modal_owner_evidence/wheels/qf_solver-0.3.0-py3-none-any.whl `
  --output MITC4-MODAL-030-16x4-qualification-verification.json
~~~
