# L02-B3f · Protocole prospectif

Diagnostic hors résolution sur le seul interpolant B1 de la plaque de 2 mm. Les agrégats B3e et les identités B3a/e sont connus au départ. Les contrôles hors échantillon ne constituent donc pas une étude aveugle.

## Périmètre et sélection

[Huit configurations](SELECTION.json), numérotation depuis zéro des nœuds, triangles et cellules. Sur chaque grille historique, retenir la cellule de parité i+j impaire la plus proche de (1/3, 0,8/3) m parmi les cellules de la rangée sud hors coins, puis parmi les cellules strictement intérieures. Distance euclidienne des centres, départage par i puis j croissants. Les mêmes indices dans AC et DAM donnent respectivement AC et BD. Les valeurs d’erreur ne sont pas un critère. Indices 40 (13,0) et (13,10), indices 80 (27,0) et (26,21).

Un seul relevé des opérateurs locaux de la wheel B1 sur ces seize facettes. Les calculs suivants utilisent les tableaux capturés. Vérifier les quatre contributions élargies, la condensation, les matrices et actions B3e des champs I et MIXTE, puis les six mouvements rigides. Un échec de ces conditions suspend l’attribution. Les valeurs B3e ne servent à aucun ajustement. Seuls les systèmes internes 2 × 2 sont autorisés. Zéro appel à l’API de résolution, zéro assemblage ou factorisation globale. Un fil BLAS, un Job Windows à la fois, plafond 2 Gio de commit, durée cumulée de 3 600 s à partir de l’ouverture. Aucun changement de produit ou de critère.

## Mesures et échelles

Les [86 champs](MANUFACTURED_FIELDS.json) sont évalués triangle par triangle. θ = 10⁻⁴ rad, déplacement hθ, gradient θ, courbure θ/h, Q de référence Sθ et moment Dθ/h. Pour les actions de rotation, échelle θ(Sh²+D), pour UZ Sθh. Énergie Us de référence Sθ²h², Ub de référence Dθ². Contrôle rigide par Etθh, Etθh² et Etθ²h² pour forces, couples et énergie, avec perçage rapporté à θ. Pour les témoins B1 d’amplitude physique fixe, échelle Qr = |q₀|/(2√s) avec s=α²+β². Unités SI.

Critère 10⁻⁸ sur les erreurs normalisées des opérateurs, des mouvements rigides et sur le RMS de reproduction divisé par θ. Pour les matrices et actions archivées, diviser le maximum absolu par le maximum du bloc ou de |K||u|, avec échelle du champ sur les opérandes théoriquement nuls. Conserver les écarts non normalisés. Le premier degré d’une famille est le plus petit exposant total tel qu’au moins un monôme échoue sur au moins une facette. Les suites G sont classées par degré de w. Distinguer moyenne et RMS, exactitude du champ et accord entre deux évaluations. Conserver les échecs de reproduction même en cas d’accord des deux calculs.

D0 continu, D1 P1 brut, D2 lié à δ nul, D3 lié stationnaire sans force interne, D4 brut avec le même δ que D3. D1, D2 et D4 sont des lectures locales diagnostiques. Exiger une fermeture de 10⁻¹⁰ pour les identités quadratiques rapportées à la somme des magnitudes des termes, avec plancher 10⁻²⁰ θ² en cas de zéro. Les comparaisons physiques intègrent les polynômes par Duffy 8 × 8 et les arêtes par Gauss 8. La rigidité garde la règle historique à sept points. Pour chaque facette, comparer les neuf variations indépendantes de w, RX, RY, avec la même extension stationnaire des rotations dans la lecture continue. Conserver les actions et les travaux des arêtes. Témoins d’arrondi fixés aux deux triangles de AC80 intérieur et DAM80 sud, sur I, MIXTE et TRACE.

## Hypothèses et décision

- H1. Départager erreurs de flèche et de rotation, selon le premier degré non reproduit en D1 et la fraction transmise en D3. Éviter une attribution principale lorsque des termes se compensent.
- H2. Une différence RMS supérieure à 10⁻⁸ θ entre D1/D2 ou D4/D3, prédite indépendamment, identifie une action propre du lien.
- H3. Évaluer la variation de norme entre D2 et D3 et le signe des produits avec D2−D0. Exiger la stationnarité. L’amplitude d’une erreur et celle du champ sont distinctes.
- H4. Vérifier somme et différence AC/BD des moyennes à position identique et distinguer les termes pairs et impairs en σ.
- H5. Prédiction primaire par ordre 0 et 2 en h de l’erreur moyenne sur la cellule, y compris le cisaillement physique. Conserver séparément la part de Kirchhoff cubique seule. Sur chaque grille et chaque triangulation, exclure de la validation les deux positions de dérivation. Exiger le signe juste pour chaque composante mesurée dépassant 0,01 Qr en valeur absolue, un cosinus pondéré ≥ 0,99 et une erreur d’amplitude L² ≤ 10 %. Exiger également une norme du reste vectoriel ≤ 10 % et les fermetures annoncées. Rapporter séparément les anneaux, les intérieurs, le saut d’orientation et les deux tailles. La validation ne lit que les tableaux historiques après gel de la dérivation.
- H6. Comparer les erreurs normalisées des monômes translatés, la structure des travaux d’arête et les parts d’erreur avant et après équilibre. Un effet propre au bord exigerait un contraste irréductible à la position dans le mode, à la taille et à l’orientation. Aucune conclusion causale sur la réponse collective sur cette seule base.

Pour la seconde voie, utiliser des identités arithmétiques issues des arêtes, des moments exacts de monômes, des valeurs propres et une dérivation distincte du mode. Pas de nouvelle comparaison native. Aucun nouveau maillage. Les preuves conservent les réserves B3c/e et la portée de B3d.
