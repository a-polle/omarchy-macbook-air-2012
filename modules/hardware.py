"""Read-only discovery. Fixture paths are supplied by tests, never the CLI."""
from pathlib import Path
import os
import platform
import re
import subprocess

MODEL = "MacBookAir5,1"
WIFI = "14e4:4353"
GPU = "8086:0166"
CPU = "i7-3667U"


def read(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def number(path):
    value = read(path)
    return int(value) if re.fullmatch(r"-?\d{1,18}", value) else None


def output(*args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace",
                              env=dict(os.environ, LC_ALL="C"), timeout=timeout).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def driver(device):
    try:
        return device.joinpath("driver").readlink().name
    except OSError:
        return ""


class Machine:
    def __init__(self, root=Path("/"), home=None, query=output):
        self.root, self.home, self.query = root, home or Path.home(), query
        self.sys = root / "sys"
        self.proc = root / "proc"
        self.dmi = self.sys / "class/dmi/id"
        self.model = read(self.dmi / "product_name")
        self.apple = read(self.dmi / "sys_vendor") == "Apple Inc."
        self.omarchy = bool(re.search(r'^ID="?omarchy"?$', read(root / "etc/os-release"), re.M))
        self.kernel = platform.release()
        cpu = re.search(r"model name\s*:\s*.*?\b(i[3579]-\d{4,5}[A-Z]*)\b",
                        read(self.proc / "cpuinfo"))
        self.cpu = cpu[1] if cpu else None
        self.pci = {}
        self.network = []
        for path in sorted((self.sys / "bus/pci/devices").glob("*")):
            pair = ":".join(read(path / key).removeprefix("0x") for key in ("vendor", "device"))
            if re.fullmatch("[a-f0-9]{4}:[a-f0-9]{4}", pair):
                self.pci[pair] = driver(path)
                if read(path / "class").startswith("0x0280"):
                    self.network.append(pair)
        self.light = self.sys / "class/backlight/acpi_video0"
        self.rapl = self.sys / "class/powercap/intel-rapl:0"
        self.hwmon = {read(p / "name"): p for p in (self.sys / "class/hwmon").glob("hwmon*")}
        self.card = next((p for p in (self.sys / "class/drm").glob("card[0-9]*")
                          if re.fullmatch(r"card\d+", p.name) and driver(p / "device") == "i915"), None)

    @property
    def supported(self):
        return self.apple and self.model == MODEL and self.omarchy

    def package(self, name):
        parts = self.query("pacman", "-Q", name).split()
        if len(parts) == 2 and parts[0] == name and re.fullmatch(r"[0-9][0-9a-zA-Z._+~:-]{0,80}", parts[1]):
            return parts[1]
        return None

    def fan_ready(self):
        smc = self.hwmon.get("applesmc")
        core = self.hwmon.get("coretemp")
        return bool(core and 0 < (number(core / "temp1_input") or 0) < 105000 and
                    smc and number(smc / "fan1_min") == 2000 and
                    number(smc / "fan1_max") == 6500 and
                    (number(smc / "fan1_input") or 0) > 0 and
                    number(smc / "pwm1_enable") in (1, 2) and
                    not (smc / "fan2_input").exists())

    def power_ready(self):
        cpu = self.sys / "devices/system/cpu"
        return bool(self.cpu == CPU and self.card and self.pci.get(GPU) == "i915" and
                    read(self.rapl / "name") == "package-0" and
                    read(self.rapl / "enabled") == "1" and
                    read(self.rapl / "constraint_0_name") == "long_term" and
                    read(self.rapl / "constraint_1_name") == "short_term" and
                    read(cpu / "intel_pstate/status") == "passive" and
                    (cpu / "intel_pstate/no_turbo").exists() and
                    (cpu / "cpufreq/policy0/scaling_max_freq").exists() and
                    (self.card / "gt_max_freq_mhz").exists() and
                    (self.card / "gt_boost_freq_mhz").exists() and
                    read(self.sys / "class/power_supply/ADP1/online") in ("0", "1"))
