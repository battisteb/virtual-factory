#!/usr/bin/env bash
# Runs every check: wiring, layout, then the acceptance tests.
cd "$(dirname "$0")"; P="$PWD/factory"; command -v cygpath >/dev/null && P="$(cygpath -m "$P")"
python build_tests.py; cd .oip
npm run -s check-wiring -- "$P" && npm run -s check-layout -- "$P" && npm run -s test-project -- "$P" "$@"
