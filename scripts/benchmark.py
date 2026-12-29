"""Compare one trusted workload in two isolated checkouts. No merge authority."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import time


def summary(samples):
    if len(samples) < 3 or not all(math.isfinite(x) and x > 0 for x in samples):
        raise ValueError("Need three or more positive, finite times")
    return {"median_s": median(samples), "range_s": [min(samples), max(samples)], "samples_s": samples}


def compare(before, after, frequency, risk):
    if len(before) != len(after) or not math.isfinite(frequency) or frequency <= 0:
        raise ValueError("Unmatched trials or invalid frequency")
    a, b = summary(before), summary(after)
    saved = a["median_s"] - b["median_s"]
    outcome = "inconclusive"
    if max(after) < min(before):
        outcome = "faster"
    if min(after) > max(before):
        outcome = "slower"
    return dict(before=a, after=b, outcome=outcome, saved_s=saved,
                percent_saved=100 * saved / a["median_s"], risk=risk,
                uses_per_day=frequency, estimated_s_per_day=saved * frequency)


def rank(records):
    return sorted(records, key=lambda r: (r["outcome"] != "faster",
                                          ["low", "medium", "high"].index(r["risk"]),
                                          -r["estimated_s_per_day"]))


def revision(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Benchmark requires clean working trees")
    return git("rev-parse", "HEAD")


def measure(roots, job, count):
    samples = [[], []]

    def invoke(i, command):
        if not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command):
            raise ValueError("Commands must be argument lists")
        subprocess.run(command, cwd=roots[i], check=True, timeout=job.get("timeout_s", 600),
                       stdout=subprocess.DEVNULL)

    for trial in range(count):
        for i in (trial % 2, 1 - trial % 2):
            if job.get("prepare"):
                invoke(i, job["prepare"])
            start = time.perf_counter()
            invoke(i, job["command"])
            samples[i].append(time.perf_counter() - start)
    return compare(*samples, job["uses_per_day"], job["risk"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("workloads", type=Path)
    p.add_argument("--trials", type=int, default=5)
    a = p.parse_args()
    roots = [a.base.resolve(), a.candidate.resolve()]
    if roots[0] == roots[1] or a.trials < 3:
        p.error("Use separate checkouts and at least three trials")
    commits = list(map(revision, roots))
    jobs = json.loads(a.workloads.read_text())
    results, skipped = [], []
    for job in jobs:
        if not job.get("command"):
            skipped.append(job["name"])
            continue
        results.append(dict(name=job["name"], **measure(roots, job, a.trials)))
    if commits != list(map(revision, roots)):
        p.error("Revision changed during measurement")
    print(json.dumps(dict(commits=commits, results=rank(results), unavailable=skipped), indent=2))


if __name__ == "__main__":
    main()
