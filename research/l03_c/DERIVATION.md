# Oscillateur libre TET4 et propagateur Newmark

Le déplacement affine induit par la translation UX du nœud 1 porte une unique déformation normale εₓₓ. Pour le tétraèdre unité, le gradient de la fonction de forme du nœud 1 vaut (1,0,0) et le volume vaut 1/6 m³. Les deux constantes de Lamé donnent k=(λ+2μ)/6=612500000000/13 N/m. La masse consistante scalaire diagonale vaut ρV/10=130 kg. Ces opérandes sont ceux du problème discret avec tous les autres DDL bloqués. En particulier, la masse diagonnale de la structure réduite vaut 130 kg alors que la masse physique totale vaut 1 300 kg.

Avec ω²=k/m et f₀=ω/(2π), u(t)=U₀ cos(ωt), v(t)=−U₀ω sin(ωt), a(t)=−ω²u(t). À l’état initial, a₀ est déterminée par l’équilibre, à charge nulle. L’énergie mécanique vaut E₀=kU₀²/2. Les contributions sont Ec=mv²/2 et Ep=ku²/2.

Pour β=1/4 et γ=1/2, les deux relations cinématiques de Newmark se combinent avec aₙ=−ω²uₙ en la règle trapézoïdale sur (u,v). Posons r=ωh/2. Dans les coordonnées (u,v/ω), le propagateur exact de la grille est

```text
             1      [ 1-r²    2r   ]
A(h) =  ------------[              ] .
         1 + r²     [ -2r    1-r² ]
```

La matrice est orthogonale. L’angle de rotation par pas est θ=2 atan(r). La solution exacte de Newmark est obtenue en remplaçant ωt par nθ dans le triplet continu et en gardant la valeur physique de ω pour l’échelle de v et l’équilibre a=−ω²u. La fréquence numérique vaut θ/(2πh). Comme θ=ωh−ω³h³/12+O(h⁵), le déphasage à temps commun et le défaut de fréquence sont d’ordre deux. Le schéma conserve exactement E₀ en arithmétique réelle, malgré ce déphasage. La différence native vers cette trajectoire discrète mesure l’erreur algébrique et d’arrondi à grille fixée. La différence vers la trajectoire continue contient l’erreur de discrétisation temporelle.

La référence continue est celle de l’oscillateur semi-discret défini par les matrices TET4. Elle est établie indépendamment des pas Newmark et de toute validation spatiale.
