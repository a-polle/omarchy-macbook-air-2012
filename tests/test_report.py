from fixture import Air, ROOT
import ipaddress
import json
import re
import unittest

import report


class Reports(Air):
    def test_private_inputs_filtered(self):
        sentinel = "PRIVATE-REJECT-ME"
        self.put("sys/class/dmi/id/bios_version", sentinel)
        self.put("sys/class/dmi/id/product_serial", sentinel)
        self.put("sys/class/dmi/id/product_uuid", sentinel)
        self.m.kernel = "7.3.6-" + sentinel
        self.packages["tlp"] = sentinel
        def unsafe(cmd, *args, **kw):
            if cmd == "omarchy":
                return json.dumps({"machine": {"sku": sentinel}, "checks": [
                    {"id": "wifi", "result": "pass", "detail": sentinel},
                    {"id": "services", "result": sentinel}, {"id": sentinel, "result": "pass"}]})
            if cmd == "sudo":
                return sentinel + "\nSMART overall-health self-assessment test result: PASSED"
            return self.query(cmd, *args, **kw) or sentinel
        self.put("sys/block/sda/device/model", "APPLE SSD " + sentinel)
        self.m.query = unsafe
        data = report.gather(self.m, True)
        self.assertNotIn(sentinel, json.dumps(data))
        self.assertNotIn(sentinel, report.markdown(data))
        self.assertEqual(data["rollcall"]["wifi"], "pass")
        self.assertEqual(data["storage"]["sda_SMART"], "PASSED")
        self.assertFalse(report.verified(data))

    def test_rollcall_skip_fails_verify(self):
        initial = report.gather(self.m)
        initial["rollcall"] = dict.fromkeys(report.CHECKS, "pass")
        self.assertTrue(report.verified(initial))
        for value in ["fail", "skip", "unavailable"]:
            initial["rollcall"]["wifi"] = value
            self.assertFalse(report.verified(initial))
        self.assertFalse(report.verified(report.gather(self.m)))
        for bad in ("", "false", "{}", "[]", "non-json"):
            self.assertTrue(all(v == "unavailable" for v in report.rollcall(bad).values()))

    def test_total_boot_time(self):
        self.m.query = lambda *a: "Startup finished in 5.051s (firmware) + 1.747s (loader) + 16.176s (kernel) + 3.871s (userspace) = 26.847s \ngraphical.target reached after 3.477s in userspace."
        self.assertEqual(report.boot_time(self.m), "26.847s")
        self.m.query = lambda *a: "Startup finished in 236ms (userspace)"
        self.assertEqual(report.boot_time(self.m, True), "236ms")

    def test_passive_sample(self):
        iface = "sys/bus/pci/devices/net/net/PRIVATE-INTERFACE/"
        self.put(iface + "carrier_changes", 10)
        self.put(iface + "operstate", "up")
        bat = "sys/class/power_supply/BAT0/"
        self.put(bat + "status", "Discharging")
        self.put(bat + "current_now", 1000000)
        self.put(bat + "voltage_now", 7500000)
        def workload(_):
            self.put("proc/stat", "cpu 11 2 3 14 5 6 7 8")
            self.put(iface + "carrier_changes", 12)
        data = report.sample(self.m, 2, workload)
        self.assertEqual(data["cpu_busy_percent"], 50)
        self.assertEqual(data["discharge_W"]["median"], 7.5)
        self.assertEqual(data["wifi_carrier_changes"], 2)
        self.assertNotIn("PRIVATE", str(data))
        self.put(bat + "status", "Charging")
        self.assertNotIn("discharge_W", report.sample(self.m, 1, lambda s: None))

    def test_storage_opt_in(self):
        def no_root(*args, **kw):
            self.assertNotEqual(args[0], "sudo")
            return self.query(*args, **kw)
        self.m.query = no_root
        self.assertNotIn("storage", report.gather(self.m))


class Publication(unittest.TestCase):
    def test_reference(self):
        data = json.loads((ROOT / "reports/reference.json").read_text())
        self.assertTrue(report.verified(data))
        self.assertEqual(data["hardware"]["wifi_PCI"], ["14e4:4353"])
        self.assertEqual(data["hardware"]["cpu"], "i7-3667U")
        self.assertEqual(data["storage"]["btrfs_root_errors"], 0)
        self.assertTrue(data["desktop"]["animations"])
        self.assertTrue(data["desktop"]["intros_disabled"])
        self.assertEqual(data["desktop"]["background_type"], "image")
        self.assertEqual(data["system"]["boot_system"], "26.847s")

    def test_reports_are_shareable(self):
        for path in (ROOT / "reports").glob("*"):
            raw = path.read_text()
            if path.suffix == ".json":
                json.loads(raw)
            for candidate in re.findall(r"(?<![.\d])(?:\d{1,3}\.){3}\d{1,3}(?![.\d])", raw):
                with self.assertRaises(ipaddress.AddressValueError):
                    ipaddress.IPv4Address(candidate)
            self.assertNotRegex(raw, r"(?i)(/home/|@[a-z0-9]|(?:[\da-f]{2}:){5}[\da-f]{2}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})")

    def test_widget_sinks(self):
        path = ROOT / "plugins/mba.status"
        qml = (path / "BarWidget.qml").read_text()
        self.assertIn("/^[0-9]{1,6}$/", qml)
        self.assertIn('["balanced", "performance", "saver"].includes', qml)
        self.assertNotIn("root.sample", "\n".join(line for line in qml.splitlines() if "text:" in line or "tooltipText:" in line))
        keys = json.loads((path / "i18n/en.json").read_text()).keys()
        for locale in (path / "i18n").glob("*.json"):
            self.assertEqual(keys, json.loads(locale.read_text()).keys())

    def test_docs(self):
        for path in ROOT.rglob("*.md"):
            if ".git" in path.parts:
                continue
            raw = path.read_text()
            for link in re.findall(r"\]\(([^)]+)\)", raw):
                if link.startswith(("https://", "#")) or link == "REPOSITORY_URL":
                    continue
                self.assertTrue((path.parent / link.split("#")[0]).exists(), f"{path.name} -> {link}")

    def test_all_sample_windows_present(self):
        data = json.loads((ROOT / "reports/five-minute-sample.json").read_text())
        self.assertEqual(data["seconds_each"], 25)
        self.assertEqual(len(data["windows"]), 12)
        self.assertEqual(sum(w["samples"] for w in data["windows"]), 300)
        for window in data["windows"]:
            self.assertTrue(window["wifi_up_at_both_ends"])
            for key in ("wifi_carrier_changes", "wifi_rx_errors", "wifi_tx_errors"):
                self.assertEqual(window[key], 0)
