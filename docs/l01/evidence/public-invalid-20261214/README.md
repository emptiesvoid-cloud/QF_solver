# Public invalid-connectivity rejection

The installed wheel built from commit `eafc04defed07f67dc8243200e54a4cbc1f45553`
was asked to load the accompanying model, whose element refers to node 99
although the nodes are numbered 0–3. The public `qf_solver.load_model` route
raised `InputValidationError` with the diagnostic
`elements[0].nodes[3] references node 99, outside 0..3.` No solve was called.

The [input](invalid.json) SHA-256 is
`1fbb41f41ef97c3efe7230ebe0b8d801b209782d80ab17aa98d8c29f25d02778`;
the exact [executed script](executed-script.txt) SHA-256 is
`33c22f22ec70c93348cb249b13fbeff293efdca97a6251f0e091d19d88864d58`.
It checked the package origin inside the isolated virtual environment. The
Windows job exited zero after the expected exception, in 1.79 s, with no
remaining job processes. The complete local supervisor receipt SHA-256 is
`0821df764a09afcec80cdf37d3c83cab68e62883bb4679ff69295aa66fe4181c`.
This is a public loader validation result, not a native mechanical solve.
