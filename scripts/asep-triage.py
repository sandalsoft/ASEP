#!/usr/bin/env python3
"""
ASEP Stage 8 Automated Continuous Telemetry Triage Runner.

Zero-dependency daemon / cron / CI harness that watches OpenTelemetry / JSONL
runtime logs after user confirmation at the end of Stage 7:
1. Tails new telemetry records using a persistent byte-offset cursor (.asep/triage_cursor.json).
2. Detects latency ceiling breaches, runtime errors, eval score drops, and CVE alerts.
3. Automatically harvests PII-scrubbed shadow eval fixtures into evals/candidates/.
4. Invokes configured LLM CLI with `telemetry-triager` + `constraint-auditor` and enforces
   the 3-Tier Blast-Radius Ceiling via `scripts/asep-gate.sh verify` and immutable Stage 1-3 checks.
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
GATE_SCRIPT = SCRIPT_DIR / "asep-gate.sh"

SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|secret|token|api_key|apikey|authorization|cookie|email|phone|ssn|raw_audio|image_bytes)",
    re.IGNORECASE,
)

GITHUB_WORKFLOW_TEMPLATE = """name: ASEP Stage 8 Autonomous Triage
on:
  schedule:
    - cron: "*/30 * * * *"
  workflow_dispatch:

jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run ASEP Stage 8 Triage Pass
        run: python3 scripts/asep-triage.py --once --project .
"""


def scrub_pii(obj):
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if SENSITIVE_KEY_PATTERN.search(str(k)):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = scrub_pii(v)
        return cleaned
    if isinstance(obj, list):
        return [scrub_pii(item) for item in obj]
    return obj


def detect_sink_from_telemetry_spec(project: Path) -> str:
    spec = project / "specs" / "04_telemetry_schema.yaml"
    if spec.exists():
        text = spec.read_text(encoding="utf-8")
        m = re.search(r"(?:sink_path|log_path|output_path|file):\s*['\"]?([^\s'\"]+)", text)
        if m:
            return m.group(1)
    return "logs/otel-traces.jsonl"


def snapshot_immutable_specs(project: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    specs_dir = project / "specs"
    if not specs_dir.exists():
        return digests
    for pattern in ("01_*", "02_*", "03_business_logic/*"):
        for fpath in sorted(specs_dir.glob(pattern)):
            if fpath.is_file():
                digests[fpath.relative_to(project).as_posix()] = hashlib.sha256(
                    fpath.read_bytes()
                ).hexdigest()
    return digests


def init_triage(args: argparse.Namespace) -> int:
    project = Path(args.project).resolve()
    asep_dir = project / ".asep"
    asep_dir.mkdir(parents=True, exist_ok=True)
    (project / "evals" / "candidates").mkdir(parents=True, exist_ok=True)
    (project / "specs" / "insights").mkdir(parents=True, exist_ok=True)

    sink = args.telemetry_path or detect_sink_from_telemetry_spec(project)
    config = {
        "telemetry_path": sink,
        "interval_seconds": args.interval,
        "latency_ceiling_ms": args.latency_ceiling_ms,
        "min_eval_score": args.min_eval_score,
        "vendor_a_cmd": args.vendor_a_cmd,
        "vendor_b_cmd": args.vendor_b_cmd,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    config_path = asep_dir / "triage_config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")

    cursor_path = asep_dir / "triage_cursor.json"
    if not cursor_path.exists():
        cursor_path.write_text(json.dumps({"byte_offset": 0, "processed_anomalies": 0}, indent=2) + "\n", encoding="utf-8")

    if args.github_action:
        wf_dir = project / ".github" / "workflows"
        wf_dir.mkdir(parents=True, exist_ok=True)
        wf_path = wf_dir / "asep-stage8-triage.yml"
        wf_path.write_text(GITHUB_WORKFLOW_TEMPLATE, encoding="utf-8")
        print(f"[INIT] Created GitHub Actions schedule at {wf_path.relative_to(project)}")

    print(f"[INIT] Stage 8 triage configured at {config_path.relative_to(project)} (watching '{sink}').")
    return 0


def classify_anomaly(record: dict, config: dict) -> list[str]:
    reasons = []
    status = str(record.get("status", "")).lower()
    level = str(record.get("level", "")).lower()
    if status in ("error", "failed", "exception") or level in ("error", "critical", "fatal"):
        reasons.append(f"error_status:{status or level}")

    latency = record.get("latency_ms") or record.get("duration_ms")
    if isinstance(latency, (int, float)) and latency > config.get("latency_ceiling_ms", 2000):
        reasons.append(f"latency_breach:{latency}ms>{config.get('latency_ceiling_ms', 2000)}ms")

    eval_score = record.get("eval_score")
    if isinstance(eval_score, (int, float)) and eval_score < config.get("min_eval_score", 0.85):
        reasons.append(f"eval_regression:{eval_score}<{config.get('min_eval_score', 0.85)}")

    if record.get("cve_id") or record.get("type") == "cve_alert":
        reasons.append(f"cve_alert:{record.get('cve_id', 'unknown')}")

    return reasons


def run_once(project: Path) -> int:
    asep_dir = project / ".asep"
    config_path = asep_dir / "triage_config.json"
    if not config_path.exists():
        print("[FAIL] Missing .asep/triage_config.json. Run with --init first.", file=sys.stderr)
        return 1

    config = json.loads(config_path.read_text(encoding="utf-8"))
    cursor_path = asep_dir / "triage_cursor.json"
    cursor = json.loads(cursor_path.read_text(encoding="utf-8")) if cursor_path.exists() else {"byte_offset": 0, "processed_anomalies": 0}

    sink_path = project / config["telemetry_path"]
    if not sink_path.exists():
        print(f"[IDLE] Telemetry sink '{config['telemetry_path']}' has no records yet.")
        return 0

    file_size = sink_path.stat().st_size
    offset = cursor.get("byte_offset", 0)
    if file_size < offset:
        offset = 0  # Log rotated

    anomalies = []
    with sink_path.open("rb") as f:
        f.seek(offset)
        raw_chunk = f.read()
        new_offset = f.tell()

    for raw_line in raw_chunk.decode("utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        reasons = classify_anomaly(rec, config)
        if reasons:
            anomalies.append({"reasons": reasons, "record": scrub_pii(rec)})

    cursor["byte_offset"] = new_offset
    cursor["last_checked_at"] = datetime.now(timezone.utc).isoformat()

    if not anomalies:
        cursor_path.write_text(json.dumps(cursor, indent=2) + "\n", encoding="utf-8")
        print("[OK] Triage pass complete: 0 anomalies in new telemetry.")
        return 0

    # 1. Harvest PII-scrubbed shadow eval candidates into evals/candidates/
    candidates_dir = project / "evals" / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    candidates_file = candidates_dir / "shadow_candidates.jsonl"
    now_iso = datetime.now(timezone.utc).isoformat()
    with candidates_file.open("a", encoding="utf-8") as cf:
        for item in anomalies:
            candidate = {
                "harvested_at": now_iso,
                "anomaly_reasons": item["reasons"],
                "sanitized_trace": item["record"],
            }
            cf.write(json.dumps(candidate) + "\n")

    batch_path = asep_dir / "pending_triage_batch.json"
    batch_path.write_text(json.dumps({"generated_at": now_iso, "anomalies": anomalies}, indent=2) + "\n", encoding="utf-8")

    cursor["processed_anomalies"] = cursor.get("processed_anomalies", 0) + len(anomalies)
    cursor_path.write_text(json.dumps(cursor, indent=2) + "\n", encoding="utf-8")
    print(f"[TRIAGE] Detected {len(anomalies)} anomaly(ies); harvested shadow fixtures to evals/candidates/shadow_candidates.jsonl.")

    # 2. Dispatch Vendor A triage agent if configured, guarded by blast-radius checks
    vendor_cmd = (config.get("vendor_a_cmd") or "").strip()
    if vendor_cmd:
        before_specs = snapshot_immutable_specs(project)
        prompt = (
            "Use telemetry-triager and constraint-auditor to process .asep/pending_triage_batch.json "
            "against specs/01_constraints.yaml. Enforce the 3-Tier Blast-Radius Policy: "
            "Tier 1 may modify src/* only and must pass locked tests; Tier 2 writes a proposal to "
            ".asep/tier2_pr_proposal.md without touching locked contracts; Tier 3 writes a read-only "
            "Product Insight Brief to specs/insights/ without modifying specs/01* through specs/03*."
        )
        cmd = shlex.split(vendor_cmd) + [prompt]
        rc = subprocess.call(cmd, cwd=str(project))
        after_specs = snapshot_immutable_specs(project)
        if before_specs != after_specs:
            print("[BLAST_RADIUS_VIOLATION] Immutable Stages 1-3 specs were modified during Stage 8!", file=sys.stderr)
            return 1
        if (project / ".asep" / "lock.json").exists():
            verify_rc = subprocess.call([str(GATE_SCRIPT), "verify", "--project", str(project)])
            if verify_rc != 0:
                print("[BLAST_RADIUS_VIOLATION] Locked contracts/tests/evals were modified during Stage 8!", file=sys.stderr)
                return 1
        return rc

    return 0


def watch_loop(args: argparse.Namespace) -> int:
    project = Path(args.project).resolve()
    asep_dir = project / ".asep"
    config_path = asep_dir / "triage_config.json"
    if not config_path.exists():
        print("[FAIL] Missing .asep/triage_config.json. Run with --init first.", file=sys.stderr)
        return 1

    if args.daemon:
        log_path = asep_dir / "triage.log"
        pid_path = asep_dir / "triage.pid"
        with log_path.open("a", encoding="utf-8") as log_file:
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--watch", "--project", str(project)],
                stdout=log_file,
                stderr=log_file,
                start_new_session=True,
            )
        pid_path.write_text(f"{proc.pid}\n", encoding="utf-8")
        print(f"[DAEMON] Stage 8 continuous triage started (PID {proc.pid}, log: .asep/triage.log).")
        return 0

    config = json.loads(config_path.read_text(encoding="utf-8"))
    interval = max(5, int(config.get("interval_seconds", 300)))
    print(f"[WATCH] Watching '{config['telemetry_path']}' every {interval}s...")
    try:
        while True:
            run_once(project)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[STOP] Triage watcher stopped.")
        return 0


def stop_daemon(project: Path) -> int:
    pid_path = project / ".asep" / "triage.pid"
    if not pid_path.exists():
        print("[INFO] No running Stage 8 triage daemon PID file found.")
        return 0
    pid = int(pid_path.read_text(encoding="utf-8").strip())
    try:
        os.kill(pid, signal.SIGTERM)
        print(f"[STOPPED] Sent SIGTERM to Stage 8 triage daemon (PID {pid}).")
    except ProcessLookupError:
        print(f"[INFO] Process {pid} already exited.")
    pid_path.unlink(missing_ok=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ASEP Stage 8 Automated Continuous Telemetry Triage Runner")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", action="store_true", help="Initialize Stage 8 triage config in target project")
    mode.add_argument("--once", action="store_true", help="Run a single incremental triage pass")
    mode.add_argument("--watch", action="store_true", help="Continuously watch telemetry sink on an interval")
    mode.add_argument("--stop", action="store_true", help="Stop background Stage 8 daemon")

    parser.add_argument("--project", default=".", help="Target project root directory")
    parser.add_argument("--telemetry-path", default="", help="Path to JSONL telemetry/log sink relative to project")
    parser.add_argument("--interval", type=int, default=300, help="Polling interval in seconds for --watch")
    parser.add_argument("--latency-ceiling-ms", type=int, default=2000, help="Latency breach ceiling in ms")
    parser.add_argument("--min-eval-score", type=float, default=0.85, help="Minimum acceptable live/shadow eval score")
    parser.add_argument("--vendor-a-cmd", default="", help="Optional CLI command prefix for Vendor A triage (e.g., 'claude -p')")
    parser.add_argument("--vendor-b-cmd", default="", help="Optional CLI command prefix for Vendor B regression updates")
    parser.add_argument("--github-action", action="store_true", help="Also emit .github/workflows/asep-stage8-triage.yml")
    parser.add_argument("--daemon", action="store_true", help="Detach --watch into background daemon")

    args = parser.parse_args()
    project = Path(args.project).resolve()

    if args.init:
        return init_triage(args)
    if args.once:
        return run_once(project)
    if args.watch:
        return watch_loop(args)
    if args.stop:
        return stop_daemon(project)
    return 1


if __name__ == "__main__":
    sys.exit(main())
