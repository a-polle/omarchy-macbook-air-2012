from fixture import Air, BAR, KERNEL, ROOT
import json
import os
import subprocess
from unittest.mock import patch

import desktop
import setup
from state import Conflict, Journal


class Installation(Air):
    def journal(self):
        return Journal(self.home, setup.STATE)

    def test_model_gate(self):
        self.assertTrue(self.m.supported)
        for model in ("MacBookAir5,2", "MacBookPro11,5", "", "MacBookAir6,1"):
            self.put("sys/class/dmi/id/product_name", model)
            self.reset_machine()
            for name in setup.DETAILS:
                with self.assertRaises(Conflict):
                    setup.prepare(self.m, name, [])
        self.assertEqual([], self.events)

    def test_other_os(self):
        self.put("etc/os-release", "ID=arch")
        self.reset_machine()
        self.assertFalse(self.m.supported)

    def test_dry_no_writes(self):
        tree = sorted(self.root.rglob("*"))
        setup.preview(self.m, setup.DETAILS)
        self.assertEqual(tree, sorted(self.root.rglob("*")))
        self.assertFalse(self.events)

    def test_i5_fixes_but_no_power(self):
        self.put("proc/cpuinfo", "model name : Intel Core i5-3317U")
        self.reset_machine()
        setup.prepare(self.m, "brightness", [])
        for name in ("power", "cooling"):
            with self.assertRaises(Conflict):
                setup.prepare(self.m, name, [])

    def test_desktop_cycle(self):
        path = self.home / desktop.SHELL
        original = path.read_bytes()
        with self.journal() as j:
            for option in ("wallpaper", "brightness", "dark", "effects", "graphics", "widget"):
                setup.install_one(self.m, j, option, self.execute)
                setup.install_one(self.m, j, option, self.execute)
            self.assertEqual(len(j.data["modules"]), 6)
            self.assertEqual(j.path.stat().st_mode & 0o777, 0o600)
            self.assertTrue((self.home / desktop.INTRO).exists())
            self.assertTrue(os.access(self.home / ".local/bin/air2012-light", os.X_OK))
            after = json.loads(path.read_bytes())
            self.assertEqual(after["idle"], BAR["idle"])
            self.assertEqual(after["bar"]["layout"]["right"], [{"id": "mba.status"}, {"id": "clock"}])
            self.assertEqual(len(j.data["packages"]), 2)
            names = list(j.data["files"])
        with self.journal() as j:
            setup.undo(self.m, j, self.execute)
            setup.undo(self.m, j, self.execute)
        self.assertEqual(original, path.read_bytes())
        for item in names:
            if item != desktop.SHELL:
                self.assertFalse((self.home / item).exists())
        with self.journal() as j:
            setup.install_one(self.m, j, "widget", self.execute)

    def test_preserve_other_edits(self):
        bar = self.home / desktop.SHELL
        with self.journal() as j:
            setup.install_one(self.m, j, "widget", self.execute)
            data = json.loads(bar.read_bytes())
            data["idle"]["lock"] = 600
            bar.write_text(json.dumps(data))
            setup.undo(self.m, j, self.execute)
        data = json.loads(bar.read_bytes())
        self.assertEqual(data["idle"]["lock"], 600)
        self.assertEqual(data["bar"], BAR["bar"])

    def test_drift_refuses(self):
        with self.journal() as j:
            setup.install_one(self.m, j, "brightness", self.execute)
            light = self.put(self.home / ".local/bin/air2012-light", "custom")
            with self.assertRaises(Conflict):
                setup.undo(self.m, j, self.execute)
            self.assertEqual(light.read_text(), "custom\n")

    def test_existing_override_and_dark_prerequisite(self):
        self.put(self.home / ".config/hypr/bindings.lua", "XF86MonBrightnessDown")
        self.put(self.home / ".config/uwsm/env.d/foo", "export LIBVA_DRIVER_NAME=keep")
        for name in ("brightness", "dark", "graphics"):
            with self.assertRaises(Conflict):
                setup.prepare(self.m, name, [])

    def test_reload_failure_undo(self):
        with self.journal() as j:
            def fail(*cmd):
                self.events.append(cmd)
                self.configerrors = ["bad config"] if len(self.events) == 1 else []
            with self.assertRaises(Conflict):
                setup.install_one(self.m, j, "brightness", fail)
            self.assertEqual(j.data["files"], {})
            self.assertFalse((self.home / ".local/bin/air2012-light").exists())
            self.assertEqual(len(self.events), 2)

    def test_symlink(self):
        other = self.put("outside", "other")
        (self.home / "test-link").symlink_to(other)
        with self.journal() as j:
            with self.assertRaises(Conflict):
                j.put("test-link", b"new")
            with self.assertRaises(Conflict):
                j.put("../test", b"new")
        self.assertEqual(other.read_text(), "other\n")

    def test_wrong_wifi(self):
        self.m.network = ["14e4:4331"]
        with self.assertRaises(Conflict):
            setup.packages(self.m, "wifi")

    def test_wl_reboot_only(self):
        with self.journal() as j:
            setup.install_one(self.m, j, "wifi", self.execute)
            self.assertEqual(j.data["packages"], ["broadcom-wl-dkms"])
            self.assertEqual(self.events, [("omarchy", "pkg", "add", "broadcom-wl-dkms")])
            self.assertFalse(j.data["files"])

    def test_wl_already_present(self):
        self.packages["broadcom-wl-dkms"] = "6"
        self.m.pci["14e4:4353"] = "wl"
        with self.journal() as j:
            setup.install_one(self.m, j, "wifi", self.execute)
            self.assertFalse(j.data["packages"])
            self.assertFalse(self.events)

    def test_headers(self):
        del self.packages["linux-omarchy-headers"]
        self.assertEqual(setup.packages(self.m, "wifi"), ["linux-omarchy-headers", "broadcom-wl-dkms"])
        self.packages["linux-omarchy-headers"] = "1:7.3.5-16"
        with self.assertRaises(Conflict):
            setup.packages(self.m, "wifi")
        self.m.kernel = KERNEL + ".other"
        with self.assertRaises(Conflict):
            setup.packages(self.m, "wifi")

    def test_package_failure(self):
        with self.journal() as j:
            def fail(*args):
                self.packages["libva-utils"] = "1"
                raise subprocess.CalledProcessError(1, args)
            with self.assertRaises(subprocess.CalledProcessError):
                setup.install_one(self.m, j, "graphics", fail)
            self.assertEqual(j.data["packages"], ["libva-utils"])
            self.assertFalse(j.data["files"])

    def test_dkms_build_failure(self):
        with self.journal() as j, patch.object(setup, "wl_ready", return_value=False):
            with self.assertRaises(Conflict):
                setup.install_one(self.m, j, "wifi", self.execute)
            self.assertEqual(j.data["packages"], ["broadcom-wl-dkms"])
            self.assertEqual(j.data["modules"], [])

    def test_script_brightness(self):
        # PATH contains only fake hardware commands plus flock. No display access.
        binpath = self.root / "bin"
        current = self.put("level", "1")
        ctl = self.put(binpath / "brightnessctl", """#!/bin/bash
case "$*" in
 *max) echo 15 ;;
 *get) echo "$(<"$LEVEL")" ;;
 *set*) echo "${!#}" >"$LEVEL" ;;
 *) exit 1 ;;
esac""")
        ctl.chmod(0o755)
        self.put(binpath / "omarchy-osd", "#!/bin/bash\nexit 0").chmod(0o755)
        (binpath / "flock").symlink_to("/usr/bin/flock")
        env = dict(PATH=str(binpath), HOME=str(self.home), LEVEL=str(current), XDG_RUNTIME_DIR=str(self.root))
        def key(action, expected):
            subprocess.run(["/bin/bash", ROOT / "modules/brightness.sh", action], env=env, check=True)
            self.assertEqual(int(current.read_text()), expected)
        key("down", 1)
        self.put(self.home / ".config/omarchy/air2012-allow-dark", "")
        key("down", 0)
        key("down", 0)
        key("up", 1)
        key("max", 15)
        key("up", 15)
        key("min", 0)

    def test_interactive_all_declined(self):
        with patch("builtins.input", return_value=""):
            setup.install(self.m, list(setup.DETAILS), self.execute)
        self.assertFalse(self.events)
        self.assertFalse(setup.read_state(self.m))

    def test_interactive_selective_restore_and_package_consent(self):
        with patch("builtins.input", side_effect=["n", "y", "n", "y"]):
            setup.install(self.m, ["wifi", "brightness", "wallpaper", "dark"], self.execute)
        self.assertEqual(setup.read_state(self.m)["modules"], ["brightness", "wifi"])
        with patch("builtins.input", side_effect=["y", "n"]):
            setup.uninstall(self.m, self.execute)
        self.assertFalse(setup.read_state(self.m)["files"])
        self.assertFalse(any("drop" in event for event in self.events))
        with patch("builtins.input", side_effect=["yes", "yes"]):
            setup.uninstall(self.m, self.execute)
        self.assertIn(("omarchy", "pkg", "drop", "broadcom-wl-dkms"), self.events)
        self.assertNotIn("broadcom-wl-dkms", setup.read_state(self.m)["packages"])

    def test_default_does_not_replace_existing_effects_flag(self):
        path = self.put(self.home / desktop.TOGGLES / "hypr/no-animations.lua", "user")
        files, deps = setup.prepare(self.m, "effects", [])
        self.assertFalse(files or deps)
        self.assertEqual(path.read_text(), "user\n")

    def test_no_video_wallpaper_replacement(self):
        self.m.query = lambda *a: "video/mp4"
        with self.assertRaises(Conflict):
            desktop.plan(self.m, "wallpaper")

    def test_interrupted_root_helper(self):
        def interrupted(*args):
            raise KeyboardInterrupt()
        with self.journal() as j:
            with self.assertRaises(KeyboardInterrupt):
                setup.install_one(self.m, j, "power", interrupted)
        self.assertEqual(setup.read_state(self.m).get("pending"), "power")
        with self.journal() as j:
            def record(*args):
                self.events.append(args)
            setup.undo(self.m, j, record)
        self.assertEqual(self.events[-1], (*setup.COMMAND, "undo"))
        self.assertNotIn("pending", setup.read_state(self.m))

    def test_already_staged_wifi(self):
        self.packages["broadcom-wl-dkms"] = "6"
        with self.assertRaisesRegex(Conflict, "not bound"):
            setup.prepare(self.m, "wifi", [])

    def test_interrupted_desktop_undo_does_not_repeat_system_undo(self):
        with self.journal() as j:
            j.mark("power")
            j.mark("brightness")
            events = []
            def fail_refresh(*args):
                events.append(args)
                if args[0] == "hyprctl":
                    raise OSError("desktop unavailable")
            with self.assertRaises(OSError):
                setup.undo(self.m, j, fail_refresh)
        with self.journal() as j:
            self.assertEqual(j.data["modules"], ["brightness"])
            setup.undo(self.m, j, lambda *args: events.append(args))
        self.assertEqual(events.count((*setup.COMMAND, "undo")), 1)

    def test_lock_contention(self):
        with self.journal():
            other = self.journal()
            with self.assertRaises(BlockingIOError):
                with other:
                    self.fail("Second writer acquired the lock")
            self.assertTrue(other.lock.closed)

    def test_custom_bar_edit_allows_other_components(self):
        with self.journal() as j:
            setup.install_one(self.m, j, "widget", self.execute)
        path = self.home / desktop.SHELL
        obj = json.loads(path.read_bytes())
        obj["idle"]["lock"] = 456
        path.write_text(json.dumps(obj))
        with patch("builtins.input", return_value="yes"):
            setup.install(self.m, ["brightness"], self.execute)
        with self.journal() as j:
            self.assertIn("brightness", j.data["modules"])
            setup.undo(self.m, j, self.execute)
        self.assertEqual(json.loads(path.read_bytes())["idle"]["lock"], 456)

    def test_recommended_preset(self):
        self.assertEqual(setup.RECOMMENDED, ("wallpaper", "brightness", "graphics", "widget"))
        setup.preview(self.m, list(setup.RECOMMENDED))
        self.assertFalse(setup.read_state(self.m))
        with patch("builtins.input", return_value="yes"):
            setup.install(self.m, list(setup.RECOMMENDED), self.execute)
        self.assertEqual(setup.read_state(self.m)["modules"], list(setup.RECOMMENDED))
