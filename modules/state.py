"""Small, scope-local undo journal. A transaction never takes ownership of an existing drop-in."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile


class Conflict(RuntimeError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


class Journal:
    def __init__(self, root, folder):
        self.root = root
        self.folder = root / folder
        self.path = self.folder / "state.json"
        self.data = {}
        self.lock = None

    def __enter__(self):
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.folder.is_symlink() or self.folder.stat().st_uid != os.geteuid():
            raise Conflict("Invalid state directory")
        self.folder.chmod(0o700)
        self.lock = (self.folder / "lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.path.exists():
                self.data = json.loads(self.path.read_bytes())
            else:
                self.data = {"files": {}, "modules": [], "services": {}, "packages": []}
        except BaseException:
            self.lock.close()
            raise
        return self

    def __exit__(self, *_):
        self.lock.close()

    def save(self):
        replace(self.path, (json.dumps(self.data, indent=2) + "\n").encode(), 0o600)

    def resolve(self, name):
        path = self.root / name
        if not path.is_relative_to(self.root) or ".." in Path(name).parts or path.is_symlink():
            raise Conflict(f"Unexpected path or symlink: {name}")
        if not path.resolve().is_relative_to(self.root.resolve()):
            raise Conflict(f"Path leaves installation scope: {name}")
        return path

    def put(self, name, data, mode=0o644, original=None):
        path = self.resolve(name)
        record = self.data["files"].get(name)
        exists = path.exists()
        old = path.read_bytes() if exists else None
        if record:
            if old != data or record["after"] != digest(data):
                raise Conflict(f"Managed file changed: {name}. Review before reinstalling.")
            return
        if exists and old == data:
            return
        if old != original:
            raise Conflict(f"Existing or changed file: {name}. No overwrite.")
        if exists:
            mode = stat.S_IMODE(path.stat().st_mode)
        self.data["files"][name] = {
            "before": base64.b64encode(old).decode() if exists else None,
            "after": digest(data), "mode": mode,
        }
        self.save()
        replace(path, data, mode)

    def drift(self):
        conflicts = []
        for name, row in self.data["files"].items():
            path = self.resolve(name)
            if path.exists() and digest(path.read_bytes()) != row["after"]:
                conflicts.append(name)
        return conflicts

    def undo_files(self, names=None):
        records = self.data["files"]
        items = list(records) if names is None else list(names)
        for name in reversed(items):
            path = self.resolve(name)
            row = records[name]
            original = base64.b64decode(row["before"]) if row["before"] is not None else None
            current = path.read_bytes() if path.exists() else None
            if current != original:
                if current is not None and digest(current) != row["after"]:
                    raise Conflict(f"Changed since installation, keeping {name}")
                if original is not None:
                    replace(path, original, row["mode"])
                else:
                    path.unlink(missing_ok=True)
            del records[name]
            self.save()

    def mark(self, module):
        self.data["modules"].append(module)
        self.save()
