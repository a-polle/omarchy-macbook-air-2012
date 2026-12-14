"""Privileged portion, run only for the two experimental opt-ins."""
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hardware import CPU, Machine, number
from state import Conflict, Journal

REPO = Path(__file__).resolve().parent.parent
STATE = "var/lib/omarchy-air2012"
PPD = "power-profiles-daemon.service"
FAN = "mbpfan.service"
POWER = "air2012-power.service"
THERMAL = "thermald.service"
HELPER = "/usr/local/lib/air2012/controller.py"


def run(*cmd):
    subprocess.run(cmd, check=True)


def unit_state(m, unit):
    return m.query("systemctl", "is-enabled", unit) or "missing"


def active(m, unit):
    return m.query("systemctl", "is-active", unit) == "active"


def preflight(m, name):
    if not m.supported or m.cpu != CPU or not m.fan_ready():
        raise Conflict("This option requires the reference i7 and single Apple fan with readable sensors.")
    if not m.query("systemctl", "is-active", "systemd-journald.service"):
        raise Conflict("Cannot read system service state. No system changes made.")
    if name == "power":
        if unit_state(m, POWER) not in ("missing", "not-found"):
            raise Conflict("Power unit already installed")
        if not m.power_ready():
            raise Conflict("Missing RAPL, passive Intel CPU, GPU or AC controls. Check the hardware guide.")
        if (m.root / "usr/local/sbin/mba-power").exists():
            raise Conflict("A custom mba-power controller is already installed. Keep the existing configuration.")
        for service in ("tlp", "tuned", "auto-cpufreq", "system76-power", "rapl-powercap", "laptop-mode"):
            unit = service + ".service"
            if active(m, unit) or unit_state(m, unit).startswith("enabled"):
                raise Conflict(f"Existing {unit} policy. Leave it in place and skip power.")
        if unit_state(m, PPD) not in ("enabled", "disabled", "static", "masked", "missing", "not-found"):
            raise Conflict("Unsupported power-profiles-daemon state")
        if unit_state(m, THERMAL) not in ("enabled", "disabled", "missing", "not-found"):
            raise Conflict("thermald is masked or managed elsewhere")
    if name == "cooling":
        if active(m, FAN) or unit_state(m, FAN) not in ("disabled", "missing", "not-found"):
            raise Conflict("Existing mbpfan service. Do not stack fan controllers.")
        if number(m.hwmon["applesmc"] / "pwm1_enable") != 2:
            raise Conflict("Fan is already under manual control.")
        if list((m.root / "etc/systemd/system/mbpfan.service.d").glob("*.conf")):
            raise Conflict("Existing mbpfan overrides. Review them separately.")


def reload_services(execute):
    execute("systemctl", "daemon-reload")
    execute("udevadm", "control", "--reload-rules")


def remember(j, m, unit):
    j.data["services"][unit] = [unit_state(m, unit), active(m, unit)]
    j.save()


def restore(j, units, names, execute):
    old = j.data["services"]
    if POWER in units and "etc/air2012-power-enabled" in names:
        # Prevent a mains change from reapplying limits partway through removal.
        j.undo_files(["etc/air2012-power-enabled"])
        names = [name for name in names if name != "etc/air2012-power-enabled"]
    for unit in (POWER, FAN):
        if unit in units:
            execute("systemctl", "disable", "--now", unit)
            if unit == POWER:
                execute("/usr/bin/python3", "-IB", HELPER, "restore")
                (j.folder / "mode").unlink(missing_ok=True)
            else:
                execute("/usr/bin/python3", "-IB", HELPER, "fan-release")
            del old[unit]
            j.save()
    j.undo_files(names)
    reload_services(execute)
    if THERMAL in units:
        enabled, running = old[THERMAL]
        if not running:
            execute("systemctl", "stop", THERMAL)
        elif "etc/thermald/thermal-conf.xml" in names:
            execute("systemctl", "restart", THERMAL)
        if enabled == "disabled":
            execute("systemctl", "disable", THERMAL)
    if PPD in units:
        _, running = old[PPD]
        execute("systemctl", "unmask", PPD)
        if running:
            execute("systemctl", "start", PPD)
    for unit in units:
        old.pop(unit, None)
    j.save()


def apply(j, m, name, execute=run):
    if name in j.data["modules"]:
        print(f"Already installed: {name}")
        return
    preflight(m, name)
    previous = set(j.data["files"])
    old_units = set(j.data["services"])

    def put(target, source, mode=0o644):
        j.put(target, (REPO / source).read_bytes(), mode)

    try:
        for file in ("hardware.py", "controller.py"):
            put("usr/local/lib/air2012/" + file, "modules/" + file)
        if name == "power":
            if unit_state(m, THERMAL) not in ("enabled", "disabled"):
                raise Conflict("Install thermald first")
            put("usr/local/bin/air2012-power", "configs/air2012-power", 0o755)
            put("etc/systemd/system/" + POWER, "configs/" + POWER)
            put("etc/udev/rules.d/90-air2012.rules", "configs/90-air2012.rules")
            j.put("etc/modules-load.d/air2012.conf",
                  b"intel_rapl_msr\nx86_pkg_temp_thermal\nintel_powerclamp\n")
            installed_thermal_conf = not (m.root / "etc/thermald/thermal-conf.xml").exists()
            if installed_thermal_conf:
                put("etc/thermald/thermal-conf.xml", "configs/thermal-conf.xml")
            reload_services(execute)
            if unit_state(m, PPD) not in ("missing", "not-found", "masked"):
                remember(j, m, PPD)
                execute("systemctl", "mask", "--now", PPD)
            was_running = active(m, THERMAL)
            remember(j, m, THERMAL)
            if was_running and installed_thermal_conf:
                execute("systemctl", "enable", THERMAL)
                execute("systemctl", "restart", THERMAL)
            else:
                execute("systemctl", "enable", "--now", THERMAL)
            remember(j, m, POWER)
            j.put("etc/air2012-power-enabled", b"")
            execute("systemctl", "enable", "--now", POWER)
        elif name == "cooling":
            if unit_state(m, FAN) != "disabled":
                raise Conflict("Install mbpfan before enabling the guard")
            put("etc/air2012-mbpfan.conf", "configs/mbpfan.conf")
            put("etc/systemd/system/mbpfan.service.d/80-air2012.conf", "configs/fan-guard.conf")
            reload_services(execute)
            remember(j, m, FAN)
            execute("systemctl", "enable", "--now", FAN)
            if not active(m, FAN):
                raise Conflict("Fan service did not start")
        else:
            raise Conflict("Unknown component")
        j.mark(name)
    except BaseException:
        created = [n for n in j.data["files"] if n not in previous]
        restore(j, set(j.data["services"]) - old_units, created, execute)
        raise


def main():
    if os.geteuid() != 0 or sys.argv[1:] not in (["power"], ["cooling"], ["undo"]):
        sys.exit("Use ./setup.sh for installation.")
    os.environ["PATH"] = "/usr/bin:/usr/sbin"
    m = Machine()
    if not m.supported:
        raise Conflict("This system is not the supported Omarchy model")
    with Journal(m.root, STATE) as j:
        if j.drift():
            raise Conflict("Managed system files were edited. Review the private journal before undoing changes.")
        if sys.argv[1] == "undo":
            restore(j, set(j.data["services"]), list(j.data["files"]), run)
            j.data["modules"] = []
            j.save()
        else:
            apply(j, m, sys.argv[1])


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
