#!/usr/bin/env bash
# Fixture tests only. No sudo, packages, active services or network required.
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")/.."
files=(setup.sh configs/air2012-power diagnostics/*.sh modules/*.sh plugins/mba.status/sample.sh tests/run.sh)
for file in "${files[@]}"; do bash -n "$file"; done
shellcheck "${files[@]}"
luac -p configs/brightness.lua
if command -v udevadm >/dev/null && grep -q 'verify' < <(udevadm --help); then
    udevadm verify configs/90-air2012.rules
fi
if command -v omarchy >/dev/null; then
    omarchy plugin validate plugins/mba.status
fi
python3 -B -m unittest discover -s tests -b -v
