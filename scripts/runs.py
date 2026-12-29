"""Local ASEP run journal. Store typed events, never tool arguments or output."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import statistics
import subprocess
import sys
import time
import uuid

TOOLS = ("build", "test", "lint", "install", "agent", "network", "other")
ACTIONS = ("failed", "passed", "escalated", "weakened", "retry")


def token(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:24]


def connect():
    state = Path.home() / ".asep-state"
    state.mkdir(mode=0o700, exist_ok=True)
    db = sqlite3.connect(state / "runs.db", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, event TEXT NOT NULL)")
    return db


def record(db, run, case, attempt, action, *, project_key=None, source_version=None, **metrics):
    root = Path(__file__).resolve().parents[1]
    skill = (root / "skills/asep-orchestrator/SKILL.md").read_text()
    version = re.search(r'(?m)^  version: "([^"]+)"', skill)[1]
    event = dict(project=token(project_key or Path.cwd()), run=token(run), case=token(case),
                 attempt=attempt, action=action, version=source_version or version, at=time.time(), **metrics)
    key = token((event["project"], event["run"], event["case"], attempt, action))
    with db:
        db.execute("INSERT OR IGNORE INTO events VALUES (?,?)", (key, json.dumps(event)))


def events(db):
    return [json.loads(row[0]) for row in db.execute("SELECT event FROM events ORDER BY rowid")]


def measure(cmd):
    start = time.time()
    before = time.monotonic()
    proc = subprocess.Popen(cmd)
    _, status, usage = os.wait4(proc.pid, 0)
    proc.returncode = os.waitstatus_to_exitcode(status)
    elapsed = time.monotonic() - before
    rss = usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    return proc.returncode, dict(start=start, seconds=elapsed, peak_bytes=rss or None)


def union(intervals):
    end = total = 0
    for start, stop in sorted(intervals):
        total += max(0, stop - max(start, end))
        end = max(stop, end)
    return total


def report(rows):
    waits = collections.defaultdict(list)
    workers = collections.defaultdict(list)
    peaks = collections.defaultdict(list)
    for row in rows:
        if "seconds" not in row:
            continue
        tool = row["tool"]
        peaks[tool].append(row["peak_bytes"])
        if row["waiting"]:
            waits[tool].append(row["seconds"])
            workers[row["worker"]].append((row["start"], row["start"] + row["seconds"]))
    by_tool = [dict(tool=t, calls=len(values), blocked_calls=len(waits[t]),
                    total_s=sum(waits[t]), median_s=statistics.median(waits[t]) if waits[t] else None,
                    peak_child_bytes=max(filter(None, values), default=None))
               for t, values in peaks.items()]
    return dict(agent_wait_s=sum(map(union, workers.values())),
                elapsed_wait_s=union(i for v in workers.values() for i in v),
                tools=sorted(by_tool, key=lambda x: -x["total_s"]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True, dest="mode")
    sub.add_parser("start")
    sub.add_parser("report").add_argument("run", nargs="?")
    action = sub.add_parser("repair")
    action.add_argument("run")
    action.add_argument("case")
    action.add_argument("attempt", type=int)
    action.add_argument("action", choices=ACTIONS)
    tool = sub.add_parser("tool")
    tool.add_argument("--background", action="store_true")
    tool.add_argument("run")
    tool.add_argument("worker")
    tool.add_argument("category", choices=TOOLS)
    tool.add_argument("command", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.mode == "start":
        print(uuid.uuid4().hex)
        return
    db = connect()
    if a.mode == "report":
        print(json.dumps(report([r for r in events(db) if not a.run or r["run"] == token(a.run)]), indent=2))
    elif a.mode == "repair":
        record(db, a.run, a.case, a.attempt, a.action)
    else:
        if not a.command:
            p.error("missing tool command")
        code, metrics = measure(a.command)
        record(db, a.run, uuid.uuid4().hex, 0, "tool", worker=token((a.run, a.worker)),
               tool=a.category, waiting=not a.background, code=code, **metrics)
        sys.exit(code if code >= 0 else 128 - code)


if __name__ == "__main__":
    main()
