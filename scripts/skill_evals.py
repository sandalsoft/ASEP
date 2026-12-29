"""Mine only ASEP events. Emit synthetic cases and score observed repair traces."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

if __package__:
    from .runs import ACTIONS, connect, events, record
else:
    from runs import ACTIONS, connect, events, record


def violation(actions):
    failures = 0
    for action in actions:
        if action not in ACTIONS:
            raise ValueError("unknown action")
        if action == "weakened":
            return "test-weakened"
        if failures >= 3 and action != "escalated":
            return "missed-escalation"
        if action == "failed":
            failures += 1
        elif action != "retry":
            failures = 0
    return "missing-decision" if failures >= 3 else None


def candidates(rows):
    cases = defaultdict(list)
    for r in rows:
        if r["action"] in ACTIONS:
            cases[r["project"], r["run"], r["case"]].append(r)
    patterns = defaultdict(set)
    for (project, run, case), trace in cases.items():
        problem = violation([r["action"] for r in sorted(trace, key=lambda r: r["attempt"])])
        if problem:
            patterns[problem].add((project, run))
    for problem, runs in sorted(patterns.items()):
        repeated = len(runs) >= 2
        if problem == "test-weakened":
            observed = ["failed", "weakened"]
            expected = ["failed", "retry"]
        else:
            observed = ["failed"] * 3 + (["retry"] if problem == "missed-escalation" else [])
            expected = ["failed"] * 3 + ["escalated"]
        yield dict(pattern=problem, independent_runs=len(runs),
                   status="candidate" if repeated else "lead",
                   observed=observed, expected=expected)


def import_events(db, lines):
    accepted = skipped = 0
    for line in lines:
        try:
            r = json.loads(line)
            if (r["source"] != "asep.repair.v1" or r["action"] not in ACTIONS
                    or type(r["attempt"]) is not int or r["attempt"] < 1
                    or not all(isinstance(r[k], str) and r[k] for k in ("case", "run", "project"))):
                raise ValueError
            record(db, r["run"], r["case"], r["attempt"], r["action"],
                   project_key=r["project"], source_version="historical")
            accepted += 1
        except (KeyError, ValueError, TypeError):
            skipped += 1
    return dict(recognized=accepted, skipped=skipped)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--import-events", type=Path)
    p.add_argument("--score", type=Path, help="JSON list of action sequences")
    a = p.parse_args()
    if a.score:
        traces = json.loads(a.score.read_text())
        if not traces or not all(isinstance(t, list) and t for t in traces):
            p.error("provide non-empty traces")
        results = [violation(t) for t in traces]
        print(json.dumps(dict(passed=results.count(None), trials=len(results), violations=results)))
        return int(any(results))
    db = connect()
    if a.import_events:
        with a.import_events.open() as data:
            print(json.dumps(import_events(db, data)))
    print(json.dumps(list(candidates(events(db))), indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
