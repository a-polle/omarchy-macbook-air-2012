"""Build a shareable report from known fields only. No raw logs, device names or uploads."""
import argparse
import datetime
import json
from pathlib import Path
import re
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from hardware import Machine, MODEL, GPU, number, read

CHECKS = ("wifi", "bluetooth", "audio-output", "audio-input", "panel", "backlight",
          "touchpad", "graphics", "battery", "services")
PACKAGES = ("omarchy", "linux-omarchy", "linux-omarchy-headers", "hyprland", "quickshell",
            "mesa", "libva-intel-driver", "broadcom-wl-dkms", "dkms", "networkmanager",
            "mbpfan", "tlp", "thermald", "brightnessctl", "pipewire", "wireplumber",
            "bluez", "intel-ucode", "linux-firmware-broadcom", "owe")


def allowed(text, options):
    return text if text in options else None


def numeric_fields(path):
    return {k: int(v) for k, v in re.findall(r"^(\w+):\s*(\d+)", read(path), re.M)}


def divide(value, scale):
    return None if value is None else round(value / scale, 3)


def rollcall(raw):
    results = dict.fromkeys(CHECKS, "unavailable")
    try:
        data = json.loads(raw)
    except ValueError:
        return results
    if not isinstance(data, dict) or not isinstance(data.get("checks"), list):
        return results
    for row in data["checks"]:
        if isinstance(row, dict) and row.get("id") in CHECKS and row.get("result") in ("pass", "fail", "skip"):
            results[row["id"]] = row["result"]
    return results


def hw_sample(machine):
    cpu = machine.sys / "devices/system/cpu"
    mem = numeric_fields(machine.proc / "meminfo")
    temp = machine.hwmon.get("coretemp")
    smc = machine.hwmon.get("applesmc")
    battery = machine.sys / "class/power_supply/BAT0"
    status = allowed(read(battery / "status"), ("Charging", "Discharging", "Full", "Not charging"))
    power = number(battery / "power_now")
    current, voltage = number(battery / "current_now"), number(battery / "voltage_now")
    if power is None and None not in (current, voltage):
        power = abs(current * voltage) / 1e6
    freq = [number(p) for p in cpu.glob("cpufreq/policy*/scaling_cur_freq")]
    freq = [v for v in freq if v is not None]
    return {
        "available_MiB": divide(mem.get("MemAvailable"), 1024),
        "swap_used_MiB": divide(mem["SwapTotal"] - mem["SwapFree"], 1024)
        if "SwapTotal" in mem and "SwapFree" in mem else None,
        "package_C": divide(number(temp / "temp1_input"), 1000) if temp else None,
        "fan_rpm": number(smc / "fan1_input") if smc else None,
        "mean_clock_MHz": divide(statistics.mean(freq), 1000) if freq else None,
        "package_throttles_since_boot": number(cpu / "cpu0/thermal_throttle/package_throttle_count"),
        "discharge_W": divide(power, 1e6) if status == "Discharging" else None,
        "battery_state": status,
    }


def counters(machine):
    raw = read(machine.proc / "stat").splitlines()
    if not raw or not re.fullmatch(r"cpu\s+[\d\s]+", raw[0]):
        return None
    fields = [int(v) for v in raw[0].split()[1:9]]
    return (sum(fields), sum(fields[3:5])) if len(fields) == 8 else None


def wifi_counters(machine):
    interfaces = [p for dev in (machine.sys / "bus/pci/devices").glob("*")
                  if read(dev / "class").startswith("0x0280") for p in (dev / "net").glob("*")]
    if len(interfaces) != 1:
        return {}
    iface = interfaces[0]
    return {"link_up": read(iface / "operstate") == "up",
            "carrier_changes": number(iface / "carrier_changes"),
            "rx_errors": number(iface / "statistics/rx_errors"),
            "tx_errors": number(iface / "statistics/tx_errors")}


def sample(machine, seconds, sleeper=time.sleep):
    values = []
    wifi = wifi_counters(machine)
    before = counters(machine)
    for _ in range(seconds):
        sleeper(1)
        values.append(hw_sample(machine))
    after = counters(machine)
    result = {"samples": seconds}
    end = wifi_counters(machine)
    if wifi and end:
        result["wifi_up_at_both_ends"] = wifi["link_up"] and end["link_up"]
        for name in ("carrier_changes", "rx_errors", "tx_errors"):
            if wifi[name] is not None and end[name] is not None and end[name] >= wifi[name]:
                result["wifi_" + name] = end[name] - wifi[name]
    if before and after and after[0] > before[0]:
        result["cpu_busy_percent"] = round(100 * (1 - (after[1] - before[1]) / (after[0] - before[0])), 2)
    for key in values[0]:
        seq = [v[key] for v in values if isinstance(v[key], (float, int))]
        if seq and (key != "discharge_W" or len(seq) == seconds):
            result[key] = {"min": min(seq), "median": round(statistics.median(seq), 3), "max": max(seq)}
    return result


def boot_time(machine, user=False):
    raw = machine.query("systemd-analyze", *(["--user"] if user else []), "time")
    first = raw.splitlines()[0] if raw else ""
    total = first.rsplit(" = ", 1)[-1].removeprefix("Startup finished in ")
    match = re.match(r"((?:\d+min )?[\d.]+m?s)(?:\s|$)", total)
    return match[1] if match else None


def storage(machine):
    # Explicit opt-in only. No serial, raw SMART log or filesystem UUID is returned.
    result = {"sda_SMART": "unavailable", "btrfs_root_errors": None}
    if read(machine.sys / "block/sda/device/model").startswith("APPLE SSD"):
        raw = machine.query("sudo", "-n", "smartctl", "-n", "standby", "-H", "-A", "/dev/sda")
        match = re.search(r"self-assessment test result:\s*(PASSED|FAILED)", raw)
        if match:
            result["sda_SMART"] = match[1]
        for key in ("Reallocated_Sector_Ct", "Current_Pending_Sector", "UDMA_CRC_Error_Count"):
            line = next((line for line in raw.splitlines() if key in line), "")
            if line and line.split()[-1].isdigit():
                result[key] = int(line.split()[-1])
    stats = machine.query("sudo", "-n", "btrfs", "device", "stats", "/")
    vals = re.findall(r"\.\w+_errs\s+(\d+)$", stats, re.M)
    if vals:
        result["btrfs_root_errors"] = sum(map(int, vals))
    return result


def visuals(machine):
    result = {}
    for name, key in (("animations", "animations:enabled"), ("blur", "decoration:blur:enabled"),
                      ("shadows", "decoration:shadow:enabled")):
        try:
            val = json.loads(machine.query("hyprctl", "-j", "getoption", key)).get("bool")
            result[name] = val if type(val) is bool else None
        except (ValueError, AttributeError):
            result[name] = None
    state = machine.home / ".local/state/omarchy"
    result["intros_disabled"] = (state / "toggles/background-intros-off").is_file()
    media = machine.query("file", "-Lb", "--mime-type", str(state / "current/background"))
    result["background_type"] = allowed(media.partition("/")[0], ("image", "video"))
    result["owe_pause_override"] = (machine.home / ".config/systemd/user/owed.service.d/pause-wallpaper.conf").is_file() or (
        machine.home / ".config/systemd/user/owed.service.d/80-air2012.conf").is_file()
    return result


def gather(m, include_storage=False):
    mem = numeric_fields(m.proc / "meminfo")
    bat = m.sys / "class/power_supply/BAT0"
    cpu = m.sys / "devices/system/cpu"
    panel = next((p for p in (m.sys / "class/drm").glob("card*-eDP-*")
                  if read(p / "status") == "connected"), None)
    modes = read(panel / "modes").splitlines() if panel else []
    algorithm = re.search(r"\[(zstd|lz4|lzo|lzo-rle)\]", read(m.sys / "block/zram0/comp_algorithm"))
    va = m.query("vainfo", "--display", "drm", "--device", "/dev/dri/renderD128")
    if "VA-API version" not in va and "Driver version" not in va:
        va = ""
    version = read(m.dmi / "bios_version")
    cap = number(bat / "capacity")
    data = {
        "schema": 1, "date_utc": str(datetime.datetime.now(datetime.timezone.utc).date()),
        "hardware": {
            "model": m.model if m.apple and re.fullmatch(r"MacBook(?:Air|Pro)?\d{1,2},\d", m.model) else "other",
            "firmware": version if re.fullmatch(r"\d+(?:\.\d+){2,5}", version) else None,
            "cpu": m.cpu, "logical_cpus": len(list(cpu.glob("cpu[0-9]*"))),
            "RAM_usable_MiB": divide(mem.get("MemTotal"), 1024),
            "SSD_GiB": divide(number(m.sys / "block/sda/size"), 2097152),
            "graphics_PCI": GPU if GPU in m.pci else None,
            "i915_bound": m.pci.get(GPU) == "i915",
            "panel_mode": modes[0] if modes and re.fullmatch(r"\d+x\d+", modes[0]) else None,
            "acpi_backlight_max": number(m.light / "max_brightness"),
            "wifi_PCI": m.network,
            "wifi_driver": [allowed(m.pci[p], ("wl", "brcmsmac", "bcma-pci-bridge", "b43", "iwlwifi", "brcmfmac")) for p in m.network],
            "charge_cycles": number(bat / "cycle_count"),
            "capacity_raw_percent": cap,
            "charge_full_mAh": divide(number(bat / "charge_full"), 1000),
            "design_mAh": divide(number(bat / "charge_full_design"), 1000),
        },
        "kernel": m.kernel if re.fullmatch(r"\d+\.\d+\.\d+-\d+-(omarchy|arch\d*|lts)", m.kernel) else "other",
        "packages": {p: m.package(p) for p in PACKAGES},
        "desktop": visuals(m),
        "system": {
            "boot_system": boot_time(m), "user_manager": boot_time(m, True),
            "zram_MiB": divide(number(m.sys / "block/zram0/disksize"), 1048576),
            "zram_codec": algorithm[1] if algorithm else None,
            "swappiness": number(m.proc / "sys/vm/swappiness"),
            "i965_VA_API": "i965" in va if va else None,
            "H264_decode": bool(re.search("VAProfileH264.*VAEntrypointVLD", va)) if va else None,
            "cpu_max_MHz": divide(number(cpu / "cpufreq/policy0/scaling_max_freq"), 1000),
            "gpu_max_MHz": number(m.card / "gt_max_freq_mhz") if m.card else None,
            "turbo_off": number(cpu / "intel_pstate/no_turbo"),
            "long_limit_W": divide(number(m.rapl / "constraint_0_power_limit_uw"), 1000000),
            "short_limit_W": divide(number(m.rapl / "constraint_1_power_limit_uw"), 1000000),
        },
        "snapshot": hw_sample(m), "rollcall": rollcall(m.query("omarchy", "rollcall", "--json", timeout=35)),
    }
    if include_storage:
        data["storage"] = storage(m)
    return data


def markdown(data):
    lines = ["# Omarchy hardware report", "", "Captured on " + data["date_utc"] +
             " UTC with kernel " + data["kernel"] + ".", "",
             "This is a snapshot. Missing readings appear as —. Battery percentages are raw controller values and may exceed 100%.", ""]
    for section, rows in data.items():
        if not isinstance(rows, dict):
            continue
        lines += ["## " + section.title(), "", "| Field | Reading |", "| --- | --- |"]
        for key, val in rows.items():
            if isinstance(val, list):
                val = ", ".join(x or "unknown" for x in val)
            if isinstance(val, bool):
                val = "yes" if val else "no"
            lines.append(f"| {key.replace('_', ' ')} | {val if val is not None else '—'} |")
        lines.append("")
    return "\n".join(lines)


def verified(data):
    return (data["hardware"]["model"] == MODEL and data["packages"]["omarchy"] and
            all(data["rollcall"].get(k) == "pass" for k in CHECKS))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true", help="emit JSON (default Markdown)")
    p.add_argument("--storage", action="store_true", help="use non-interactive sudo for Apple SSD and Btrfs counters")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true", help="require the reference model and all 10 Omarchy checks")
    group.add_argument("--sample", action="store_true", help="sample the current workload, without generating load")
    p.add_argument("--seconds", type=int, default=60)
    p.add_argument("--windows", type=int, default=1, help="number of independent sampling windows")
    args = p.parse_args()
    m = Machine()
    if args.sample:
        if min(args.seconds, args.windows) < 1 or args.seconds * args.windows > 3600:
            p.error("use positive values totalling at most 3600 seconds")
        if args.windows == 1:
            data = sample(m, args.seconds)
        else:
            data = {"seconds_each": args.seconds, "windows": [sample(m, args.seconds) for _ in range(args.windows)]}
        print(json.dumps(data, indent=2))
        return
    if args.windows != 1 or args.seconds != 60:
        p.error("--seconds and --windows require --benchmark")
    data = gather(m, args.storage)
    if args.json:
        print(json.dumps(data, indent=2))
    elif args.verify:
        for key, val in data["rollcall"].items():
            print(f"{key:16} {val}")
        print("Reference checks passed." if verified(data) else "Incomplete or different hardware. Review the report.")
    else:
        print(markdown(data))
    if args.verify and not verified(data):
        sys.exit(1)


if __name__ == "__main__":
    main()
