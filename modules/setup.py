"""Interactive setup for the 11-inch Mid-2012 MacBook Air."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desktop
import system
from hardware import Machine, WIFI, read
from state import Conflict, Journal

STATE = ".local/state/omarchy-air2012"
SYSTEM = ("power", "cooling")
RECOMMENDED = ("wallpaper", "brightness", "graphics", "widget")
DETAILS = {
    "wallpaper": "Keep your still image, disable background intros and pause Owe on login",
    "brightness": "Use raw panel steps for brightness keys (including Alt and Shift), minimum 1",
    "dark": "Allow a completely black panel at level 0. Requires brightness",
    "graphics": "Install the Intel i965 video driver and set the user VA-API environment",
    "widget": "Add a compact read-only temperature widget with fan, memory and profile details",
    "effects": "Disable animations, blur and shadows (optional; reference keeps animations and blur)",
    "wifi": "Switch BCM43224 to proprietary wl at reboot. Have tethering ready. Can disrupt Wi-Fi",
    "power": "Experimental i7 profiles. Mask power-profiles-daemon and enable thermald plus Auto",
    "cooling": "Experimental manual fan curve. Requires mbpfan from AUR and replaces firmware control",
}
COMMAND = ("sudo", "/usr/bin/python3", "-IB", str(desktop.REPO / "modules/system.py"))


def info(m):
    print("Omarchy Air 2012 • Community preview")
    print(f"Supported model and OS: {m.supported} | CPU: {m.cpu or 'unknown'}")
    print(f"BCM43224: {WIFI in m.network} | driver: {m.pci.get(WIFI) or 'unavailable'}")
    print(f"Single fan detected: {m.fan_ready()} | power interfaces: {m.power_ready()}")
    size = read(m.sys / "block/zram0/disksize")
    zram = f"{int(size) / 2**30:.2f} GiB" if size.isdigit() else "unknown"
    print(f"zram: {zram} | swappiness: {read(m.proc / 'sys/vm/swappiness') or 'unknown'} (left unchanged)")
    print("Run ./setup.sh --verify for hardware tests or --report for shareable details.")


def wl_ready(m):
    return bool(m.query("modinfo", "-k", m.kernel, "-F", "filename", "wl"))


def packages(m, name):
    if name == "wifi":
        if m.network != [WIFI]:
            raise Conflict("Requires a single BCM43224 [14e4:4353] wireless card")
        if m.pci.get(WIFI) == "wl" and wl_ready(m):
            return []
        modules = m.root / "usr/lib/modules" / m.kernel
        if read(modules / "pkgbase") != "linux-omarchy":
            raise Conflict("Use the supported linux-omarchy kernel. Reboot after updates.")
        installed = m.package("linux-omarchy")
        headers = m.package("linux-omarchy-headers")
        if not installed or installed.split(":")[-1] + "-omarchy" != m.kernel:
            raise Conflict("Kernel package and running kernel differ. Reboot and recheck.")
        if headers and (installed != headers or read(modules / "build/include/config/kernel.release") != m.kernel):
            raise Conflict("Kernel headers do not match. Run omarchy update and reboot.")
        if not headers:
            repo = m.query("pacman", "-Si", "linux-omarchy-headers")
            if not any(line.startswith("Version ") and line.split(":", 1)[-1].strip() == installed
                       for line in repo.splitlines()):
                raise Conflict("Matching headers unavailable. Use omarchy update and reboot first.")
        if m.package("b43-firmware"):
            raise Conflict("Existing Broadcom firmware selection. Do not replace automatically.")
        names = ["linux-omarchy-headers", "broadcom-wl-dkms"]
    else:
        names = {"graphics": ["libva-intel-driver", "libva-utils"],
                 "brightness": ["brightnessctl"], "power": ["thermald"],
                 "cooling": ["mbpfan"]}.get(name, [])
    return [p for p in names if not m.package(p)]


def prepare(m, name, installed):
    if not m.supported:
        raise Conflict("Installation is limited to Apple MacBookAir5,1 running Omarchy")
    if name == "dark" and "brightness" not in installed:
        raise Conflict("Select brightness first")
    if name in SYSTEM:
        system.preflight(m, name)
    files = desktop.plan(m, name)
    needed = packages(m, name)
    if name == "wifi" and not needed:
        if not wl_ready(m):
            raise Conflict("wl is missing for the current kernel. Check dkms status.")
        if m.pci.get(WIFI) != "wl":
            raise Conflict("wl is available but not bound. Inspect module selection after reboot.")
    return files, needed


def read_state(m):
    path = m.home / STATE / "state.json"
    return json.loads(path.read_bytes()) if path.is_file() else {}


def describe(name, files, needed):
    print(f"  {name} — {DETAILS[name]}")
    if needed:
        print("    Packages to add:", ", ".join(needed))
        if "mbpfan" in needed:
            print("    Review the AUR recipe first. Omarchy invokes yay without extra prompts.")
    for path in files:
        print("    ~/" + path)
    if name in SYSTEM:
        print("    Root helpers in /usr/local/lib/air2012 and private state in /var/lib/omarchy-air2012")
    if name == "power":
        print("    Adds air2012-power command, systemd unit, Intel module list, AC change rule and 88 C thermald backstop")
        print("    Refuses active TLP. The stock profile menu may be unavailable while installed.")
    elif name == "cooling":
        print("    Adds mbpfan service override with a private curve at /etc/air2012-mbpfan.conf")
        print("    Replaces firmware control while running. Monitor fan speed and temperature.")
    elif name == "wifi":
        print("    The package adds driver blacklists. No live module swap. Check DKMS before reboot.")


def preview(m, names):
    installed = read_state(m).get("modules", [])
    print("\nAvailable components (no changes)")
    for name in DETAILS:
        if name not in names:
            continue
        if name in installed:
            print(f"  {name}: recorded as installed")
            continue
        try:
            files, needed = prepare(m, name, installed)
            if name not in SYSTEM and not files and not needed:
                print(f"  {name}: already covered. Nothing to change.")
                continue
            describe(name, files, needed)
            installed.append(name)
        except Conflict as exc:
            print(f"  {name}: skipped — {exc}")


def yes(prompt):
    return input(prompt + " [y/N] ").strip().lower() in ("y", "yes")


def install_one(m, j, name, execute=system.run):
    if name in j.data["modules"]:
        print(f"Already installed: {name}")
        return
    files, needed = prepare(m, name, j.data["modules"])
    if not files and not needed and name not in SYSTEM:
        print(f"Nothing to change for {name}.")
        return
    if needed:
        group = ("aur",) if name == "cooling" else ()
        try:
            execute("omarchy", "pkg", *group, "add", *needed)
        finally:
            for pkg in needed:
                if m.package(pkg) and pkg not in j.data["packages"]:
                    j.data["packages"].append(pkg)
            j.save()
        if any(not m.package(pkg) for pkg in needed):
            raise Conflict("Package installation incomplete. Review installed packages before continuing.")
    if name == "wifi":
        if not wl_ready(m):
            raise Conflict("DKMS did not build wl. Keep tethering available. See docs/recovery.md before rebooting.")
        print("Driver installed. Keep your current session connected. Reboot manually to test wl.")
    if name in SYSTEM:
        j.data["pending"] = name
        j.save()
        execute(*COMMAND, name)
        j.mark(name)
        del j.data["pending"]
        j.save()
    else:
        desktop.install(j, m, name, files, execute)
    print(f"Installed {name}.")


def install(m, requested, execute=system.run):
    with Journal(m.home, STATE) as j:
        if j.data.get("pending"):
            raise Conflict("Incomplete system setup. Run --uninstall before trying again.")
        if any(path != desktop.SHELL for path in j.drift()):
            raise Conflict("Managed files have changed. Review the recovery guide first.")
        for name in DETAILS:
            if name not in requested or name in j.data["modules"]:
                continue
            try:
                files, needed = prepare(m, name, j.data["modules"])
            except Conflict as exc:
                if len(requested) == 1:
                    raise
                print(f"Skipping {name}: {exc}")
                continue
            if not files and not needed and name not in SYSTEM:
                print(f"{name} already covered.")
                continue
            print()
            describe(name, files, needed)
            if yes("Apply this component?"):
                install_one(m, j, name, execute)
        print("Recorded components:", ", ".join(j.data["modules"]) or "none")
        print("Log out and in for desktop environment, intro and wallpaper startup changes.")


def undo(m, j, execute=system.run):
    files = j.data["files"]
    previous = j.data["modules"]
    changed = [n for n in j.drift() if n != desktop.SHELL]
    if changed:
        raise Conflict("Preserved edits. Review these files before uninstalling: " + ", ".join(changed))
    if any(name in SYSTEM for name in previous) or j.data.get("pending"):
        execute(*COMMAND, "undo")
        j.data["modules"] = [name for name in previous if name not in SYSTEM]
        j.data.pop("pending", None)
        j.save()
    if desktop.SHELL in files:
        desktop.remove_widget(j)
    j.undo_files()
    desktop.refresh(m, previous, execute)
    j.data["modules"] = []
    j.save()


def uninstall(m, execute=system.run):
    if not read_state(m):
        print("No installation journal for this account.")
        return
    with Journal(m.home, STATE) as j:
        print("Components:", ", ".join(j.data["modules"]) or "none")
        if yes("Undo this kit's recorded file and service changes?"):
            undo(m, j, execute)
            print("Settings restored. Log out and back in to refresh the session.")
            new = [p for p in j.data["packages"] if m.package(p)]
            if new:
                print("Added packages remain installed:", ", ".join(new))
                print("See docs/recovery.md. Keep headers and shared dependencies if in doubt.")
            if "broadcom-wl-dkms" in new:
                if yes("Remove the newly added wl driver and unused dependencies? Have backup networking ready."):
                    execute("omarchy", "pkg", "drop", "broadcom-wl-dkms")
                    j.data["packages"].remove("broadcom-wl-dkms")
                    j.save()
                    print("Check for custom blacklists, then reboot to restore the kernel driver.")


def main():
    parser = argparse.ArgumentParser(prog="./setup.sh", description=__doc__,
        epilog="Also: --recommended | --verify | --report [--json] [--storage] | --benchmark [--seconds N] [--windows N]. "
               "Components: " + ", ".join(DETAILS))
    options = parser.add_mutually_exclusive_group()
    for action in ("check", "dry-run", "install", "uninstall"):
        options.add_argument("--" + action, action="store_true")
    parser.add_argument("--recommended", action="store_true",
        help="Select the safe everyday desktop set: " + ", ".join(RECOMMENDED))
    parser.add_argument("components", nargs="*", metavar="component")
    args = parser.parse_args()
    if args.recommended and (args.components or args.check or args.uninstall):
        parser.error("Use --recommended on its own or with --dry-run / --install")
    if set(args.components) - DETAILS.keys() or (args.components and not (args.install or args.dry_run)):
        parser.error("Use --install or --dry-run and a listed component name")
    m = Machine()
    info(m)
    if args.check:
        return
    names = list(RECOMMENDED) if args.recommended else (args.components or list(DETAILS))
    if args.dry_run or not (args.install or args.uninstall or args.recommended):
        preview(m, names)
        if args.dry_run or not sys.stdin.isatty():
            return
    if not m.supported:
        raise Conflict("Installation is limited to MacBookAir5,1 on Omarchy.")
    if os.geteuid() == 0 or not sys.stdin.isatty():
        raise Conflict("Use your normal user in an interactive terminal.")
    if args.uninstall:
        uninstall(m)
    elif args.install or args.recommended or yes("Review individual components for installation?"):
        install(m, names)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, EOFError, KeyboardInterrupt) as exc:
        sys.exit(f"Stopped. {exc}\nReview docs/recovery.md if setup was interrupted.")
