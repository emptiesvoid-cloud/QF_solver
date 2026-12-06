#!/bin/bash
set -eo pipefail

fail() {
    printf 'J23 startup: %s\n' "$2" >&2
    exit "$1"
}

mode=${1:-}
case "$mode" in
    preflight|transient) ;;
    *) fail 64 "unknown mode: $mode" ;;
esac

activation=/opt/activate.sh
[[ -f "$activation" && -r "$activation" ]] || fail 20 "missing or unreadable activation: $activation"
source "$activation" || fail 21 "activation failed: $activation"
command -v run_aster >/dev/null || fail 22 'run_aster unavailable after activation'
version=$(run_aster --version) || fail 22 'run_aster --version failed'
[[ "$version" == 'code_aster 18.1.0 (spack-local)' ]] || fail 22 "unexpected Code_Aster version: $version"

[[ -r /case/transient.export ]] || fail 23 'cannot read /case/transient.export'
probe=$(mktemp /results/.j23-startup.XXXXXX) || fail 24 'cannot create a file in /results'
if ! printf 'J23 startup probe\n' >"$probe"; then
    rm -f -- "$probe"
    fail 24 'cannot write to /results'
fi
rm -- "$probe" || fail 24 'cannot remove write probe from /results'

printf 'J23 startup: %s | /case/transient.export readable | /results writable\n' "$version"
if [[ "$mode" == 'preflight' ]]; then
    printf 'J23 preflight: OK (stopped before the calculation)\n'
    exit 0
fi

mkdir -p /results/tmp || fail 24 'cannot create /results/tmp'
exec run_aster --save_db --no-mpi --workdir /results/work /case/transient.export
