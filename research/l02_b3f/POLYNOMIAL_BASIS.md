# Base physique et lectures

Dans le carré centré, P = ξᵃηᵇ avec a+b ≤ 3. Les longueurs ξ et η sont réduites par le pas h. Le générateur lit chaque ligne de [MANUFACTURED_FIELDS.json](MANUFACTURED_FIELDS.json).

| Famille | Flèche | v = (RY, −RX) |
|---|---|---|
| w | hθP | 0 |
| vx ou vy | 0 | θP eₓ ou θP eᵧ |
| combined | hθP | θP (1, −1/2) |
| K | hθP | −θ∇ξη P |
| Gx, Gy, Gxy | hθP | K augmenté de θ fois (1,0), (0,1) ou (1,−1/2) |

Les six modes rigides sont trois translations d’amplitude hθ et trois rotations physiques d’angle θ autour du centre du carré. On utilise Ω × (X−Xc) et la rotation Ω aux coins, y compris RZ. Il n’y a pas de champ membranaire dans les autres cas.

Une constante de flèche et les deux flèches affines en K doivent être rigides. Les rotations sont des variables indépendantes en Reissner–Mindlin. Les séries G isolent la capacité à porter un cisaillement uniforme additionnel. Une prescription de coins sans charge sur la bulle ne définit pas en général un état discret d’équilibre pour ces champs. Les essais affines de rotation seule et les suites compatibles ne testent donc pas la même propriété.
