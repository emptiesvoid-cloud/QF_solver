# L02-B4d · Méthode spectrale et certificat de coercivité

Les matrices archivées sont l’objet de la vérification, avec leurs coefficients binaires, les 30 DDL du pied supprimés et l’ordre inchangé. Le [protocole](PROTOCOL.md) fixe le calcul de Lanczos et les arrêts. Le journal des appels identifie l’opérateur, le vecteur d’entrée et le résultat. Une application de SuperLU est comptée comme deux passages triangulaires. L’inversion n’a pour entrée que des vecteurs de Lanczos. Les valeurs sont les inverses algébriques des valeurs de Ritz de l’opérateur inverse, triées par module croissant. Le résidu final est évalué sur la matrice directe. Une faible erreur inverse ne remplace jamais ce contrôle.

## Une preuve additionnelle sans factorisation globale

Utiliser ici seulement les coordonnées z = (u,mθ) avec m = 1/4 m et h = 1/128 m. Ces changements d’unité par puissances de deux sont exacts. Sur chacune des deux arêtes longitudinales i → j d’une facette, mesurer

    W z = (uⱼ − uᵢ − θᵢ × ℓ, h (θⱼ − θᵢ)).

ℓ est la corde physique pour K₁ et la corde projetée pour K₀. Dans le certificat on arrondit les trois composantes de ℓ/m au réseau 2⁻³⁵. Leur norme doit rester ≤ 1/32. Le choix de la corde est auxiliaire. L’inégalité vérifiée ensuite porte exactement sur ces coefficients arrondis.

Soit Q = 2³⁵, M = Q². Après changement d’unité, arrondir chaque entrée élémentaire multipliée par M à l’entier le plus proche. Noter Bₑ la somme de cette matrice entière et de sa transposée, Wₑ les deux arêtes empilées et τ = 2⁻¹⁷ N/m. Vérifier par élimination fractionnaire exacte de Bareiss la stricte positivité de tous les mineurs principaux successifs de

    Bₑ + 2 M τ I − 800 (Q Wₑ)ᵀ (Q Wₑ).

Ces contrôles portent sur des matrices 24×24. Par le critère de Sylvester, Bₑ/(2M) minore 400 Wₑᵀ Wₑ − τ I. La marge de preuve est soustraite dans la borne finale. La rigidité étudiée n’est jamais modifiée. Si un mineur échoue, cette voie ne certifie rien.

Assembler les entiers seulement aux indices libres non nuls. Comparer à deux fois la réduction archivée multipliée par M, arrondie après changement d’unité. Le maximum des sommes absolues par ligne, divisé par 2M, plus 1 440/M pour l’arrondi de la cible, donne un majorant δ de l’écart spectral symétrique. Cette comparaison inclut toutes les différences d’intégration, d’ordre de sommation, de symétrisation ou de quantification. Chaque nœud appartient à quatre facettes au plus.

Sur chacune des cinq files, les 48 incréments partent de valeurs nulles au pied. La sommation cumulative a une norme au carré majorée par la somme de ses coefficients au carré, soit 48 × 49 / 2 = 1 176. En écrivant w = mθ et les deux parties de W comme e et r, on obtient

    ‖w‖² ≤ 1 176 × 1 024 ‖r‖²
    ‖u‖² ≤ 2 × 1 176 (‖e‖² + ‖w‖²/1 024)
    ‖z‖² ≤ 4 000 000 Σₑ ‖Wₑ zₑ‖².

Une seule occurrence de chaque segment suffit. Les doublons ajoutent une quantité positive. Le minimum de la forme réduite archivale dans ces coordonnées est donc minoré par 400/4 000 000 − 4τ − δ en N/m. Une borne strictement positive certifie la positivité par congruence pour les deux systèmes contraints, sans certifier la précision de la discrétisation ni le rang de la coque libre.

Pour l’opérateur numérique à l’échelle a, mesurer directement le défaut de la congruence dans les coordonnées z. Utiliser les rapports de flottants exacts et les entiers de la matrice creuse pour borner les sommes de lignes. La borne précédente diminuée de ce défaut, multipliée par min(1,m/a)², s’applique à la matrice réellement utilisée. Publier séparément les échelles. Aucune conclusion de positivité fondée sur le succès de la LU.

## Travaux sur espaces de dimension réduite

Avec V orthonormal, G = Vᵀ S V, g = Vᵀ b et y solution du petit système Gy = g, la compliance restreinte vaut gᵀy. Si S est définie positive et q la réponse exacte, V y est sa projection orthogonale pour le produit S. L’identité de Pythagore donne C − Cᵥ = ‖q − V y‖²_S ≥ 0. Pour les déplacements archivés, recalculer la projection avec Vᵀ S q et distinguer l’erreur due à S q − b. Le théorème concerne la réponse exacte. La projection euclidienne ‖Vᵀ q‖/‖q‖ a une autre signification.

Sur un espace propre de norme unité, la force généralisée vaut vᵀb et sa contribution vaut (vᵀb)²/λ. L’agrégation est requise pour les multiplicités. La variation signée dans l’union est une différence de deux travaux de Galerkin sur le même support physique. Elle n’est pas, en général, la somme des différences de contributions individuelles classées par rang. Aucun de ces travaux n’est la flèche au nœud 242.
