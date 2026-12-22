> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# Port du garde exact pour le témoin MITC3-FRF-030-24x6

## Décision Owner sur la confirmation publique

Le 7 décembre 2026, l’Owner a accepté le seul modèle gelé du lot installé
`a6e927e05070`. Le registre est embarqué dans la wheel. La CLI
`qf-solver qualification-scope --input public-model.json` et l’API
`solveur.api.preflight_model(solveur.api.load_model(path))` lisent la même
décision. Le préflight rend `SUPPORTED_ROUTE` avec le scope
`MITC3-FRF-030-24x6` et la maturité `QUALIFIED_BOUNDED` pour ce modèle.
La commande retourne 1 lorsqu’aucun scope Owner enregistré ne correspond.

La décision compare l’empreinte de la représentation canonique du modèle
chargé. L’ordre des clés JSON et les espaces sont libres. Les coordonnées,
les propriétés, les connectivités, les charges, les appuis et les paramètres
sont liés au gel. La décision porte sur le témoin et son observable FRF.
Les verdicts numériques et les gates d’audit gardent leurs propres critères.
Le JSON d’exécution historique porte `RUN VERDICT: WARNING`.

Le contrôle hors FEM s’exécute avec le Python de la wheel reconstruite
depuis un dossier extérieur au checkout.

~~~powershell
python -I -B <checkout>/research/mitc3_frf_030_port/verify_public_promotion.py <wheel-executed> <wheel-rebuilt> <public-evidence.zip> <R2-evidence.zip>
~~~

## Port numérique et préparation de la confirmation

La CLI et l’API partagent le même routeur. Pour demander le garde exact, mettre le booléen `experimental_exact_mitc3_guard` à `true` dans `analysis.parameters` du JSON, ou dans `model.analysis.parameters` en Python. L’option absente ou `false` sélectionne le solveur historique. Une valeur d’un autre type provoque une erreur. L’activation exige `harmonic_response/direct_frequency`, des éléments MITC3 et les deux seuils internes de `1e-7`. Le préflight produit déclare `EXPERIMENTAL_ROUTE`.

Le [registre Owner](../mitc3_frf_030_owner/owner-review.json) rattache l’exécution archivée au banc `0c894169ed036e8f9e4653d2c72b258768e9fbc6`. Le champ public active le même chemin numérique que le constructeur du banc. Le domaine accepté couvre la console plane isotrope non amortie 24 × 6, le matériau, les appuis et la charge gelés, et la moyenne complexe d’UZ aux sept nœuds de pointe aux quatre fréquences du contrat. Les conditions techniques de l’option et les critères de rattachement à cette preuve sont différents. Le contrôle de portée Owner exige le modèle et le banc gelés.

## Transfert

| Composant | Contrôle |
|---|---|
| Élément MITC3+, assemblage K/M, réduction des DDL, solveur direct, garde réduit et garde global | Sources Python identiques à celles du banc. L’option est transmise par la CLI et l’API jusqu’à l’appel de résolution complexe. La sonde fournit des matrices synthétiques et s’arrête avant la résolution. |
| Extraction de la moyenne complexe | Le banc prenait UZ dans le vecteur de réponse et le parcours public sérialise chaque DDL en parties réelle et imaginaire. La sonde utilise le DDL map du modèle gelé et un champ synthétique complexe pour vérifier la moyenne signée sur le JSON de résultat. |
| Sources qui diffèrent | Le routeur transmet le nouveau booléen. La différence de descripteur touche les matériaux orthotropes et le préflight isotrope est vérifié sur la wheel. Le module de la campagne historique Code_Aster ne fait pas partie du témoin R2. |
| Décisions | La capture R1 permet de refaire le résidu exact à 0,8225 Hz sur A, b et x archivés. Pour 2,0563, 4,1126 et 6,1689 Hz, les décisions proviennent des journaux R2 scellés. Les deux TECHNICAL_STOP historiques restent rattachés à leurs lots. |

La preuve mécanique est transférable comme preuve du chemin numérique porté, pour le contrat de l’archive. Le critère de 1 % a donné 0,09423943 % sur R2. Le test installé couvre le routage, la sérialisation synthétique et la décision sur les opérandes R1. Une résolution native depuis la CLI installée reste à observer avant d’enregistrer une exécution publique et de décider de sa portée.

## Contrôles hors FEM

Construire avec `python -m build --wheel --outdir <dist>`, puis installer la wheel dans un environnement isolé hors checkout. Utiliser Python 3.13.1, NumPy 2.2.6, SciPy 1.15.2, Matplotlib 3.10.3 et un thread numérique pour comparer au banc. Les variables de ce bloc sont des chemins absolus sur le poste du lot. Exécuter depuis le dossier des preuves hors checkout.

~~~powershell
$port = '[LOCAL_PATH_WITHHELD_001]'
$proof = '[LOCAL_PATH_WITHHELD_002]'
$python = "$proof/venv/Scripts/python.exe"
$wheel = "$proof/dist-final/qf_solver-0.3.0-py3-none-any.whl"
$zip = "$port/research/mitc3_frf_030_owner/MITC3-FRF-030-EXACT-R2-native.zip"
$r1 = '[LOCAL_PATH_WITHHELD_003]'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $python -I -B "$port/research/mitc3_frf_030_port/installed_probe.py" $zip $r1
& $python -I -B "$port/research/mitc3_frf_030_port/compare_sources.py" $wheel $port [LOCAL_PATH_WITHHELD_004]
& $python -B "$port/research/mitc3_frf_030_owner/replay.py"
& $python -B "$port/research/mitc3_frf_030_owner/test_scope.py" -v
& $python -B "$port/research/mitc3_frf_030_owner/check_decision.py"
~~~

## Confirmation publique proposée

Un balayage QF installé aux quatre fréquences, avec la sortie Aster R2 comme oracle, suffit à contrôler le maillon restant. Aucun nouveau calcul Aster n’est nécessaire. Le modèle public est dérivé du JSON R2 exclusivement par ajout du booléen. Son SHA-256 est `ce8ff60ed7438fa63fc0b266a001cc33567b7d349db0c2e57fddd85c9d72273b`. Le préparer avec `public_input.py <archive> <nouveau-model.json>`. Pour un mandat ultérieur, consigner le SHA de la wheel, du lanceur surveillé, du modèle et du comparateur, ainsi que l’origine du paquet dans le child. Proposition d’une tentative et quatre systèmes au maximum, sans retry, un thread, 1 200 s, RSS observée à 6 Gio et archive limitée à 256 Mio. Arrêter au premier échec ou dépassement et conserver le reçu.

Le child surveillé appellerait l’entrée installée `qf-solver solve --input public-model.json --output public-result.json`. Le lecteur `compare_public.py <public-result.json> <archive>`, lancé avec le Python installé et sans option d’optimisation, contrôle la couverture, extrait les composantes signées, rapporte les écarts par point avec QF R2 et avec Aster ainsi que la phase enveloppée, puis applique la même métrique globale de 1 %. La confirmation reste à inscrire dans un lanceur surveillé sous mandat FEM distinct. Les scripts livrés ici préparent l’entrée et relisent les sorties existantes.
