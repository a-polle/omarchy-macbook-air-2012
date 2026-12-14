"""User-only drop-ins. Keep personal bindings and themes in place."""
import json
from pathlib import Path

from hardware import GPU, number, read
from state import Conflict, digest, replace

REPO = Path(__file__).resolve().parent.parent
SHELL = ".config/omarchy/shell.json"
TOGGLES = ".local/state/omarchy/toggles/"
PLUGIN = ".config/omarchy/plugins/mba.status"
INTRO = TOGGLES + "background-intros-off"
OWE = ".config/systemd/user/owed.service.d/80-air2012.conf"
CHANGED = ("brightness", "effects")


def layout(data):
    try:
        obj = json.loads(data)
        sections = obj["bar"]["layout"]
        if not isinstance(sections["right"], list):
            raise ValueError()
        if not all(isinstance(entries, list) and all(isinstance(e, dict) for e in entries)
                   for entries in sections.values()):
            raise ValueError()
        return obj, sections
    except (KeyError, TypeError, ValueError) as exc:
        raise Conflict("Need Omarchy shell.json with a standard bar layout.") from exc


def encode(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode()


def add_widget(data):
    obj, sections = layout(data)
    if any(e.get("id") == "mba.status" for entries in sections.values() for e in entries):
        raise Conflict("Widget ID already in use")
    if "mba.status" in obj.get("disabledPlugins", []):
        raise Conflict("Widget disabled by user")
    sections["right"].insert(0, {"id": "mba.status"})
    return encode(obj)


def remove_widget(j):
    # Preserve subsequent unrelated edits rather than rolling the whole bar back.
    path = j.resolve(SHELL)
    row = j.data["files"][SHELL]
    if not path.exists():
        raise Conflict("Shell configuration was moved. Review the journal.")
    raw = path.read_bytes()
    if digest(raw) != row["after"]:
        obj, sections = layout(raw)
        for entries in sections.values():
            entries[:] = [item for item in entries if item.get("id") != "mba.status"]
        replace(path, encode(obj), row["mode"])
        del j.data["files"][SHELL]
        j.save()


def hypr_clean(m):
    try:
        errors = json.loads(m.query("hyprctl", "-j", "configerrors"))
        return isinstance(errors, list) and not any(errors)
    except ValueError:
        return False


def plan(m, name):
    """Return data, file mode and expected existing content for each target."""
    files = {}

    def add(path, data, mode=0o644, old=None):
        files[path] = (data, mode, old)

    if name == "graphics":
        if m.pci.get(GPU) != "i915":
            raise Conflict("Expected HD 4000 with i915")
        envdir = m.home / ".config/uwsm/env.d"
        if any("LIBVA_DRIVER_NAME" in read(p) for p in envdir.glob("*")):
            raise Conflict("Existing VA-API setting. Inspect with vainfo and keep your current driver if it works.")
        add(".config/uwsm/env.d/80-air2012-vaapi", b"export LIBVA_DRIVER_NAME=i965\n")
    elif name == "wallpaper":
        state = m.home / ".local/state/omarchy/current/background"
        kind = m.query("file", "-Lb", "--mime-type", str(state))
        if kind not in ("image/jpeg", "image/png", "image/webp", "image/avif"):
            raise Conflict("Choose a still image in the background switcher first. Your wallpaper was preserved.")
        if not (m.home / INTRO).exists():
            add(INTRO, b"")
        overrides = m.home / ".config/systemd/user/owed.service.d"
        if (m.root / "usr/lib/systemd/user/owed.service").exists() and not any(
                "owe pause" in read(p) for p in overrides.glob("*.conf")):
            add(OWE, (REPO / "configs/owe.conf").read_bytes())
    elif name == "brightness":
        if number(m.light / "max_brightness") != 15:
            raise Conflict("Expected a 16-level acpi_video0 panel")
        if any("XF86MonBrightness" in read(p) for p in (m.home / ".config/hypr").glob("*.lua")):
            raise Conflict("Custom brightness bindings already exist. Keep them or reconcile manually.")
        add(".local/bin/air2012-light", (REPO / "modules/brightness.sh").read_bytes(), 0o755)
        add(TOGGLES + "hypr/air2012-light.lua", (REPO / "configs/brightness.lua").read_bytes())
    elif name == "dark":
        add(".config/omarchy/air2012-allow-dark", b"")
    elif name == "effects":
        toggle = "hypr/no-animations.lua"
        if not (m.home / (TOGGLES + toggle)).exists():
            source = m.root / "usr/share/omarchy/default/hypr/toggles/no-animations.lua"
            if not source.is_file():
                raise Conflict("Missing Omarchy effects toggle")
            add(TOGGLES + toggle, source.read_bytes())
    elif name == "widget":
        directory = REPO / "plugins/mba.status"
        if (m.home / PLUGIN).exists() and any((m.home / PLUGIN).rglob("*.*")):
            raise Conflict("Existing mba.status plugin")
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.name != "manifest.json":
                add(PLUGIN + "/" + path.relative_to(directory).as_posix(), path.read_bytes(),
                    0o755 if path.name == "sample.sh" else 0o644)
        add(PLUGIN + "/manifest.json", (directory / "manifest.json").read_bytes())
        base = m.home / SHELL
        if not base.is_file():
            raise Conflict("Log into Omarchy once to initialize your shell configuration")
        data = base.read_bytes()
        add(SHELL, add_widget(data), old=data)
    if name in CHANGED:
        if 'require("default.hypr.toggles")' not in read(m.home / ".config/hypr/hyprland.lua"):
            raise Conflict("Missing Omarchy Lua toggle loader")
        if not hypr_clean(m):
            raise Conflict("Open a Hyprland terminal with a clean configuration first")
    for path, (data, _, old) in files.items():
        dest = m.home / path
        if dest.is_symlink() or (dest.exists() and dest.read_bytes() not in (old, data)):
            raise Conflict(f"Existing override: {path}")
    return files


def refresh(m, names, execute):
    if "wallpaper" in names:
        execute("systemctl", "--user", "daemon-reload")
    if any(n in names for n in CHANGED):
        execute("hyprctl", "reload")
        if not hypr_clean(m):
            raise Conflict("Hyprland reload reported errors. Check hyprctl configerrors.")


def install(j, m, name, files, execute):
    if name == "widget":
        execute("omarchy", "plugin", "validate", str(REPO / "plugins/mba.status"))
    previous = set(j.data["files"])
    try:
        for path, row in files.items():
            j.put(path, *row)
        refresh(m, [name], execute)
        j.mark(name)
    except BaseException:
        j.undo_files([k for k in j.data["files"] if k not in previous])
        refresh(m, [name], execute)
        raise
