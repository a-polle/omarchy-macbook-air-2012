#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")"
case ${1-} in
  --report) shift; exec ./diagnostics/report.sh "$@" ;;
  --benchmark) shift; exec ./diagnostics/benchmark.sh "$@" ;;
  --verify) shift; exec ./diagnostics/report.sh --verify "$@" ;;
esac
exec /usr/bin/python3 -IB modules/setup.py "$@"
