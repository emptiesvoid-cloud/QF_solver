# MITC3 · Le premier défaut compatible est cubique

**L02-B3f · Diagnostic local de la plaque de 2 mm.** Le cisaillement lié restitue le zéro de Kirchhoff jusqu’à la flèche quadratique. Au degré trois, les données des coins ne permettent plus de distinguer certains champs de Kirchhoff d’un cisaillement réel. La bulle atténue les deux. Leur interaction prédit l’erreur moyenne de l’interpolant B3e, avant équilibre.

Sur **12 792 carrés réservés**, aucun signe erroné parmi 25 494 composantes significatives. Le plus grand écart de norme des quatre groupes est **0,120 %** et le cosinus minimal vaut **0,999999948**. Le seul terme cubique surestime la norme de 37,8 à 38,7 %. La cause du défaut périphérique après équilibre reste ouverte.

## 1 · Périmètre et contrôles

Le banc réutilise la wheel B1 authentifiée et les archives B3e de la plaque 1 × 0,8 m, avec E = 70 GPa, ν = 0,30 et q₀ = −1 N/m². Les coordonnées sont centrées sur chaque carré, avec ξ = (x−xc)/h et η = (y−yc)/h. La flèche de base vaut hθP pour θ = 10⁻⁴ rad. Les rotations sont décrites par v = (RY, −RX) et γ = ∇w + v. Q = Sγ, avec S = (5/6)Et / [2(1+ν)].

Le [protocole](PROTOCOL.md) fixe deux positions par pas, leur contrepartie de diagonale opposée et les échelles de contrôle. Les huit configurations proviennent des archives. Seize captures élémentaires ont servi à toute la campagne. Seule l’élimination locale de deux inconnues est utilisée. Aucun calcul mécanique global, appel à l’API publique, nouveau maillage ou changement de produit.

![Carrés appariés et points de liaison](figures/01-cellules.png)

La reconstruction indépendante en XY reproduit les seize matrices archivées à 2,16 × 10⁻¹⁵ près après normalisation. L’écart d’action maximal rapporté à |K| |u| est 3,47 × 10⁻¹⁵. Le pire contrôle, sur Q de l’interpolant rapporté à Qr, atteint 3,48 × 10⁻¹⁰ pour une cible de 10⁻⁸. Les six mouvements rigides passent sur les seize facettes. Les maxima sont 7,11 × 10⁻¹⁴ N, 1,46 × 10⁻¹⁶ N·m aux coins, 8,20 × 10⁻²⁰ J, 4,07 × 10⁻²⁰ en cisaillement, 2,78 × 10⁻¹⁷ m⁻¹ en courbure et 2,04 × 10⁻²⁰ en perçage.

## 2 · Ce qui manque sur une arête

Paramétrons une arête i→j par t entre 0 et 1. Pour v = −∇w, la circulation discrète m = wⱼ−wᵢ + (Xⱼ−Xᵢ)·(vᵢ+vⱼ)/2 est l’intégrale de w′ diminuée de sa quadrature par trapèze. Si w = a₀+a₁t+a₂t²+a₃t³, alors **m = −a₃/2** en mètres. L’erreur de la pente moyenne disparaît jusqu’au degré deux. La combinaison des circulations et du terme de rotation donne le champ lié sur la facette, comme le détaille la [dérivation](DERIVATION.md).

![Circulation exacte et corde des rotations](figures/02-kirchhoff.png)

**Ambiguïté des données nodales.** Sur les quatre sommets, ξ = ±1/2. Le champ compatible w = hθξ³, v = −3θξ² eₓ a exactement les mêmes valeurs nodales que w = hθξ/4, v = −3θ eₓ/4. Le premier a γ = 0 partout, le second γ = −θ eₓ/2 partout. À charge interne nulle, tout opérateur déterministe utilisant ces seules valeurs donne la même réponse aux deux champs sur chaque demi-carré. Une reproduction simultanée exacte demanderait de l’information supplémentaire ou une restriction des champs cibles. Cette conséquence des données de coin ne dépend pas d’un réglage de la bulle.

## 3 · À quel degré apparaît l’erreur

D0 désigne le champ continu. D1 utilise les P1 bruts. D2 applique les six liaisons avec la rotation interne égale à la moyenne des coins. D3 utilise la rotation stationnaire sans charge interne et le cisaillement lié du produit. D4 évalue la cinématique brute avec exactement cette rotation. Le tableau donne le premier degré de monôme échouant au test RMS/θ ≤ 10⁻⁸ par famille. Pour K et G, le degré est celui de w.

| Famille | D1 | D2 | D3 | D4 |
|---|---:|---:|---:|---:|
| Flèche seule | 2 | 2 | 1 | 1 |
| Rotation x seule ou y seule | 2 | 1 | 0 | 0 |
| Flèche et rotations de même degré | 2 | 1 | 0 | 0 |
| K, Kirchhoff compatible | 2 | 3 | 3 | 2 |
| G, Kirchhoff augmenté d’une cisaille constante | 2 | 3 | 0 | 0 |

Les résultats sont identiques en degré sur les seize facettes. [FIRST_DEFECTS.csv](FIRST_DEFECTS.csv) distingue le test de moyenne de celui du champ et conserve tous les monômes en échec. La flèche constante rigide et les affines de Kirchhoff passent. Un champ affine de rotation indépendante tel que vₓ = θη est exact en D1 mais son erreur D2 vaut 0,33328 θ en RMS sur le carré AC40 intérieur. Le terme de torsion lié porte le facteur historique 3ε avec ε = 10⁻⁴.

![Moyennes signées des cinq lectures](figures/03-champs.png)

| Champ K | RMS D1 / θ | RMS D2 / θ | D3 à 25 mm / θ | D3 à 12,5 mm / θ |
|---|---:|---:|---:|---:|
| ξ² ou ξη | 0,577350 | < 10⁻¹⁵ | < 10⁻¹⁵ | < 10⁻¹⁵ |
| ξ³ | 0,500000 | 0,500000 | 0,037795 | 0,121931 |
| ξ²η | 0,288675 | 0,235702 | 0,013494 | 0,046065 |

Valeurs des carrés AC intérieurs. L’échange x↔y complète la base. Pour K quadratique, le pire RMS D3/θ des seize facettes est 4,16 × 10⁻¹⁶. Les quatre cubiques échouent. La croissance de ces erreurs normalisées avec le raffinement concerne des monômes remis à l’échelle par h à chaque pas. Pour une flèche physique lisse fixée, le coefficient de cisaillement associé aux dérivées troisièmes porte aussi h².

## 4 · Ce que modifient la liaison et la bulle

La bulle β = 27λ₁λ₂λ₃ transmet δ/2 au champ lié et βδ à la lecture brute. La différence D3−D4 isole la liaison à rotation identique. Pour g moyenne de D2, la stationnarité donne δ = 2(Fσ−Id)g. Elle laisse intacte la fluctuation liée autour de la moyenne et multiplie celle-ci par Fσ = f Id + σ k P. P échange les composantes. Les deux valeurs propres fⱼ = Hⱼ/(Hⱼ+S/4) sont inférieures à un. Le résidu interne normalisé maximal vaut 2,03 × 10⁻¹⁵, soit au plus 3,08 × 10⁻¹⁵ N·m en valeur absolue.

| h | f parallèle | f normal | k | Erreur D3 sur γ = θ eₓ |
|---|---:|---:|---:|---:|
| 25 mm | 0,057250 | 0,090278 | −0,016514 | 92,6383 % |
| 12,5 mm | 0,195435 | 0,284153 | −0,044359 | 76,1499 % |

Une cisaille uniforme est reproduite en D2 pour K de degré ≤ 2 augmenté d’une constante. Elle est atténuée en D3. Une rotation interne virtuelle ferait travailler ce champ constant. La prescription des seuls coins avec second membre interne nul ne constitue donc pas un test complet d’équilibre sous charge cohérente. Aucune erreur d’élimination ne ressort des mesures.

![Transmission de la moyenne et erreurs de cisaillement](figures/04-condensation.png)

Sur les huit carrés du mode B1, les plages de RMS de l’erreur en N/m sont 51,76–182,79 en D1, 0,497–6,742 en D2, 0,0799–0,3040 en D3 et 51,76–182,77 en D4. Pour séparer la pente de la rotation, appliquer la même liaison Π aux deux erreurs P1 et à γ exact. La somme vectorielle de Π(∇w₁−∇w), Π(v₁−v), Πγ−γ et δ/2 donne D3−D0. [Les produits signés](REPRESENTATION_CHANNELS.csv) montrent une opposition des deux premiers termes sur les seize facettes B1. La norme du terme de rotation représente 6,52 à 7,61 fois celle du terme de pente. Le défaut de liaison sur γ continu seul représente 0,048 à 0,540 % de la norme des deux erreurs nodales liées combinées. Les 7 120 identités quadratiques D5 ferment à 6,61 × 10⁻¹² ou mieux, avec les échelles du protocole.

## 5 · Prédire le mode B1 avant équilibre

Pour σ = +1 sur AC et −1 sur BD, la [moyenne de Q](ORIENTATION_TERMS.csv) vaut S [f p + σ k Pp + (f_d/3)(Pr + σr)]. p réunit les pentes et la rotation moyenne, r est le quart de la différence alternée des rotations des coins. Pour ξ³ compatible, p/θ = (−1/2,0) et r = 0. Le couplage transverse apparaît sous condensation. Pour ξ²η, p = 0 et r/θ = (−1/2,0). La diagonale intervient dès D2 et la moyenne D3/θ vaut −f_d(σ,1)/6.

Le [développement gelé](TAYLOR_EXPANSION.md) additionne trois vecteurs en N/m. Le premier mesure l’atténuation de la cisaille physique constante au centre, le deuxième provient de la partie compatible cubique et le troisième de la variation quadratique de la cisaille physique. L’ordre deux de γ associe w de degré trois aux rotations de degré deux. À l’échelle de la facette, le reste relatif atteint 4,72 %. L’ordre suivant, réservé au contrôle du reste avec w de degré quatre, ramène ce maximum à 0,207 %.

![Interférence des termes et reste de Taylor](figures/05-ordres.png)

Rapportés à l’intégrale quadratique B3e complète, les carrés du terme cubique valent 192,17 % puis 189,87 %, ceux du terme constant 16,70 % puis 15,89 %. Leur produit croisé doublé vaut −108,82 % puis −105,75 %. Les autres termes et croisements figurent dans [HISTORICAL_SHARES.csv](HISTORICAL_SHARES.csv). Les normes prédites au carré divisées par l’intégrale historique valent 100,094 % et 100,019 %. Ces rapports incluent la troncature. Les parts réellement observées des moyennes sont **99,8543 % et 99,9603 %** pour des erreurs globales historiques de **226,6868 % et 191,0154 %**. La formule trigonométrique non tronquée concorde avec les moyennes à 1,28 × 10⁻¹¹ près en relatif.

![Composantes paires et impaires de l’erreur moyenne](figures/06-orientation.png)

Le terme impair en σ change de signe à position identique. Son carré rapporté à l’intégrale B3e représente 15,95 % à 25 mm et 17,78 % à 12,5 mm. Le produit global pair–impair est négligeable sur chaque grille complète. L’égalité des normes AC et DAM de l’interpolant est donc compatible avec un changement local marqué. Sur la cellule sud à 25 mm, la composante x passe de −0,07930 à +0,06754 N/m. À 12,5 mm elle passe de −0,07308 à +0,06830 N/m.

## 6 · Validation sans ajustement

Les deux positions de dérivation sont exclues de chaque grille et de chaque triangulation. Seuls les tableaux de moyennes historiques sont relus. Le seuil de signe est 0,01 Qr avec Qr = |q₀|/(2√(α²+β²)). Le test porte sur les moyennes vectorielles de Qh−Q exact.

| Groupe | Carrés réservés | RMS B3e en N/m | RMS prévu en N/m | Écart de norme | Reste vectoriel relatif |
|---|---:|---:|---:|---:|---:|
| AC40 | 1 278 | 0,225116 | 0,225386 | 0,11992 % | 0,12416 % |
| DAM40 | 1 278 | 0,225223 | 0,225493 | 0,11989 % | 0,12412 % |
| AC80 | 5 118 | 0,189855 | 0,189912 | 0,02960 % | 0,03055 % |
| DAM80 | 5 118 | 0,189878 | 0,189934 | 0,02960 % | 0,03055 % |

![Amplitudes mesurées et prédites sur les deux grilles](figures/07-raffinement.png)

Le rapport RMS fin/grossier est prédit à 0,84261 contre 0,84337 sur AC et 0,84231 contre 0,84307 sur DAM. Les contrôles séparés du bord, de l’intérieur et de la différence BD−AC passent aussi. Sur les 638 et 2 558 paires de diagonales opposées, les écarts de norme du contraste sont 0,04790 % et 0,01367 %. La prédiction cubique isolée échoue avec 658 signes erronés et plus de 37 % de surestimation. Les [résultats négatifs](VALIDATION.csv) sont conservés.

![Écart signé en millinewtons par mètre pour chaque composante réservée](figures/08-validation.png)

## 7 · Travail virtuel et effet du bord

Les [12 816 variations](INTERFACE_VIRTUAL_WORK.csv) couvrent neuf tests physiques par triangle et par champ, avec la même extension interne dans la lecture continue. Le bilan par parties discret inclut le travail du changement de déformation virtuelle liée. Les écarts normalisés maximaux sont 1,65 × 10⁻¹⁵ en continu, 4,10 × 10⁻¹⁶ en discret et 3,40 × 10⁻¹⁵ face à l’action matricielle. Les tractions continues des deux côtés de la diagonale se compensent à 1,08 × 10⁻¹⁵ près.

Sur l’interpolant B1, l’écart d’action nodale après réunion des triangles atteint 4,79 × 10⁻³ N. Au coin A de AC40 sud, la composante UZ issue des deux rives de la diagonale vaut −3,57 × 10⁻⁴ N en discret et −2,17 × 10⁻¹⁹ N en continu. Le bilan complet tient compte des arêtes extérieures, des termes de volume et de la liaison. Un saut de contrainte est admissible en C⁰. Cet interpolant n’est pas à l’équilibre.

![Densité d’erreur au premier anneau avant et après équilibre](figures/09-bord.png)

Pour les monômes identiques translatés du sud vers l’intérieur, la variation maximale de RMS/θ est 2,58 × 10⁻¹⁵. Sur AC80, le premier anneau porte 5,71 % de l’erreur quadratique initiale pour 5,55 % de surface. Il porte 96,24 % après équilibre, aussi bien en MIXTE qu’en TRACE. Le rapport des densités d’erreur bord/intérieur passe de 1,032 à environ 436. Sur AC40 la part passe de 11,45 % à 92,88 %. La prédiction initiale n’explique pas cette redistribution collective.

## 8 · Décisions et portée

| Hypothèse | Décision | Motif |
|---|---|---|
| H1 · P1 | PARTIALLY_SUPPORTED | Défaut nodal prépondérant en amont. La liaison annule les quadratiques compatibles et la stationnarité agit sur la cisaille physique. |
| H2 · MITC | CONFIRMED_IN_SCOPE | Écarts D2−D1 et D3−D4 à rotations internes identiques dans chaque paire. |
| H3 · Condensation | CONFIRMED_IN_SCOPE | Atténuation de la moyenne, compensation ou aggravation selon la cible. |
| H4 · Orientation | CONFIRMED_IN_SCOPE | Termes impairs k Pp et f_d r/3 déterminés et validés. |
| H5 · Prédiction | CONFIRMED_IN_SCOPE | Tous les critères primaires passent avec les trois termes. |
| H6 · Bord à l’équilibre | INCONCLUSIVE | Aucune singularité intrinsèque des monômes de bord observée. La réponse collective reste à expliquer. |

La [réserve de sous-énergie](SHEAR_ENERGY_ROUNDOFF.md) est partiellement expliquée. La [contre-vérification](EVIDENCE.md) a identifié puis permis de corriger quatre entrées affines du banc G. Les prédictions et les champs K restent identiques octet par octet. Les [limites historiques](LIMITATIONS.md) demeurent, y compris les quatre échecs de résidu fin. MITC3 reste expérimental.

## 9 · Expérience minimale proposée pour B3g

Établir sur les mêmes deux demi-carrés la condition de reproduction d’un couple de champs indiscernables aux coins. Partir de ξ³ compatible et de son jumeau affine cisaillé. Tester sur papier l’information supplémentaire minimale, par exemple un moment de rotation tangentielle issu d’une trace indépendante ou de la compatibilité avec un voisin. Vérifier séparément la charge conjuguée de la bulle pour le cas uniforme. Étendre le contrôle à ξ²η sur AC et BD. Une conception locale devrait préserver mouvements rigides, flexion quadratique compatible, cisaillement physique, travail virtuel cohérent, invariance de repère et stabilité sans mode nul parasite. Aucune modification de la condensation n’est justifiée par sa seule transmission du défaut. B3g n’a pas été lancé.
