# Travail et indiscernabilité des données de coin

Cette note explicite deux conséquences de la dérivation après validation. Aucun champ supplémentaire n’a été évalué avec la wheel.

## La donnée manquante

La trace de ξ³ aux coins vaut ξ/4. Sa pente exacte 3ξ² y vaut 3/4. Le champ K₃₀ possède donc la même donnée de coin qu’une flèche affine de pente θ/4 et une rotation constante −3θ/4 selon x. Leur différence de flèche hθ(ξ³−ξ/4) et leur différence de rotation θ(3/4−3ξ²)eₓ sont nulles aux quatre sommets. Pourtant leur différence de cisaillement continu vaut θ eₓ/2. Le noyau de la prise de valeurs nodales contient ainsi un champ de cisaillement non nul. L’argument reste vrai si l’on remplace AC par BD.

Sur l’arête horizontale de ξ = −1/2 à 1/2, la moyenne de la rotation tangentielle de K₃₀ vaut −θ/4, celle du jumeau affine vaut −3θ/4. Les deux moyennes déduites des extrémités valent −3θ/4. Le moment d’ordre zéro de la trace tangentielle distingue ces champs. Il ne peut être déduit de leurs seuls coins sans hypothèse supplémentaire. L’utilisation d’une trace issue d’un voisin demanderait son propre contrôle de cohérence et de stabilité.

## Le travail de la variable interne

Garder les coins fixes et prendre une variation de la rotation interne δ′ dans les coordonnées v. La variation de cisaillement lié est δ′/2, celle de la rotation réelle vaut βδ′. Sur un champ de rotation constante et de pente constante donnant γ₀, la flexion est nulle à δ = 0. Le travail de cisaillement lié sur ce test interne vaut A S γ₀·δ′/2. La version cinématique brute intégrée donne A S (9/20) γ₀·δ′. Les deux coefficients suivent de la liaison et de l’intégrale de la bulle. Leurs dimensions sont celles d’un couple multiplié par un angle. Pour retourner aux coordonnées RX, RY, transformer un couple conjugué à v de composantes (cₓ,cᵧ) en (−cᵧ,cₓ).

Un effort interne nul n’est donc pas compatible avec δ = 0 et γ₀ non nul. Dans l’essai réalisé, la bulle se déplace jusqu’à annuler son action. Le constat D3 sur les cisaillements constants dépend de cette condition. Comparer un futur test chargé au problème continu exigerait de définir le travail de la charge sur l’extension interne et de justifier le lien entre les deux tests. Aucun second membre n’a été modifié ici.

## Exemple d’action et de flux

Sur la première facette AC40 intérieure, K₃₀ donne une moyenne Q de (−165,4961, 37,0501) N/m. La sous-énergie de cisaillement vaut 1,00152 × 10⁻⁷ J et celle de flexion 1,19279 × 10⁻⁶ J. Le moment moyen est quasi nul car les rotations de coin sont constantes et la moyenne du gradient de bulle est nulle. La flexion de bulle a pourtant une norme non nulle.

Pour le test UZ au coin A, le déplacement virtuel vaut 2,5 × 10⁻⁶ m. Le prolongement interne stationnaire du test introduit des rotations virtuelles même si seules les variations UZ sont non nulles aux sommets. Le travail continu vaut 1,28248 × 10⁻⁶ J. Le travail discret vaut 5,17175 × 10⁻⁶ J. Dans ce dernier, le terme virtuel de liaison vaut −4,77114 × 10⁻⁷ J. Le test continu sans prolongement aurait donné une action quasi nulle sur ce champ compatible. Les tests doivent donc être appariés.

Sur les huit carrés B1, les écarts maximaux entre actions nodales continues et discrètes après sommation des deux triangles sont 4,79034 × 10⁻³ N, 6,82009 × 10⁻⁵ N·m en RX et 4,67867 × 10⁻⁵ N·m en RY. Les composantes de diagonale et les transferts vers les arêtes extérieures se lisent séparément dans [NODAL_TRANSFER.csv](NODAL_TRANSFER.csv) et [EDGE_ACTIONS.csv](EDGE_ACTIONS.csv). Les valeurs par nœud sont des intégrales contre des tests de trace. Leur somme ne constitue pas un contrôle d’équilibre de la plaque entière.
