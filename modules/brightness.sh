#!/usr/bin/env bash
# The user helper takes one raw step. No sudo or percentage rounding.
set -euo pipefail
case ${1-} in up|down|min|max) ;; *) exit 64 ;; esac
device=acpi_video0
exec 9>"${XDG_RUNTIME_DIR:?}/air2012-light.lock"
flock -n 9 || exit 0
limit=$(brightnessctl -d "$device" max)
level=$(brightnessctl -d "$device" get)
[[ $limit == 15 && $level =~ ^([0-9]|1[0-5])$ ]] || exit 1
floor=1
if [[ -e $HOME/.config/omarchy/air2012-allow-dark ]]; then floor=0; fi
case $1 in
    up) next=$((level + 1)) ;;
    down) next=$((level - 1)) ;;
    min) next=$floor ;;
    max) next=$limit ;;
esac
if ((next < floor)); then next=$floor; fi
if ((next > limit)); then next=$limit; fi
if ((next != level)); then brightnessctl -q -d "$device" set "$next"; fi
flock -u 9
omarchy-osd -i brightness -p "$(((100 * next + limit / 2) / limit))" >/dev/null 2>&1 || true
