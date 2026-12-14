#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")"
exec /usr/bin/python3 -IB report.py --sample "$@"
