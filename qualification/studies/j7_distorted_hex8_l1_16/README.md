# J7 distordu sous traction répartie · prototype HEX8-L1 16×2×2

**Flèche pondérée certifiée à 2 % pour ce témoin de recherche.** La lecture de l’état scellé à deux mots donne **−493,336395462386 m**. L’erreur relative garantie est **[0 ; 0,897870 %]**, avec un maximum de 0,897869654460484 % arrondi par excès. Les quatre bilans J7 passent à 10⁻¹⁰. Le dossier voisin conserve le résultat **EXCLU à 2 %** du HEX8-SRI à divergence moyenne sur 4×2×2. [Témoin historique HEX8-SRI](../j7_distorted_sri_mean_030/README.md)

## Contrat et portée

Le résultat porte sur le prototype L1, le 16×2×2, la traction répartie gelée et la seule flèche pondérée. L1 utilise 32 paires disjointes de briques Q1, la divergence moyenne et huit points de Gauss par brique. Dans chaque paire, le couplage utilise les déplacements verticaux des trois sections pour prescrire une courbure moyenne de poids \(V_i h_i^2\). La différence entre les deux courbures locales reste libre. Les forces virtuelles incluent la dérivée de la mesure de courbure. Sur chaque paire, onze coordonnées sont condensées et douze amplitudes sont récupérées. [Contrat gelé](data/CONTRAT.md) · [Contrat machine](data/contrat-J7-L1-16.json)

Le domaine est \(0\le x\le20\) m et \(0\le y,w\le1\), avec \(z=0,04w+0,0003x(y-0,5)\) en mètres. Les 27 translations des neuf points de \(x=0\) sont fixées à zéro. Le matériau isotrope a \(E=1\) MPa et \(\nu=0,495\), stocké en binary64. La traction en bout vaut \(-400|y-0,5||w-0,5|e_z\) en N/m². Son intégration sur la trace Q1 donne neuf forces de \(-1/9\) N verticales et neuf poids de lecture \(+1/9\). Le torseur nominal en O est \((0,0,-1)\) N et \((-0,5\,;\,20\,;\,0)\) N·m. La flèche est la moyenne pondérée de \(u_z\) conjuguée à cette traction. Le signe négatif correspond au sens de la charge. [Modèle chargé](data/loaded.json)

Le code produit de référence est `1401d8e786b6ffeaff36ba82372f0201fff1a76e`. La wheel a fourni le modèle, les appuis et les forces. Le calcul sous charge a utilisé l’assemblage L1 externe, une factorisation LU en binary64 et une accumulation à 70 chiffres. Le journal de capture identifie une résolution L1 initialisée à zéro, suivie d’une relecture dans un autre processus. Le [reçu READY](data/READY.json) précède la [réservation](data/reservation.json). Le [ledger](data/ledger-final.json) est **COMPLETE**, 1/1, zéro retry. La [validation](data/validation.json) conclut **ARCHIVE_VALID** après 27,31 s et un pic RSS arbre de 427,93 Mio. [Capture](data/capture.json) · [État scellé](data/state.npz) · [Provenance](provenance.json)

### Flèche, équilibre et stabilité

Le module continu est compris entre 488,946295052500320811 et 493,821700198167070863 m, aux arrondis extérieurs. Le dossier utilise les fractions exactes Hxy pour le problème continu avec la même géométrie nominale, le même matériau, le même encastrement et la même traction. Pour \(d=|D|\), le module relu appartient à \([L,U]\). Le minimum d’erreur relative possible est donc zéro. Le maximum est calculé aux deux extrémités, avec le module de la référence au dénominateur. Le seuil \(1/50\) est inclusif. [Certificat continu Hxy](data/certificat-Hxy.json.gz)

| Contrôle | Défaut absolu | Dénominateur | Ratio majoré | Verdict à 10⁻¹⁰ |
|---|---:|---:|---:|---|
| Énergie, \(\lvert u^\mathsf{T}Ku-u^\mathsf{T}F\rvert/2 \) | 1,2019342×10⁻²² J | 246,668197731193 J | 4,872677×10⁻²⁵ | PASS |
| Résidu libre, norme 2 | 2,4271936×10⁻²¹ N | 1 N | 2,427194×10⁻²¹ | PASS |
| Résultante des forces et réactions, norme 2 | 6,0575776×10⁻²⁵ N | 1 N | 6,057578×10⁻²⁵ | PASS |
| Moment des forces et réactions en O, norme 2 | 1,0542052×10⁻²³ N·m | 6,666666666667 N·m | 1,581308×10⁻²⁴ | PASS |

Les 32 paires ont six mouvements rigides, un rang déformable de 30 sur 36 et un bloc interne de rang 11. Le facteur libre compte 432 directions indépendantes. La congruence dyadique exacte du système libre, corrigée des écarts d’arrondi et de réintégration, donne \(\lambda_{\min}>5,06071976438\times10^{-5}\) N/m. Elle certifie le rang 432/432. Le diagnostic historique par SVD de \(K_{64}\) compte 431 directions au seuil 2,25930×10⁻⁴ N/m. La plus petite rigidité positive observée est 5,24200×10⁻⁵ N/m, sous ce seuil. [Spectre et borne](data/spectrum.json) · [Reçu du contrôle dyadique Terra](data/recu-positive-f8239c72d2224f918a76e77915ba7dc1.json.gz)

Terra a recalculé les actions des 32 paires à partir de la géométrie stockée et des déplacements à deux mots. Les deux précisions retrouvent la même fraction de flèche et le classement à 2 %. Les 27 réactions concordent à 2,34×10⁻⁶¹ N près. Les intégrales d’intervalle des 32 matrices sont les entrées scellées du rejeu. Le calcul refait leur contraction avec l’état, l’assemblage libre et la positivité à partir des coefficients et du témoin de congruence. [Audit à 90 chiffres](data/recu-jacobian-a703039abf9745978250b581c8b61e57.json.gz) · [Audit à 110 chiffres](data/recu-jacobian-f3e1f24e51e7459e9fb6d6dfd7d744a8.json.gz)

### Limites des témoins à champ imposé

- **Cisaillement à pente inversée.** Deux champs partagent les mêmes 36 translations nodales sur les trois sections. Le champ de cisaillement physique porte 4,354793757 mJ en \(xz\), que L1 réduit pratiquement à zéro. La liaison ne distingue pas ces deux champs.
- **Flexion gauchie et divergence moyenne.** Pour la paire gauchie à deux pas de 1,25 m, L1 donne 1,523485 µJ et la référence à divergence moyenne 1,523330 µJ, contre 114,837403 µJ pour la loi complète sur le même champ. Le déficit L1 vaut **98,67 %**. Ces valeurs portent sur le travail \(u^\mathsf{T}Ku\).

## Rejeu et provenance

Depuis la racine du dépôt, avec Python standard 3.11 ou supérieur.

~~~text
python -I -S -B qualification/studies/j7_distorted_hex8_l1_16/verify.py
python -I -S -B qualification/studies/j7_distorted_hex8_l1_16/verify_limits.py
python -I -B qualification/studies/j7_distorted_sri_mean_030/verify.py
~~~

Les deux premiers scripts lisent uniquement des chemins relatifs à leur fichier. Ils vérifient les empreintes des pièces publiées, les liens scellés entre l’état et le ledger, la lecture exacte des deux mots, les bilans par intervalles et les références analytiques des deux contre-exemples. Ils terminent avec zéro réservation et zéro résolution sous charge. Le troisième script relit le témoin HEX8-SRI déjà présent.

Le dossier contient toutes les pièces nécessaires à ce rejeu. Pour consulter les journaux complets, le banc d’origine et son manifeste d’exécution, demander au dépositaire de la campagne la copie de `J7-L1-16.zip` conservée au dossier `QF-J7-HEX8-EAS-L1-16`. Vérifier son SHA-256 `7e01315ee1b632ff2fb46d99fc96efc1ed9d6da9a4d5855182bb0e36c27bbde0`, puis les empreintes de `manifeste-preuves.json` à l’intérieur. La sélection publiée conserve les octets d’origine. Pour le certificat, la relecture, les reçus Terra et les preuves locales emballés en gzip, les octets JSON d’origine se retrouvent par décompression. [Empreintes et sélection](provenance.json)
