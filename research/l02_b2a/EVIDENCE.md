# Provenance, budgets et reproduction

| Objet | Identité |
|---|---|
| Produit B1 et cible 0.3.0 relue | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| Preuve B1 et gel scientifique | `aa3edf541a14dc27da97c71a10d585f68bc20402`, `405f78d7fe9fc3b16f645ea548c7a384e1292caf` |
| Archive B1 locale utilisée | SHA-256 `9c86a9112e041a3a1823acf217f5e246127ab9ea6247a413531a610e9833656e` |
| Archive B1 publique de secours | SHA-256 `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541` |
| Wheel B1 historique | SHA-256 `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| Modèle d’agent attesté | `gpt-6.2-sol`, niveau d’effort non attesté |
| Commit de construction | `0bf5612c2a99108897b9654d5383bd568d784457` |
| Gel final des tests et du rejeu | `bf4c101894827a2e4b542e4e2748c8baf0d63bee` |
| ZIP de ce gel | SHA-256 `b17ddb4107b63902dbbadd54c994d3853f34c60c9229b74fdcaab91ea96b725f` |
| Wheel candidate `qf_solver-0.3.0-py3-none-any.whl` | SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| Archive B2a publique, 116 fichiers inventoriés | SHA-256 `70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab` |
| Archive B2a locale complète, 155 fichiers inventoriés | SHA-256 `62cb03ff4967506c7ece3e64aab738992da911fe8d8c8e00b661ae51f968a731` |

La cible n’avait pas avancé. Les [PR #188](https://github.com/emptiesvoid-cloud/QF_solver/pull/188) et [#189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) étaient ouvertes en brouillon. Le dossier B2a est indépendant. Les 871 fichiers inventoriés du ZIP B1 ont été vérifiés puis extraits dans un dossier neuf. Les 24 modèles correspondent aux empreintes des fichiers et des modèles chargés. Pour chaque état, le rejeu compare les coordonnées et le déplacement binary64 à leurs valeurs sérialisées, puis la connectivité et la correspondance des DDL. Les SHA des états et métriques correspondent aux reçus B1. L’empreinte du ZIP B1 a été relue après la campagne.

## Construction et contrôle Windows

Le build PEP 517 utilise les blobs Git du commit de construction, extrait hors checkout. L’inventaire archive les empreintes des sources, du ZIP scientifique gelé, les flux intégraux du build et l’identité de chaque fichier installé. 649 fichiers produit et données correspondent entre Git, wheel et installation. Les trois changements de produit sont `post/stress.py`, le nouveau `post/shell_nodal_frames.py` et `io/vtu_writer.py`. Les métadonnées de distribution sont distinguées du produit. Le fichier `RECORD` est recalculé par l’installation. Python est CPython 3.13.1 sur Windows. NumPy 2.2.6 et SciPy 1.15.2 sont identiques à B1. Les imports de validation proviennent du nouvel environnement hors checkout et `pip check` réussit.

Le superviseur Windows provient du blob `11c8a03df5e56aba05e2523e00b9b6c9b7271b81` de la tête B1. Le SHA-256 de son fichier exécuté est `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1`. Le pilote [job.py](job.py) fixe 600 s par processus, 4 Gio de commit, 256 processus, un fil BLAS et 16 Mio de flux capturés au total. Il impose 2 Gio libres sur les volumes surveillés. Les seuils de disque, d’archive et de temporaire sont observés par sondage. Zéro descendant actif est attesté dans chaque reçu. Le budget ciblé total est de **120,31 s sur 1 800 s**, premiers essais et échecs compris. Le rejeu final a duré 65,49 s. Les maxima sont 800 878 592 octets de commit Job, 829 497 344 octets de RSS échantillonnée et trois processus. Construction, installation, inventaire et publication sont comptés séparément.

Premiers écarts conservés dans les reçus. Une fixture intermédiaire nommait incorrectement un matériau solide. Le premier inventaire comptait les métadonnées de distribution parmi les fichiers produit. La première commande combinant des chemins de deux volumes avec une configuration pytest `NUL` a élargi la collecte. La règle VTU de précision d’affichage de `5×10⁻¹²` existait au premier gel. Le test employait par erreur la limite `10⁻¹²` de transformation. Le premier rejeu a aussi échoué à sérialiser un booléen NumPy dans le reçu dérivé. Le second gel corrige ces deux points dans les seuls tests et banc. La wheel conserve les mêmes octets. Les critères mécaniques et d’oracle sont identiques dans les deux gels.

## Rejeu

1. L’archive B2a historique regroupait la wheel, les reçus et les résultats des six témoins. Elle n’est pas redistribuée dans cet arbre public. Son empreinte est consignée dans le tableau de provenance.
2. Les 24 états B1 ont servi à relire les champs à déplacement fixé. La comparaison avant correction est décrite dans le [relevé de référence](before-baseline.json).
3. Les contrôles historiques distinguent les données de calcul, les métadonnées d’installation et les sorties JSON, CSV et VTU. Les comparaisons de champs portent sur les axes et le contrat de moyenne.
4. La reproduction intégrale exige les pièces historiques originales et leurs dépendances. Les seuls résumés publics ne permettent pas de la réaliser. Le [rapport](REPORT.md) décrit les résultats et leurs limites.

Le dossier complet historique conservait les logs, tests, gels et exports intégraux des six témoins. Les extraits et empreintes des éditions distinguaient les octets originaux des versions préparées pour diffusion. Les corrections après gel restent reliées aux identités ci-dessus. La revue d’oracle était indépendante du transformateur sur le plan de l’implémentation, avec le même agent.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`replay-results.json`](replay-results.json)
