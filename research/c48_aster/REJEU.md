# Rejouer la contre-épreuve C48

La [contre-épreuve](CONTRE_EPREUVE.md) porte sur les contraintes de Cauchy au déplacement terminal imposé. Le [diagnostic historique](../c48_cauchy/DIAGNOSTIC.md) et la [référence dérivée R1](../c48_cauchy/REFERENCE_R1.md) documentent deux identités distinctes. Les chiffres historiques gardent leur seuil et leur FAIL. Les fichiers d'entrée binaires sont conservés dans les archives externes indiquées ci-dessous. Le dépôt fournit les scripts de réduction, de vérification et de capture à déplacement imposé.

## Archives à demander au dépositaire de la campagne C48

Les chemins sont ceux des archives scellées sous Windows. Conserver les octets et les chemins référencés dans les manifestes, y compris les sous-dossiers masqués. Il suffit de monter les copies en lecture seule. La campagne utilise Python 3.13.1 et NumPy 2.2.6. Docker sert uniquement si les captures Aster sont régénérées.

| Racine | Pièces requises |
|---|---|
| `C:/qf_solids030_evidence` | Sous-dossier `c48-relative-jacobian-wheel-luna` et cibles des champs `inputs_sha256` de `protocol-v5.json` et `postprocess-protocol-v1.json`. Ajouter `run_once.ps1`, `postprocess-addendum-v1.json`, le modèle du chemin de charge et `load-path-precision.json` sous `c48-load-path-luna`. Les wheels sont lues comme ZIP. |
| `E:/QFC24Independent3D` | Dossier `.codex/development-runs/c24-dolfinx-c48x4x4-degree4-p15-r1` avec manifeste, préflight, registre et les 471 couples journal/état. Inclure les cibles des 49 chemins du manifeste. Pour les trois divergences, fournir les versions courantes aux SHA observés dans R1. Le rejeu restaure les octets historiques en sortie et conserve les deux identités dans la provenance du paquet. |
| `E:/QF-C48-Relative-Jacobian-Capture` | Champs et reçus des pas 1, 12 et 471, et états imposés des pas 1 et 12, référencés dans le protocole de réduction. |
| `E:/qf_c48_cauchy_replay_030` | `diagnostic/diagnostic-fields.npz` pour l'oracle rationnel et `R1-sealed` pour l'identité originale du paquet R1. |
| `E:/qf_c48_aster_51404377` | `element`, `full`, `sites00` à `sites08` avec `manifest.json`, `input/` et `work/fields.npz` par capture. Inclure `source/`, `replay/`, `metrics.json`, `sites.json` et `probes.npz`. Les traces `probe1` à `probe4` documentent la mise au point. |

Les SHA pivots figurent dans les trois rapports. Le rejeu recalcule les correspondances sur les primaires et vérifie les empreintes des données Aster contre les agrégats scellés. Les sources historiques restaurées sont vérifiées comme données par leur SHA. Les commandes ci-dessous partent de la racine d'un checkout propre. Elles écrivent le nouveau paquet R1 hors des archives.

```powershell
$py = 'E:/QF-Solids-030-runtime-a8eb5616-c48-center/Scripts/python.exe'
$root = 'E:/qf_c48_aster_51404377'
$fresh = Join-Path 'E:/' ('qf_c48_rejeu_' + [guid]::NewGuid().ToString('N'))
& $py -I -B research/c48_cauchy/reference_r1.py --out $fresh
if ($LASTEXITCODE -ne 0) { throw 'Échec du rejeu R1' }
& $py -I -B research/c48_cauchy/check_r1.py $fresh
if ($LASTEXITCODE -ne 0) { throw 'Échec du contrôle R1' }
$pin = 'b53c1eb29e999f44e50a0151d16623e5d0c1623ea2332b02c8e1211f6c202979'
if ((Get-FileHash -LiteralPath (Join-Path $fresh 'C48-R1-fixed-H.npz')).Hash -ne $pin) {
    throw 'Empreinte du champ R1 différente'
}
& $py -I -B research/c48_aster/verify.py $root
if ($LASTEXITCODE -ne 0) { throw 'Échec de la contre-épreuve Aster' }
```

Le rejeu attend 768 entrées hors seuil face à l'archive pour QF v8, zéro face à R1, zéro pour les sondes Aster face à QF v8 et au calcul rationnel, et 145 entrées hors seuil pour le transfert des gradients face à QF v8. Les sondes placent les positions Basix au centroïde d'éléments auxiliaires P2. Le maillage global Aster conserve sa règle native à cinq points. Les sondes et le transfert numérique sont deux évaluations distinctes.

Pour refaire les captures à déplacement imposé, préparer un dossier neuf sur E:, y copier le sous-dossier `replay` scellé, puis lancer `run.py NOUVEAU/element element`, `run.py NOUVEAU/full full` et `sites.py NOUVEAU capture` avec le même Python depuis `research/c48_aster`. L'image Aster par digest doit être déjà disponible localement. Les nouvelles captures portent leurs propres manifestes et journaux. Le vérificateur scellé ci-dessus cible les captures originales.
