# Transfert du MITC3 statique factorisé à 0.3.0

## Avis Owner

Le transfert des captures est étayé pour les trois consoles gelées
`locking-4x1`, `locking-8x2` et `locking-16x4`. La wheel locale
de 0.3.0 atteint l'assembleur factorisé via la CLI et l'API sur ces
entrées en `linear_static/direct`, avec SciPy,
`experimental_mitc3_factorized_static_action=true` et le seuil de
correction `1e-7`. Les preuves portent sur les déplacements, les bilans
et l'incrément WP04 de cette série. Les trois verdicts publics historiques
sont `WARNING`. La décision de qualification appartient à l'Owner.

## Version et identité

- Tête distante 0.3.0 vérifiée à `2bdf3467daa7c944466ca42f466a7678e5c7e3ac`.
- Commit local de port `f22a53977bf2ffa6469316c111eae02dc2647496`.
- Candidat scientifique des 4×1 et 8×2
  `606e8ed95cd25da7a6d19f13485f9eb3d1957f4e`.
- SHA-256 de la wheel
  `c7fdac84977797b893f1c8e18a4a2ab70683ad0ba99cb13399ac9d8d1bf60b6d`.

Le port reprend les sept fichiers source du delta scientifique sur la tête cible.
Il couvre la validation de l'option, le garde exact, l'élément et l'assembleur,
la résolution et le calcul des réactions et de l'audit. Le diff du port se limite
à ces sept fichiers. `src`, `qf_solver.py` et `pyproject.toml` sont identiques
au candidat scientifique. Les octets de chaque fichier de paquet dans la wheel
correspondent à l'installation et les 540 fichiers Python du paquet sont
identiques aux sources scientifiques. Il ne reste aucun écart de code numérique
identifié. Pour la capture 16×4, issue du pilote `6df303cb`, le seul écart de
source est le garde étendu aux trois entrées. Le contrôle sur wheel confirme
que l'entrée historique 16×4 reste acceptée. Aucun recalcul n'est motivé par cet
écart de garde. Le relevé Python/NumPy/SciPy décrit l'environnement du sondage
et ne constitue pas un résultat de résolution sur la wheel.

## Contrôles publics hors FEM

Chaque entrée WP04 est vérifiée par son SHA-256. Le test appelle la commande
`solve` et l'API publique `solve_model` avec sa politique par défaut.
Une interception à l'entrée de l'assembleur factorisé arrête chaque parcours
avant tout calcul de rigidité. Le diagnostic spectral du maillage, qui
assemblerait avant cette entrée, est neutralisé uniquement pendant ce sondage.
L'assembleur classique est muni d'une sentinelle d'échec. Le résultat
`verification.json` consigne les six entrées interceptées avec les nombres de
nœuds, d'éléments et de DDL. Les variantes de coordonnées, connectivité,
matériau, appuis, chargement, seuil, profil, analyse et type du drapeau sont
refusées avant l'assemblage par les deux interfaces.

Les quatre témoins dynamiques sont contrôlés avec les JSON correspondant
aux empreintes du registre Owner. La CLI `qualification-scope` et l'API
`preflight_model` reconnaissent MITC3-FRF-030-24x6, MITC3-MODAL-030-24x6,
MITC3-NEWMARK-030-24x6 et MITC4-MODAL-030-16x4-REFINE1.

## Rejeu et avertissements natifs

Le rejeu depuis le checkout propre `b33e687b` vérifie les empreintes des
captures, des reçus et des ledgers. Les contre-épreuves donnent
`IDENTITY_REFUSED` pour une capture altérée et `INCOMPLETE_REFUSED` pour
la copie marquée incomplète. Les trois cas satisfont les limites de bilan
de 1e-8. Le rapport fin à Timoshenko est **0,9753689494** et l'incrément
**0,006714795184** est inférieur à 0,02. Le dénominateur est la valeur
absolue de la moyenne UZ du 16×4, soit 278,676844857 m.

| Maillage | Seuil spectral rejoué | Valeurs classées sous le seuil | Rang de l'audit de résolution |
|---|---:|---:|---:|
| 4×1 | 0,0029422023 | 3 | 48/48 |
| 8×2 | 0,0048076661 | 8 | 144/144 |

Le contrôle de maillage compare les valeurs propres à
`max(1e-10 * max(max(abs(lambda)), 1), 1e-12)`. Les minima rejoués sont
positifs. L'écart entre le rang diagnostique (45 et 136) et le rang de
l'audit de résolution reflète les seuils différents sur ces matrices mal
conditionnées. Les deux avertissements restent attachés aux entrées
grossières. Sous `quick`, les trois captures ont aussi l'avertissement
de maturité expérimentale. Le rejeu de rang utilise les coefficients
archivés, séparément du sondage CLI/API.

## Reproduction

Construire depuis le checkout propre du commit de port, puis exécuter
les contrôles depuis le dossier de preuves. Le script utilise les pièces
historiques à leur emplacement scellé et le JSON MITC4 copié depuis
`C:/qf_shell030_wheel_evidence/mitc4-modal-16x4-exact.json`.

```powershell
Set-Location C:/qf_wp04_target_030
& C:/Python313/python.exe -m pip wheel . --no-cache-dir --no-deps --no-build-isolation -w C:/qf_wp04_port_evidence
Set-Location C:/qf_wp04_port_evidence
& C:/Python313/python.exe -m pip install --no-deps --target installed qf_solver-0.3.0-py3-none-any.whl
$env:PYTHONPATH=$null
& C:/Python313/python.exe -B verify_port.py
```
