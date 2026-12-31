# Compressible neo-Hookean material point

This isolated isotropic, reversible law has no structural admission. The deformation gradient F maps reference vectors into the current frame. The inputs are real binary64 components and positive bulk and shear moduli K and μ. Stress and stored energy per reference volume use consistent pressure units. Let J = det F > 0, C = FᵀF, E = (C−I)/2, t = tr C, q = J^(−2/3), G = F^(−T), and ℓ = log J.

## Work and derivatives

W = μ(qt−3)/2 + Kℓ²/2. For H = δF, δℓ = G:H = a, δt = 2F:H and δG = −GHᵀG. Hence P = μq(F−tG/3) + KℓG, S = μq(I−tC⁻¹/3) + KℓC⁻¹ and σ = PFᵀ/J. P has a current and a reference index. S and E are reference tensors. Power per reference volume is P:H = S:δE.

DP[H] = μq[H − 2(F:H)G/3 + tGHᵀG/3 − 2a(F−tG/3)/3] + K[aG − ℓGHᵀG].

The material tangent is dS/dE on symmetric increments B. With A = C⁻¹, δt = 2 tr B, δℓ = A:B and δA = −2ABA, differentiate S using these identities. The returned full tensor uses tensorial shear. DP[H] = HS + F (dS/dE)[sym(FᵀH)]. At identity it reduces to μ(H+Hᵀ) + (K−2μ/3) tr(H)I. Left multiplication by a proper rotation preserves W and S and rotates P. Equal stretches give W = 9K(log λ)²/2, simple shear gives W = μγ²/2. The axial tests prescribe lateral stretches of one and do not solve for traction-free sides.

## Numerical domain

For the stored inputs write F = A/d exactly with dyadic denominator d. Compute p = det A and T = A:A using integers. For x = qt, (x−3)(x²+3x+9) = (T³−27p²)/p². The numerator is nonnegative by the arithmetic-geometric mean inequality for positive C. This form removes the near-identity cancellation. Use this ratio at all scales. The geometric factors in both derivatives are rational functions of the stored components of F. Evaluate them as fractions with exact cofactors. Form each component of P, S, Cauchy stress and both tangent tensors independently as q u + v + ℓ w. The coefficients include the positive binary64 moduli. At J = 1 combine u and v exactly. Otherwise use 90 decimal digits and increase precision for log J by the decimal order of the determinant offset when J is close to one. For opposite signs use the exact rational numerator u³/J² + v³ to recover q u + v by division by (q u)² − q u v + v². This preserves physical zeros even at non-unit dilation, including the 1122 coupling for K = 2μ/3. Apply the cancellation test only between this combined algebraic contribution and the logarithmic term. Reject a component whose sum is smaller in magnitude than 10⁻⁶⁰ times its largest term. This is a conservative loss-of-significance guard for the numerical evaluation, not a physical threshold or proof of correct rounding for all inputs.

Require a finite, positive, representable output J. The inverse, its products, the trace and transformed invariants are internal extended-range quantities. Convert all output components to binary64 only at the end. Reject nonfinite results and nonzero components rounded to zero. Exact structural zeros are valid. Subnormal outputs retain absolute resolution only. For a structural application require a separate check on scale, conditioning, stability and trial states. Never transport a rounded subnormal material tangent back into the first Piola derivative. Use the directly evaluated dP/dF. Do not infer ellipticity from finiteness.

For dilation λI the two shear entries are μ/λ² and (μ−3K log λ)/λ⁴. With K = 60 GPa and μ = 30 GPa, λ = 2²⁷⁵ exposes premature underflow in binary64 products of inverse C. The reported material entry has subnormal precision whereas the derivative of P remains normal. The numerical interval depends on units, moduli and the entries returned. There is no universal cutoff for J. These deliberately extreme tests establish arithmetic behavior only. The cost of the rational evaluator requires assessment before production use.

## Before structural use

Require independent review, frozen material parameters, global and local force conventions, rigid motion, affine patch, energy and residual consistency, full geometric and material stiffness checks, increment rejection and rollback, inverted-state refusal and path refinement on TET4. Treat HEX8 separately. No element assembly or nonlinear solve is part of this pointwise change.
