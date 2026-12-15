# Solution manufacturée de Reissner–Mindlin

Prendre a = 1 m, b = 0,8 m, t = 0,002 m, E = 70 GPa, ν = 0,30, κ = 5/6 et q₀ = −1 N/m². Poser α = π/a, β = π/b, s = α²+β², φ = sin(αx) sin(βy), ψ = cos(αx) cos(βy). En SI,

- D = Et³/[12(1−ν²)] = 51,28205128 N m et S = κEt/[2(1+ν)] = 44 871 794,87 N/m.
- B = q₀/(Ds²), W = B + q₀/(Ss). La flèche est w = Wφ, les rotations RX = Bφ,y et RY = −Bφ,x. Le vecteur de plaque v = (RY,−RX) vaut −B∇φ. La membrane et RZ sont nuls dans la solution de référence.
- γ = (w,x + RY, w,y − RX) = q₀∇φ/(Ss). Q = Sγ en N/m. χ = (RY,x, −RX,y, RY,y−RX,x) = B(α²φ, β²φ, −2αβψ).
- M = DB((α²+νβ²)φ, (β²+να²)φ, −(1−ν)αβψ) en N, avec composante de courbure de torsion ingénieur et moment tensoriel.
- div M = DBs∇φ = Q. Comme Δφ = −sφ, div Q + q₀φ = 0. La charge surfacique vient de cette dernière équation. Les forces transverses nodales sont les intégrales de Nᵢ q₀φ sur les triangles physiques. Aucune matrice discrète n'entre dans cette construction.

La charge résultante vaut 4q₀ab/π². Les moments autour de l'origine valent (bFz/2,−aFz/2,0). Le travail continu vaut q₀Wab/4 = 6,097473489 µJ. Les énergies Ub = q₀Bab/8 et Us = q₀²ab/(8Ss) donnent U = 3,048736744 µJ et Us = 88,117657 pJ. La flèche centrale est −30,48736744 µm.

Le contrôle par pas complexe de B1 distingue les deux équilibres et les deux lois constitutives. Une seconde expression analytique B1 vérifie tous les nœuds. La vérification faible de B3e intègre directement M et Q contre les gradients et valeurs des fonctions P1, en repère global. Elle confronte ensuite le résultat aux forces intégrées séparément dans la surface et sur ses quatre segments.
