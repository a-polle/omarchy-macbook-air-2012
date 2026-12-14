#!/usr/bin/env bash
# One short process per interval, only shell builtins in the common case.
temp=-
fan=-
ram=-
mode=unknown
for dev in /sys/class/hwmon/hwmon*; do
    [[ -r $dev/name ]] || continue
    case $(<"$dev/name") in
        coretemp) if [[ -r $dev/temp1_input ]]; then temp=$(<"$dev/temp1_input"); fi ;;
        applesmc) if [[ -r $dev/fan1_input ]]; then fan=$(<"$dev/fan1_input"); fi ;;
    esac
done
while read -r name value _; do
    case $name in
        MemTotal:) total=$value ;;
        MemAvailable:) available=$value; break ;;
    esac
done < /proc/meminfo
if ((total > 0 && available > 0)); then ram=$((100 - available * 100 / total)); fi
if [[ -r /run/air2012/profile ]]; then
    mode=$(</run/air2012/profile)
elif [[ -r /etc/mba-power.mode ]]; then
    mode=$(</etc/mba-power.mode)
elif command -v powerprofilesctl >/dev/null; then
    mode=$(powerprofilesctl get 2>/dev/null)
fi
case $mode in
    performance|balanced|saver) ;;
    power-saver) mode=saver ;;
    *) mode=unknown ;;
esac
printf '%s %s %s %s\n' "$temp" "$fan" "$ram" "$mode"
