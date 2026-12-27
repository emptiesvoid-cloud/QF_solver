# A development mission

## Start from a short brief

For a read-only question, inspect the relevant code or evidence directly.
Before editing, identify the requested deliverable, affected paths, assumptions,
dependencies and the smallest check that could disprove the proposed result.
Keep one branch and worktree per independent writer. Reuse an idle worktree
only after checking its owner, revision, index, untracked and ignored files.
Never reset someone else's checkout to prepare a task.

Use the current iteration's protected base from the brief or project configuration.
Verify it against the remote. With a restricted fetch refspec, fetch that exact
branch and compare `FETCH_HEAD` with the remote SHA. Create the topic branch
from this verified commit. Keep research, integration and frozen work distinct.
Do not start a development task in a historical qualification checkout.

When available, use the workspace skill's shared registry. List active missions,
reserve the branch, worktree and repository-relative paths before editing, and
record completed prerequisites. Coordinate overlaps with the existing writer.
One integrator owns shared files. Without a local registry, put the same
information in the existing team handoff and agree on owners before writing.
Never commit machine paths, private indexes or restricted evidence.

## Select the check

| Change | First check | Expand when |
| --- | --- | --- |
| Editorial | Verify affected claims and links against current facts | Package metadata, examples or warnings also change |
| Software | Inspect import origin and run a focused contract | An API, dependency, data format or numerical path is affected |
| Formulation | State units, frame, sign, domain, assumptions and independent oracle | Invariance, precision, convergence or applicability remains uncertain |
| Optimization | Match model, work, tolerances, convergence and outputs | Compare repeated interleaved timing, memory and I/O after equivalence |
| CI or packaging | Exercise failure paths on fixtures and inspect the planned profiles | Real builds or an authorized candidate are in scope |

For local tests use one explicit function node at a time. Review imports,
fixtures and child processes before executing. A focused non-FEM double can
test whether a guard rejects a deliberate defect. Report its limits.

For mechanics, select an observable that would reveal the likely error.
For example, compare recovered stresses under admissible node permutations,
use an affine strain field near the precision limit, or separate beam twist
from shear compliance. Define tolerances in advance. Keep verification and
experimental validation distinct. Link each claim to its domain, limitations,
source and input identities, original records and status. Reassess the
dependencies of any transferred result. Never relabel a historical execution.

Before a PR, inspect the committed contribution against an up-to-date base.
Run from the candidate checkout with full commit IDs. This example assumes
the branch includes the base. The local plan cannot predict a future merge.

```bash
base=$(git rev-parse --verify FETCH_HEAD)
head=$(git rev-parse --verify HEAD)
git merge-base --is-ancestor "$base" "$head" &&
  python -B scripts/development_ci.py --base "$base" --candidate "$head" --head "$head" --branch "$(git branch --show-current)"
```

The [development gate](../ci/development.md) verifies the actual integrated
tree and event. Check the selected stages and the result of the required
review. Follow the normal PR process for the working branch. A failing
oracle, product regression, stale test, infrastructure fault, exhausted
resource or unsupported certification domain each needs a different remedy.
Preserve the failing input and diagnosis. Retry only within the applicable
budget after identifying the specific change or hypothesis.

## Hand off or close

Keep one brief record per mission with the branch, current commit, pending
diff, reserved paths, dependencies, exact checks and outcomes, evidence
locations, remaining risks and next step. On interruption, inspect the last
record and current Git state, job activity and disk before resuming. Never
take over an apparently idle mission based on age alone.

Use an isolated Python environment and a compatible download cache. Check the
interpreter, package origin, pinned inputs and free space on each affected
volume. Keep immutable model inputs, benchmark samples, failed diagnostics
and original evidence outside disposable storage. Reference them by identity
instead of copying a campaign into every PR. Preserve private content separately.

After jobs and dependents have stopped, verify retained results and record
how to regenerate any disposable files. Close only the dedicated mission
scratch with an explicit inventory. Retain the entire scratch if a failure,
lock, unexpected file or uncertain dependency needs investigation. Worktrees,
branches, shared caches and historical evidence have separate lifecycles.

Keep durable scientific decisions with the relevant capability or test.
At handoff, replace recurring manual steps with a small checked example
where useful. Retire obsolete instructions when their replacement is verified,
while retaining the original evidence and its scope.
