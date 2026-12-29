"""Inspect user-level retention. Only explicit per-tool consent changes settings."""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path


def proposal(agent, config):
    if agent == "Claude":
        age = config.get("cleanupPeriodDays", 30)
        if type(age) is not int or age < 0:
            raise ValueError
        if age >= 184:
            return
        config["cleanupPeriodDays"] = 184
        return f"cleanupPeriodDays {age} -> 184"
    general = config.setdefault("general", {})
    policy = general.setdefault("sessionRetention", {})
    if policy.get("enabled") is False:
        return
    match = re.fullmatch(r"(\d+)([hdw])", policy.get("maxAge", "30d"))
    if not match:
        raise ValueError
    changes = []
    if int(match[1]) * dict(h=1, d=24, w=168)[match[2]] < 184 * 24:
        changes.append(f"general.sessionRetention.maxAge {match[0]} -> 184d")
        policy["maxAge"] = "184d"
    if "maxCount" in policy:
        changes.append("remove general.sessionRetention.maxCount cap")
        del policy["maxCount"]
    return ", ".join(changes)


def save(path, original, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".asep-") as scratch:
        tmp = Path(scratch) / "settings"
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        tmp.chmod(0o600)
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise ValueError
        backup = None
        if original is not None:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".retention-", delete=False) as out:
                out.write(original)
                backup = Path(out.name)
            print("Backup", backup)
        os.replace(tmp, path)
        try:
            if json.loads(path.read_bytes()) != data:
                raise ValueError
        except Exception:
            if backup:
                os.replace(backup, path)
            else:
                path.unlink()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ask", action="store_true")
    args = parser.parse_args()
    home = Path.home()
    print("Session retention • user defaults only. Project, managed and temporary sessions can differ.")
    for agent, cli, folder in [("Claude", "claude", ".claude"), ("Gemini", "gemini", ".gemini"),
                               ("Cursor", "cursor", ".cursor"), ("Antigravity", "agy", ".gemini/antigravity-cli"),
                               ("Codex", "codex", ".codex")]:
        root = home / folder
        if agent == "Claude" and os.getenv("CLAUDE_CONFIG_DIR"):
            root = Path(os.environ["CLAUDE_CONFIG_DIR"])
        path = root / "settings.json"
        detected = shutil.which(cli)
        if not detected and not root.exists():
            continue
        if agent not in ("Claude", "Gemini") or (agent == "Gemini" and not detected):
            print(agent, "six months unverifiable")
            continue
        try:
            raw = path.read_bytes() if path.exists() else None
            data = json.loads(raw) if raw is not None else {}
            diff = proposal(agent, data)
            print(agent, path, "Proposed change: " + diff if diff else "six months covered by user policy")
            if diff and args.ask and sys.stdout.isatty():
                with open("/dev/tty", "r", encoding="utf-8") as tty:
                    print("Affects all projects and may use more disk. Apply this change? [y/N] ", end="", flush=True)
                    if tty.readline().strip().lower() in ("yes", "y"):
                        save(path, raw, data)
        except (ValueError, TypeError, AttributeError, OSError):
            print(agent, "unverified setting or failed write. Review locally.")


if __name__ == "__main__":
    main()
