"""Lead-only, single top-level Python test removal in an isolated maintenance checkout."""
import argparse
import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time

GATE = Path(__file__).resolve().with_name("asep-gate.sh")
LOCK = Path(".asep/lock.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify():
    subprocess.run([str(GATE), "verify"], check=True, env=dict(os.environ, ASEP_VERIFY_TRANSACTION="1"))


def selection(path, case):
    require(path.parts and path.parts[0] == "tests" and ".." not in path.parts
            and path.suffix == ".py" and path.absolute() == path.resolve()
            and path.stat().st_nlink == 1, "Unsafe or unsupported test path")
    data = path.read_bytes()
    root = ast.parse(data.decode("utf-8"))
    matches = [f for f in root.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
               and f.name == case and f.name.startswith("test_")]
    require(len(matches) == 1 and not matches[0].decorator_list, "Ambiguous or decorated test")
    node = matches[0]
    lines = data.splitlines(keepends=True)
    replacement = b"".join(lines[:node.lineno - 1] + lines[node.end_lineno:])
    root.body.remove(node)
    require(ast.dump(root) == ast.dump(ast.parse(replacement.decode("utf-8"))), "Unrelated edit")
    return data, replacement


def prepare(path, case):
    verify()
    original = LOCK.read_bytes()
    manifest = json.loads(original)
    before, after = selection(path, case)
    require(manifest["files"].get(str(path)) == digest(before), "Not a locked test")
    if manifest.get("mode") == "preserve":
        require(stat.S_IMODE(path.stat().st_mode) == manifest["modes"].get(str(path)),
                "Test permissions differ from the recorded mode")
    else:
        require(not path.stat().st_mode & 0o222, "Expected read-only test")
    manifest["files"][str(path)] = digest(after)
    updated = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    fingerprint = digest(json.dumps([digest(original), str(path), case, digest(after)]).encode())
    return fingerprint, [(path, before, after), (LOCK, original, updated)]


def replace(path, data):
    mode = stat.S_IMODE(path.stat().st_mode)
    directory = path.parent
    permissions = stat.S_IMODE(directory.stat().st_mode)
    try:
        directory.chmod(permissions | stat.S_IWUSR)
        with tempfile.TemporaryDirectory(dir=directory) as temp:
            new = Path(temp) / "new"
            new.write_bytes(data)
            new.chmod(mode)
            os.replace(new, path)
    finally:
        directory.chmod(permissions)


def apply(path, case, approval, reason, suite):
    require(reason.strip() and suite, "Reason and full verification command required")
    require(LOCK.resolve() == LOCK.absolute(), "Unexpected lock location")
    with open(".asep/maintenance.log", "a") as log:
        fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fingerprint, changes = prepare(path, case)
        require(approval == fingerprint, "Stale or mismatched selection")

        def audit(state):
            print(json.dumps(dict(time=time.time(), selection=approval, path=str(path),
                                  case=case, reason=reason, state=state)), file=log, flush=True)

        # Retain originals on abrupt termination for manual recovery.
        backup = Path(".asep/maintenance-pending")
        backup.mkdir(mode=0o700)
        for index, (file, before, _) in enumerate(changes):
            (backup / str(index)).write_bytes(before)
        audit("begin")
        complete = False
        try:
            for file, before, after in changes:
                require(file.read_bytes() == before, "Concurrent change")
                replace(file, after)
            verify()
            subprocess.run(suite, check=True)
            require(LOCK.read_bytes() == changes[1][2], "Unexpected manifest change")
            verify()
        except BaseException:
            for file, before, after in reversed(changes):
                if file.read_bytes() == after:
                    replace(file, before)
            require(LOCK.read_bytes() == changes[1][1], "Unexpected lock, recovery required")
            verify()
            audit("restored")
            complete = True
            raise
        else:
            audit("verified")
            complete = True
        finally:
            if complete:
                for index in range(len(changes)):
                    (backup / str(index)).unlink()
                backup.rmdir()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("case")
    p.add_argument("--approve")
    p.add_argument("--reason", default="")
    p.add_argument("--suite", nargs=argparse.REMAINDER)
    args = p.parse_args()
    if args.approve:
        apply(args.path, args.case, args.approve, args.reason, args.suite)
    else:
        import difflib
        key, edits = prepare(args.path, args.case)
        print("".join(difflib.unified_diff(*(b.decode().splitlines(True) for b in edits[0][1:]))))
        print("Selection", key)
