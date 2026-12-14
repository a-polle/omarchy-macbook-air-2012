from fixture import Air
from unittest.mock import patch
import controller
from hardware import number
from state import Conflict, Journal
import system


class Profiles(Air):
    def setUp(self):
        super().setUp()
        self.running = {system.THERMAL}
        (self.root / "run").mkdir()
        (self.root / system.STATE).mkdir(parents=True)
        self.paths = controller.controls(self.m)

    def test_switch_and_restore(self):
        start = controller.snapshot(self.paths)
        for name, ac, expected in (("apply", 1, "balanced"), ("apply", 0, "saver"),
                                   ("performance", 0, "performance"), ("apply", 0, "performance"),
                                   ("auto", 0, "saver"), ("apply", 1, "balanced")):
            self.put("sys/class/power_supply/ADP1/online", ac)
            controller.change(self.m, name)
            self.assertEqual((self.root / "run/air2012/profile").read_text().strip(), expected)
            self.assertEqual(controller.snapshot(self.paths), controller.target(start, expected))
        controller.change(self.m, "restore")
        self.assertEqual(controller.snapshot(self.paths), start)
        self.assertFalse((self.root / "run/air2012/profile").exists())

    def test_values(self):
        controller.change(self.m, "saver")
        self.assertEqual(controller.snapshot(self.paths),
                         {"long": 6000000, "short": 9000000, "gpu": 650, "boost": 650,
                          "no_turbo": 1, **{f"policy{i}": 1600000 for i in range(4)}})
        controller.change(self.m, "performance")
        self.assertEqual(number(self.paths["long"]), 13000000)
        self.assertEqual(number(self.paths["boost"]), 1150)
        self.assertEqual(number(self.paths["no_turbo"]), 0)

    def test_lower_ceiling_wins(self):
        self.paths["long"].write_text("7000000")
        self.paths["no_turbo"].write_text("1")
        self.paths["gpu"].write_text("500")
        controller.change(self.m, "performance")
        self.assertEqual(number(self.paths["gpu"]), 500)
        self.assertEqual(number(self.paths["no_turbo"]), 1)
        self.assertEqual(number(self.paths["long"]), 7000000)

    def test_fail_closed_if_sensor_missing(self):
        start = controller.snapshot(self.paths)
        for name in ("fan1_input", "pwm1_enable"):
            with self.subTest(name=name):
                path = self.m.hwmon["applesmc"] / name
                original = path.read_text()
                path.unlink()
                with self.assertRaises(RuntimeError):
                    controller.change(self.m, "performance")
                self.assertEqual(controller.snapshot(self.paths), start)
                path.write_text(original)

    def test_write_failure_restores(self):
        start = controller.snapshot(self.paths)
        actual = controller.write_values
        def fail_once(paths, values):
            paths["long"].write_text(str(values["long"]))
            if values != start:
                raise OSError("Simulated refusal")
            actual(paths, values)
        with patch.object(controller, "write_values", fail_once), self.assertRaises(OSError):
            controller.change(self.m, "balanced")
        self.assertEqual(controller.snapshot(self.paths), start)

    def test_conflicting_service(self):
        self.running.add("tlp.service")
        with self.assertRaises(RuntimeError):
            controller.change(self.m, "balanced")
        with self.assertRaises(Conflict):
            system.preflight(self.m, "power")

    def test_no_thermal_service(self):
        self.running.clear()
        with self.assertRaises(RuntimeError):
            controller.change(self.m, "saver")

    def test_competing_service_does_not_save_baseline(self):
        self.running.add("laptop-mode.service")
        with self.assertRaises(RuntimeError):
            controller.change(self.m, "performance")
        self.assertFalse((self.root / "run/air2012/baseline.json").exists())

    def test_fan_cleanup(self):
        fan = self.m.hwmon["applesmc"] / "pwm1_enable"
        controller.fan_action(self.m, "fan-check")
        fan.write_text("1")
        controller.fan_action(self.m, "fan-release")
        self.assertEqual(number(fan), 2)
        # ExecStopPost can also run after a failed ExecStartPre.
        fan.write_text("1")
        with self.assertRaises(RuntimeError):
            controller.fan_action(self.m, "fan-check")
        controller.fan_action(self.m, "fan-release")
        self.assertEqual(number(fan), 1)


class Services(Air):
    def test_system_install_and_restore(self):
        with Journal(self.root, system.STATE) as j:
            for name in ("power", "cooling"):
                system.apply(j, self.m, name, self.execute)
                system.apply(j, self.m, name, self.execute)
            self.assertEqual(self.units[system.PPD], "masked")
            self.assertTrue((self.root / "usr/local/lib/air2012/controller.py").is_file())
            self.assertFalse((self.root / "etc/mbpfan.conf").is_file())
            self.assertEqual(self.running, {system.POWER, system.THERMAL, system.FAN})
            system.restore(j, set(j.data["services"]), list(j.data["files"]), self.execute)
            self.assertFalse((self.root / "usr/local/lib/air2012/controller.py").exists())
            self.assertEqual(self.running, {system.PPD})
            self.assertFalse(j.data["files"])

    def test_cooling_first_then_power_failure(self):
        def fail(cmd, *args):
            if args == ("enable", "--now", system.POWER):
                raise OSError("Simulated service failure")
            self.execute(cmd, *args)
        with Journal(self.root, system.STATE) as j:
            system.apply(j, self.m, "cooling", self.execute)
            with self.assertRaises(OSError):
                system.apply(j, self.m, "power", fail)
            self.assertEqual(self.running, {system.PPD, system.FAN})
            self.assertEqual(j.data["modules"], ["cooling"])
            self.assertTrue((self.root / "usr/local/lib/air2012/controller.py").is_file())
            self.assertFalse((self.root / "usr/local/bin/air2012-power").exists())

    def test_conflict_with_existing_kit(self):
        self.put("usr/local/sbin/mba-power", "custom")
        with self.assertRaises(Conflict):
            system.preflight(self.m, "power")
        self.running.add(system.FAN)
        with self.assertRaises(Conflict):
            system.preflight(self.m, "cooling")

    def test_ppd_already_masked(self):
        self.units[system.PPD] = "masked"
        self.running.clear()
        with Journal(self.root, system.STATE) as j:
            system.apply(j, self.m, "power", self.execute)
            system.restore(j, set(j.data["services"]), list(j.data["files"]), self.execute)
        self.assertEqual(self.units[system.PPD], "masked")
        self.assertEqual(self.running, set())

    def test_reject_unreadable_temperature(self):
        (self.m.hwmon["coretemp"] / "temp1_input").write_text("")
        for component in ("power", "cooling"):
            with self.assertRaises(Conflict):
                system.preflight(self.m, component)

    def test_cannot_take_over_existing_manual_fan(self):
        (self.m.hwmon["applesmc"] / "pwm1_enable").write_text("1")
        with self.assertRaises(Conflict):
            system.preflight(self.m, "cooling")
        self.assertFalse(self.events)

    def test_unknown_service_state(self):
        self.m.query = lambda *args: ""
        for name in ("cooling", "power"):
            with self.assertRaisesRegex(Conflict, "service state"):
                system.preflight(self.m, name)
        self.assertFalse(self.events)

    def test_thermal_conf_installed_and_removed(self):
        conf = self.root / "etc/thermald/thermal-conf.xml"
        self.running.add(system.THERMAL)
        with Journal(self.root, system.STATE) as j:
            system.apply(j, self.m, "power", self.execute)
            self.assertTrue(conf.is_file())
            self.assertIn("88000", conf.read_text())
            self.assertIn(("systemctl", "restart", system.THERMAL), self.events)
            self.events.clear()
            system.restore(j, set(j.data["services"]), list(j.data["files"]), self.execute)
            self.assertFalse(conf.exists())
            self.assertIn(("systemctl", "restart", system.THERMAL), self.events)

    def test_existing_thermal_conf_preserved(self):
        conf = self.put("etc/thermald/thermal-conf.xml", "<ThermalConfiguration/>")
        with Journal(self.root, system.STATE) as j:
            system.apply(j, self.m, "power", self.execute)
            self.assertEqual(conf.read_text(), "<ThermalConfiguration/>\n")
            system.restore(j, set(j.data["services"]), list(j.data["files"]), self.execute)
            self.assertEqual(conf.read_text(), "<ThermalConfiguration/>\n")
