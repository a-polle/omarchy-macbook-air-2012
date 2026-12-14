"""Installed as a root-owned system helper. Only these named profiles can be selected."""
import fcntl
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hardware import CPU, Machine, number, read

# Long and short watts, CPU kHz, graphics MHz, no_turbo
PROFILES = {"balanced": (10, 13, 3200000, 900, 0),
            "performance": (13, 15, 3200000, 1150, 0),
            "saver": (6, 9, 1600000, 650, 1)}


def atomic(path, value):
    tmp = path.with_suffix(".new")
    tmp.write_text(value + "\n")
    tmp.chmod(0o644)
    tmp.replace(path)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def controls(m):
    cpu = m.sys / "devices/system/cpu"
    paths = {"long": m.rapl / "constraint_0_power_limit_uw",
             "short": m.rapl / "constraint_1_power_limit_uw",
             "no_turbo": cpu / "intel_pstate/no_turbo",
             "gpu": m.card / "gt_max_freq_mhz",
             "boost": m.card / "gt_boost_freq_mhz"}
    for policy in sorted((cpu / "cpufreq").glob("policy[0-9]*")):
        require(read(policy / "scaling_driver") == "intel_cpufreq", "Unsupported CPU driver")
        require(0 < (number(policy / "scaling_min_freq") or 0) <= 1600000, "Conflicting CPU minimum")
        paths[policy.name] = policy / "scaling_max_freq"
    require(0 < (number(m.card / "gt_min_freq_mhz") or 0) <= 650, "Conflicting graphics minimum")
    return paths


def snapshot(paths):
    values = {key: number(path) for key, path in paths.items()}
    require(all(value is not None and (value > 0 or key == "no_turbo")
                for key, value in values.items()), "Missing or invalid hardware value")
    return values


def target(base, mode):
    long, short, cpu, gpu, off = PROFILES[mode]
    result = dict(base)
    result.update(long=min(long * 1000000, base["long"]),
                  short=min(short * 1000000, base["short"]),
                  gpu=min(gpu, base["gpu"]), boost=min(gpu, base["boost"]),
                  no_turbo=max(off, base["no_turbo"]))
    result["long"] = min(result["long"], result["short"])
    for name in base:
        if name.startswith("policy"):
            result[name] = min(cpu, base[name])
    return result


def write_values(paths, values):
    # Bound package power first. Changing turbo may reset the CPU limits.
    for key, path in paths.items():
        if number(path) != values[key]:
            path.write_text(str(values[key]) + "\n")
    require(snapshot(paths) == values, "Driver did not retain the requested limits")


def change(m, request):
    runtime = m.root / "run/air2012"
    if request == "restore" and not (runtime / "baseline.json").exists():
        return
    require(m.supported and m.power_ready(), "Incompatible machine or missing controls")
    modefile = m.root / "var/lib/omarchy-air2012/mode"
    runtime.mkdir(exist_ok=True, mode=0o755)
    with (runtime / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        baseline = runtime / "baseline.json"
        active = runtime / "profile"
        if request == "restore" and not baseline.exists():
            return
        selected = (read(modefile) or "auto") if request == "apply" else request
        if selected == "auto":
            selected = "balanced" if read(m.sys / "class/power_supply/ADP1/online") == "1" else "saver"
        if request != "restore":
            require(selected in PROFILES, "Invalid profile")
            require(m.query("systemctl", "is-active", "thermald.service") == "active", "thermald is not active")
            require(m.fan_ready(), "Fan telemetry unavailable")
            for service in ("power-profiles-daemon", "tlp", "tuned", "auto-cpufreq", "mba-power",
                            "system76-power", "rapl-powercap", "laptop-mode"):
                require(m.query("systemctl", "is-active", service + ".service") in ("inactive", "failed", "unknown"),
                        "Competing power service: " + service)
        paths = controls(m)
        before = snapshot(paths)
        if not baseline.exists():
            atomic(baseline, json.dumps(before))
        base = json.loads(baseline.read_text())
        require(base.keys() == paths.keys(), "Hardware controls changed since boot")
        if request == "restore":
            write_values(paths, base)
            active.unlink(missing_ok=True)
            baseline.unlink()
            return
        previous = read(active)
        try:
            write_values(paths, target(base, selected))
            atomic(active, selected)
            if request != "apply":
                atomic(modefile, request)
        except BaseException:
            write_values(paths, before)
            if previous:
                atomic(active, previous)
            else:
                active.unlink(missing_ok=True)
            raise
        print(f"Effective profile: {selected}. Existing lower ceilings take precedence.")


def fan_action(m, command):
    require(m.apple and m.model == "MacBookAir5,1" and m.cpu == CPU, "Wrong model or processor")
    claim = m.root / "run/air2012-fan-claimed"
    if command == "fan-release":
        if not claim.is_file():
            return
        smc = m.hwmon.get("applesmc")
        require(smc is not None, "Apple SMC unavailable")
        pwm = smc / "pwm1_enable"
        if number(pwm) != 2:
            pwm.write_text("2\n")
        require(number(pwm) == 2, "Failed to return fan control to firmware")
        claim.unlink()
    else:
        require(m.supported and m.fan_ready(), "Expected single fan or temperature sensors missing")
        require(number(m.hwmon["applesmc"] / "pwm1_enable") == 2, "Existing manual fan control")
        claim.touch(mode=0o600, exist_ok=False)


def main():
    cmd = sys.argv[1] if len(sys.argv) == 2 else "status"
    if cmd == "status":
        print(read(Path("/run/air2012/profile")) or "Inactive")
        return
    require(os.geteuid() == 0, "Use sudo to change a profile")
    require(cmd in (*PROFILES, "auto", "apply", "restore", "fan-release", "fan-check"), "Invalid option")
    m = Machine()
    if cmd in ("fan-check", "apply"):
        for _ in range(20):
            if m.fan_ready() and (cmd == "fan-check" or m.power_ready()):
                break
            time.sleep(.5)
            m = Machine()
    if cmd.startswith("fan-"):
        fan_action(m, cmd)
    else:
        change(m, cmd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(str(exc))
