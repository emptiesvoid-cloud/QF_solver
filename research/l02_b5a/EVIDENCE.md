# Inventaire des preuves

Voir [PR #202](https://github.com/emptiesvoid-cloud/QF_solver/pull/202) pour B5a et [PR #199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) pour les deux états B5. B5a relit ces états sans nouvelle résolution globale. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique. Documents conservés. [Rapport](REPORT.md) · [Méthodes historiques](METHODS.md).

## Identités vérifiées

| Objet | Référence |
|---|---|
| Cible distante à l'enregistrement | [69841812d1f9c9f76eec5a017dff1a72c1cbe530](https://github.com/emptiesvoid-cloud/QF_solver/commit/69841812d1f9c9f76eec5a017dff1a72c1cbe530) |
| Base actualisée avant publication | [fdb56ef3d2c6e2d65e66319e88cb91567a14f1c9](https://github.com/emptiesvoid-cloud/QF_solver/commit/fdb56ef3d2c6e2d65e66319e88cb91567a14f1c9), consolidation B3a/B3b |
| États immuables de [#199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) | [bee544960da6120c5d5ff09725b0224d2820f641](https://github.com/emptiesvoid-cloud/QF_solver/tree/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5) |
| Archive B5 | SHA-256 `7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6` |
| Wheel B2a historique | SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| Construction de la wheel | [0bf5612c2a99108897b9654d5383bd568d784457](https://github.com/emptiesvoid-cloud/QF_solver/commit/0bf5612c2a99108897b9654d5383bd568d784457), archivée par [#190](https://github.com/emptiesvoid-cloud/QF_solver/pull/190) |
| Transport B4a consulté | [824a450b40c9bfb6e297783ea2be4abb373fd016](https://github.com/emptiesvoid-cloud/QF_solver/commit/824a450b40c9bfb6e297783ea2be4abb373fd016) |
| Enregistrement B5a | [PREREGISTRATION.json](PREREGISTRATION.json), SHA-256 `6b18da2dcfc1eb9c715b04a11f433ecc494492217fa4860c22688021ecefc8df` |

Le changement de base du dépôt porte sur des preuves MITC3 et leur lanceur. La source mécanique reste celle de la wheel historique. Les 56 objets Git du répertoire B5 sont identifiés dans [PROVENANCE.json](PROVENANCE.json), dont les 55 entrées de son manifeste et le manifeste lui-même. Les 104 membres indexés du ZIP interne et les neuf reçus historiques sont vérifiés. Les 649 entrées de l'inventaire de sources conservé dans B5 sont confrontées aux objets Git de construction. Les 570 membres des deux paquets installés sont comparés à la wheel et aux blobs correspondants. Le reçu historique de construction porte aussi ses propres comptes, dont le périmètre est différent.

Les [références historiques de B5](https://github.com/emptiesvoid-cloud/QF_solver/blob/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5/REFERENCES.md) fixent la géométrie, les lectures et la provenance des estimations. Les dossiers [B1](https://github.com/emptiesvoid-cloud/QF_solver/pull/189), [B4](https://github.com/emptiesvoid-cloud/QF_solver/pull/193) et [Q2](https://github.com/emptiesvoid-cloud/QF_solver/pull/196) servent à borner la portée. Aucun état de ces campagnes ne participe aux calculs.

## Carte de lecture

| Question | Fichiers |
|---|---|
| Règles enregistrées | [Protocole](PROTOCOL.md), [six profils](VIRTUAL_FIELDS.json), [H1 à H5](HYPOTHESES.json) |
| Rigidité et précision numérique | [Audit](AUDIT.json), [quatre blocs](ENERGY_CLOSURE.csv), [six régions B5](REGION_COMPARISON.csv) |
| Géométrie, plis, section | [Conventions](GEOMETRY_FRAMES.md), [N1](kinematics-N1.json), [N2](kinematics-N2.json), [sections](SECTION_ROTATIONS.csv), [nœuds communs](COMMON_NODES.csv), [plis](FOLDS.csv) |
| Moments et cisaillement lié | [Torseurs](SECTION_TORSORS.csv), [arêtes](EDGE_TRANSFER.csv), [bandes](STRIP_TRANSFER.csv), [zones](REGION_TRANSFER.csv), [identités](TRANSFER_CHECK.json) |
| Travaux virtuels | [Travaux par profil](VIRTUAL_WORK.csv), [décomposition par zone](WORK_DECOMPOSITION.csv), [écarts par bande](WORK_CHANGES.csv) |
| Projections physiques | [Membrane](MEMBRANE_DECOMPOSITION.csv), [flexion](BENDING_DECOMPOSITION.csv), [cisaillement](SHEAR_DECOMPOSITION.csv), [perçage](DRILLING_DECOMPOSITION.csv), [rotation](ROTATION_DECOMPOSITION.csv) |
| Détail local | [Empreintes](MACROCELLS.csv), [moyennes signées](FIELD_MEANS.csv), [carrés et produits](KINEMATIC_DIAGNOSTICS.csv), [fermetures N1](identities-N1.json), [N2](identities-N2.json) |
| Contrôle indépendant | [Seconde implémentation](check.py), [résultats](INDEPENDENT.json), [comptage et cohérence](TABLES.json), [sensibilité](COMPLIANCE_SENSITIVITY.md) |
| Restrictions et suite | [Limites et B5b proposé](LIMITATIONS.md) |

Les cartes et les figures sont numérotées de 01 à 09 dans [figures](figures). Les abscisses et largeurs sont en mètres. Les orientations sont en radians sauf colonnes deg. Les numéros des éléments, nœuds, bandes et segments commencent à zéro. La partie « mean » d'une zone additionne les contributions des moyennes de ses empreintes, non une unique moyenne sur toute la zone.

## Structure du ZIP public

- **B5/** conserve le dossier Git original et la copie identique à l'octet près de la wheel extraite de l'archive interne. Le ZIP B5 contient les deux modèles, les coordonnées et connectivités, les CSR, les états, exports, réservations, reçus et sources historiques.
- **study/** contient les documents, codes, figures, tables et reçus de B5a avant emballage. **supervisor/** contient les deux modules Windows aux empreintes épinglées par B5. **incident/** conserve le script antérieur à la correction du chemin.
- **arrays/** contient six NPZ. Les fichiers native-N* conservent les actions par élément, bloc, nœud et DDL, les énergies matricielles et intégrées, les bases et les actions assemblées. Les points-N* contiennent les opérateurs appliqués, les poids, couples rotation/spin, cisaillements bruts, profils et travaux. Ordre des colonnes de déformation selon [DERIVATION.md](DERIVATION.md), puis perçage. L'index de champ commence par l'état réel puis T1 à T4, R et Z. Les projection-N* donnent les intégrales par empreinte, les moyennes et les travaux par bande.
- **INDEX.json** couvre par SHA-256 chaque membre utile. Le manifeste Git externe couvre à son tour le ZIP et les fichiers à plat. Le reçu du rejeu de l'archive finale est externe au ZIP afin d'éviter l'autoréférence.

## Supervision

[Les reçus](RECEIPTS.json) lient chaque Job à sa commande, ses sources présentes à l'instant de l'appel, ses journaux, son horloge et son pic de commit. Les huit Jobs de production des preuves, incident compris, ont consommé 21,359 s cumulées. Le pic est de 410 439 680 octets pour une limite de 2 147 483 648. Un seul fil BLAS, verrou exclusif, aucun descendant actif à la fermeture de chaque Job. Le premier lecteur de tableaux de la phase graphique a échoué avant tracé sur l'addition d'un chemin Windows et d'une chaîne. La correction des parenthèses a permis la lecture des tables inchangées. Le code de sortie 1 du Job 07 reste publié.

La supervision des traitements locaux est distincte des workflows hébergés du dépôt. Les trois contrôles obligatoires GOV-030-C, leurs URL et leurs conclusions réelles sont suivis dans le brouillon de PR. Ils ne constituent pas une qualification mécanique du crochet. Le journal complet de campagne et les deux versions du lecteur sont également conservés dans l'archive Owner locale.


**Portée des documents publics.** Consulter [`l02_b5a-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_b5a-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`SHA256SUMS`](SHA256SUMS)
