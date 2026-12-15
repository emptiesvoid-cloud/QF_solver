# L02-B4c · Dérivation mécanique

## Carte et dualité

Les vecteurs sont colonnes, avec trois translations et trois rotations axiales droites par nœud. On note R la rotation global vers local d’une facette et A sa répétition sur les huit triplets. Le sommet physique x et son projeté x′ définissent d = x′ − x. Avec [d]×v = d × v, le transport nodal H conserve θ et donne u′ = u − [d]×θ. Les deux cartes sont T₀ = A et T₁ = AH. H est triangulaire avec identité sur la diagonale. Son inverse change le signe du bras. Sa transposée agit sur les efforts.

En écrivant δu′·f′ + δθ·m′ dans un même repère, le terme (δθ × d)·f′ vaut δθ·(d × f′). Le transfert vers x donne f = f′ et m = m′ + d × f′ après retour des axes. Le moment en tout O vérifie (x − O) × f + m = (x′ − O) × f′ + m′. La carte historique conserve son propre travail algébrique, mais omet ce couple au point physique. Les réactions archivées sont conservées.

Le déplacement rigide u = a + Ω × (x − c), θ = Ω, devient a + Ω × (x′ − c) dans la carte transportée. La rotation physique manquait dans deux directions du noyau historique sur une facette gauchie. L’inversibilité de H garantit l’inertie de chaque congruence locale. Un nœud partagé a généralement plusieurs bras. Il n’existe donc pas de H nodal commun déduit de ces cartes qui transporterait tout l’assemblage par la même congruence.

## Variation des quatre rigidités

Pour le bloc j, poser Kᵖⱼ = Σg w BⱼᵀDⱼBⱼ dans le plan, avec w = det J aux quatre points de Gauss, et Kᵇⱼ = Tᵦᵀ Kᵖⱼ Tᵦ. L’opérateur d’extraction Pₑ des DDL physiques donne Kᵦ = Σₑⱼ Pₑᵀ Kᵇₑⱼ Pₑ. Pour H = I + B, la variation élémentaire est BᵀK⁰ + K⁰B + BᵀK⁰B. Dans l’ordre translations puis rotations et avec J le bloc θ → θ × d, on obtient

- ΔTT = 0 et ΔTR = K⁰TT J.
- ΔRT = Jᵀ K⁰TT et ΔRR = Jᵀ K⁰TT J + Jᵀ K⁰TR + K⁰RT J.

Sur les DDL libres, choisir θ tel que ΔTR θ soit non nul. En coordonnées homogènes, prendre une translation proportionnelle à ce vecteur, de facteur réel arbitraire. La forme quadratique varie linéairement avec ce facteur et change de signe. La hausse de compliance sur les deux charges ne s’étend donc pas à un ordre uniforme entre matrices.

Dans le plan, désignons les translations par (u,v,w) et les rotations par (p,q,r). La membrane intègre (u,x, v,y, u,y + v,x), où la virgule représente une dérivée. La flexion utilise (q,x, −p,y, q,y − p,x). Le cisaillement MITC est interpolé à partir de w,α + q x,α − p y,α aux milieux des arêtes. Le perçage utilise r − (v,x − u,y)/2. Le bras normal ne modifie que les composantes tangentielles de la translation. La flexion et le cisaillement restent identiques pour un champ physique donné. La membrane et le spin peuvent changer.

## Compliance, résidus et travail

Les appuis homogènes ont un travail nul. Sur les DDL libres, rᵢ = Kᵢuᵢ − f. En remplaçant K₀u₀ par f + r₀ et en transposant la deuxième forme bilinéaire, on obtient

**C₁ − C₀ = Σₑⱼ u₁ₑᵀ(K⁰ₑⱼ − K¹ₑⱼ)u₀ₑ − u₁ᵀr₀ + u₀ᵀr₁ + u₁ᵀ(K₁ − K₁ᵀ)u₀.**

Le signe est opposé à celui de ΔK. Le dernier terme disparaît pour la réduction symétrisée native. Les corrections suivantes, en joules, utilisent la restriction libre brute de l’assemblage.

| Direction | −u₁ᵀr₀ | +u₀ᵀr₁ | Asymétrie | Majorant des deux travaux résiduels |
|---|---:|---:|---:|---:|
| FY | −3,689 × 10⁻¹⁴ | +3,941 × 10⁻¹⁴ | −1,097 × 10⁻¹⁵ | 2,436 × 10⁻¹¹ |
| FZ | −7,722 × 10⁻¹⁴ | +9,812 × 10⁻¹⁴ | +2,810 × 10⁻¹⁵ | 1,124 × 10⁻¹⁰ |

Les travaux résiduels sont bornés par les produits des normes duales. Ils ne bornent pas l’erreur en déplacement sans borne de coercivité. Les différences de fermeture résiduelles viennent des contractions en arithmétique flottante. La force totale P multiplie la moyenne linéaire intégrée sur le bord libre. Un autre fonctionnel nécessiterait sa propre identité, généralement un adjoint. Aucun adjoint n’est résolu.

Pour les coupes, on extrait les forces et couples à l’extrémité droite des bandes 0 à i − 1. Le torseur est comparé à la charge du bord libre dans le même repère, avec son bras jusqu’à la coupe. Le travail de chaque bloc est la contraction des actions de coupe avec les DDL physiques correspondants. Une action nodale d’élément n’a pas à s’équilibrer avec celle d’un unique voisin.

## Traces ramenées au même point

Sur l’arête ordonnée a → b, noter Δ la différence finale moins initiale, I la fonction d’interpolation affine et s le paramètre de 0 à 1. Les retours nodaux donnent I(u′ − θ × d) = Iu, identique des deux côtés. L’autre prolongement possible vaut

**Iu′ − Iθ × Id = Iu + s(1−s) Δθ × Δd.**

La différence entre deux facettes e et g au même point physique est donc s(1−s) Δθ × (Δdₑ − Δd𝓰). Sa dérivée en s remplace s(1−s) par 1−2s. Elle s’annule pour une rotation uniforme. La différence brute aux nœuds projetés vaut θ × (dₑ − d𝓰), évaluée à deux points différents. Pour K₀, seul le retour sans bras est natif. L’ajout d’un retour géométrique à cette carte est un diagnostic hypothétique.

Le repère d’arête utilise la tangente unitaire t du segment physique, la normale moyenne ramenée perpendiculairement à t puis normalisée, et la conormale n × t. Rotations, tenseurs et efforts sont comparés après transformation. Une variation de Ntt ou du cisaillement ne constitue pas un critère de continuité C1.

### Contrôle de corde

Avec ℓ = ‖Δx‖, la déformation de corde est ε = Δx·Δu/ℓ². Projeter la déformation tangentielle suivant la direction physique, sans renormaliser la corde plane, donne ε₀ = (Δx + Δd)·Δu/ℓ². Pour ε₁, Δu est remplacé par Δu + θ̄ × Δd + Δθ × d̄, où la barre désigne la moyenne des deux extrémités. Par le produit mixte,

**ℓ²(ε₁ − ε) = Δd·(Δu − θ̄ × Δx) + (Δx + Δd)·(Δθ × d̄).**

Les bras opposés sur chaque arête donnent d̄ nul aux arrondis près. Le terme restant mesure la composante normale de Δu − θ̄ × Δx, également lue par le cisaillement lié en milieu d’arête après division par ℓ. La coïncidence pour un champ rigide est exacte. Ce test laisse ouverts le cisaillement membranaire intérieur et la représentation de la métrique courbe.

## Voisinage et bilinéarité

Dans un nuage de nœuds physiques de centre c et diamètre h, minimiser la somme de ‖uᵢ − a − Ω × (xᵢ − c)‖² + h² ‖θᵢ − Ω‖². Les coordonnées ajustées sont (a,hΩ). Ce problème local à six inconnues ne résout aucune équation mécanique. Pour u = R + D, l’énergie est E(R) + E(D) + RᵀKD en symétrie. Le dernier terme est conservé. Pour l’attribution de compliance, on garde les quatre produits entre R₁, D₁ et R₀, D₀.

| Membrane par facette, µJ | R₁R₀ | R₁D₀ | D₁R₀ | D₁D₀ |
|---|---:|---:|---:|---:|
| FY | 241,05241 | −33,49784 | −6,04355 | 0,16736 |
| FZ | 738,22979 | −8,98532 | 17,46668 | −0,02440 |

Les contributions croisées peuvent avoir des signes opposés. Les champs rigides ajustés séparément ne constituent généralement pas un seul champ global admissible.

## Perçage et sensibilité

Le coefficient natif k = 10⁻⁴ E t vaut 162 517,7031 N/m. Avec z = r − spin et spin = (v,x − u,y)/2, le travail virtuel élémentaire est Σg k w z δz et l’énergie est Σg k w z²/2. Les actions nodales sont Σg Tᵀ Bdᵀ k w z. La moyenne pondérée de z donne une séparation exacte en aire fois moyenne au carré et somme pondérée des fluctuations au carré. La décomposition complémentaire r² + spin² − 2r spin conserve son signe croisé. La lecture en axes continus suit la tangente longitudinale, la direction de largeur et leur normale sur l’hélicoïde.

Pour Dₐᵦ énergie de perçage, D₁₁ − D₀₀ = (D₀₁ − D₀₀) + (D₁₁ − D₀₁) = (D₁₀ − D₀₀) + (D₁₁ − D₁₀). Un seul terme de chaque chemin change la carte à champ fixé.

Sous charge et appuis fixes, pour un système réduit symétrique inversible dans un voisinage de α = 1, K(α) = Kphys + α Kd donne K u,α = −Kd u. Ainsi dC/dα = fᵀu,α = −uᵀKd u = −2Ed à α = 1. La pente logarithmique à cet endroit est l’opposé de la part énergétique du perçage à l’équilibre exact. Elle ne donne ni la pente d’une flèche ponctuelle, ni la réponse à une variation finie. Le coefficient est resté inchangé.
