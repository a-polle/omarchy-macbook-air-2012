"""Synthetic MacBook and package/service state. Never dispatch a real system change."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "modules"), str(ROOT / "diagnostics")]
import desktop
from hardware import Machine
import system

KERNEL = "7.3.6-17-omarchy"
VERSION = "1:7.3.6-17"
BAR = {"version": 1, "bar": {"layout": {"right": [{"id": "clock"}], "left": []}},
       "idle": {"lock": 321}}


class Air(unittest.TestCase):
    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(data) + "\n")
        return path

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home/test"
        self.events = []
        self.units = {system.PPD: "enabled", system.THERMAL: "disabled", system.FAN: "disabled"}
        self.running = {system.PPD}
        self.packages = {"linux-omarchy": VERSION, "linux-omarchy-headers": VERSION,
                         "brightnessctl": "1", "omarchy": "4.6.1-1", "mbpfan": "2.5", "thermald": "2.5"}
        self.configerrors = [""]
        self.put("etc/os-release", "ID=omarchy")
        self.put("sys/class/dmi/id/product_name", "MacBookAir5,1")
        self.put("sys/class/dmi/id/sys_vendor", "Apple Inc.")
        self.put("proc/cpuinfo", "model name : Intel(R) Core(TM) i7-3667U CPU @ 2.00GHz")
        self.put("proc/meminfo", "MemTotal: 8000000 kB\nMemAvailable: 4500000 kB\nSwapTotal: 100\nSwapFree: 98")
        self.put("proc/stat", "cpu 1 2 3 4 5 6 7 8")
        self.put("sys/class/backlight/acpi_video0/max_brightness", 15)
        self.put("sys/class/power_supply/ADP1/online", 1)
        self.put("usr/lib/systemd/user/owed.service", "")
        self.put("usr/share/omarchy/default/hypr/toggles/no-animations.lua", "-- off")
        self.put(f"usr/lib/modules/{KERNEL}/build/include/config/kernel.release", KERNEL)
        self.put(f"usr/lib/modules/{KERNEL}/pkgbase", "linux-omarchy")
        self.put(self.home / ".config/hypr/hyprland.lua", 'require("default.hypr.toggles")')
        self.put(self.home / desktop.SHELL, json.dumps(BAR))
        for slot, vendor, device, cls, drv in (("net", "14e4", "4353", "028000", "brcmsmac"),
                                               ("gpu", "8086", "0166", "030000", "i915")):
            base = self.root / "sys/bus/pci/devices" / slot
            for key, val in (("vendor", vendor), ("device", device), ("class", cls)):
                self.put(base / key, "0x" + val)
            (base / "driver").symlink_to("../../drivers/" + drv)
        for name, value in {"name": "package-0", "enabled": 1,
                            "constraint_0_name": "long_term", "constraint_1_name": "short_term",
                            "constraint_0_power_limit_uw": 17000000, "constraint_1_power_limit_uw": 25000000}.items():
            self.put("sys/class/powercap/intel-rapl:0/" + name, value)
        for name, value in {"name": "applesmc", "fan1_input": 2100, "fan1_min": 2000,
                            "fan1_max": 6500, "pwm1_enable": 2}.items():
            self.put("sys/class/hwmon/hwmon3/" + name, value)
        self.put("sys/class/hwmon/hwmon2/name", "coretemp")
        self.put("sys/class/hwmon/hwmon2/temp1_input", 55000)
        self.put("sys/devices/system/cpu/intel_pstate/status", "passive")
        self.put("sys/devices/system/cpu/intel_pstate/no_turbo", 0)
        for i in range(4):
            for name, value in (("scaling_driver", "intel_cpufreq"), ("scaling_min_freq", 800000),
                                ("scaling_max_freq", 3200000)):
                self.put(f"sys/devices/system/cpu/cpufreq/policy{i}/" + name, value)
        for key, value in (("max", 1150), ("min", 350), ("boost", 1150)):
            self.put(f"sys/class/drm/card7/gt_{key}_freq_mhz", value)
        (self.root / "sys/class/drm/card7/device").symlink_to(self.root / "sys/bus/pci/devices/gpu")
        self.reset_machine()

    def reset_machine(self):
        self.m = Machine(self.root, self.home, self.query)
        self.m.kernel = KERNEL

    def query(self, cmd, *args, **kwargs):
        if cmd == "pacman":
            if args[0] == "-Si":
                return "Version  : " + VERSION
            return f"{args[-1]} {self.packages[args[-1]]}" if args[-1] in self.packages else ""
        if cmd == "systemctl":
            unit = args[-1]
            if args[0] == "is-enabled":
                return self.units.get(unit, "not-found")
            return "active" if unit in self.running else "inactive"
        if cmd == "file":
            return "image/webp"
        if cmd == "hyprctl":
            return json.dumps(self.configerrors)
        if cmd == "modinfo" and "broadcom-wl-dkms" in self.packages:
            return "/test/wl.ko.zst"
        return ""

    def execute(self, cmd, *args):
        self.events.append((cmd, *args))
        if cmd == "omarchy" and args[0] == "pkg":
            if args[1] == "drop":
                self.packages.pop(args[2])
            else:
                self.packages.update({k: "1" for k in args[args.index("add") + 1:]})
        elif cmd == "systemctl":
            op, unit = args[0], args[-1]
            if op in ("enable", "disable"):
                self.units[unit] = op + "d"
            if op == "mask":
                self.units[unit] = "masked"
            if op == "unmask":
                self.units[unit] = "enabled"
            if op in ("stop", "mask", "disable"):
                self.running.discard(unit)
            elif op == "start" or (op == "enable" and "--now" in args):
                self.running.add(unit)
        elif cmd not in ("omarchy", "hyprctl", "udevadm", "/usr/bin/python3"):
            raise AssertionError(f"Unexpected external call: {cmd}")
