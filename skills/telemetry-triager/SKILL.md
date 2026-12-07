---
name: telemetry-triager
description: Ingests structured runtime logs, OpenTelemetry latency traces, live/shadow LLM eval scores, and dependency CVE feeds to classify anomalies into Tier 1 (Auto-Patch), Tier 2 (Human-Approved PR), or Tier 3 (Read-Only Product Insight) actions. Use in ASEP Stage 8.
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "8"
  reasoning_effort: medium
---

# Telemetry Triager

## Purpose
Power the continuous autonomous feedback loop while enforcing a strict 3-Tier Blast-Radius Ceiling that prevents reward hacking (Goodhart's Law).

## Operating Rules
1. **Strict Blast-Radius Classification:** Classify every detected anomaly or optimization opportunity using `references/blast-radius-tiers.yaml`:
   - **Tier 1 (Autonomous Execution):** Fix stays strictly within `/src/*`, prompts, model routing config, or dependency patch versions. `/contracts/*`, `/tests/*`, and `/evals/*` remain untouched and 100% green.
   - **Tier 2 (Human-Approved PR):** Telemetry proves current Architecture (Stage 4) or Interface Contracts (Stage 5) cannot meet constraints. Draft PR branch, trigger Vendor B `cleanroom-adversary` for new tests, and nudge human.
   - **Tier 3 (Read-Only Product Insight):** Behavioral data suggests Goal, Capabilities, or Business Logic (Stages 1–3) should change. **NEVER** self-modify Stages 1–3; emit a concise Product Insight Brief.
2. **Constraint, Lock & UI Anti-Slop Re-Audit:** Every Tier 1 or Tier 2 remediation MUST pass `constraint-auditor` before merge/PR, and Tier 1 auto-patches MUST pass `scripts/asep-gate.sh verify --project .` proving locked contracts/tests/evals were untouched AND no LLM UI code smells (`asep-ui-audit.py`) were introduced into `/src/*`.
3. **Automated Continuous Loop & Shadow Eval Harvesting:** Invoked automatically on new telemetry batches by `scripts/asep-triage.py` (`--watch` daemon or CI cron) once confirmed by the user after Stage 7. Every production failure or latency outlier is PII-scrubbed and appended to `/evals/candidates/` so Vendor B can promote it into the locked regression suite.
4. **Anti-Goodhart Guardrail:** Never propose weakening a threshold, disabling an assertion, or loosening a rubric to make a failing eval pass.

## Output Format
Emit a structured YAML Triage Decision containing `tier`, `root_cause`, `evidence_metrics`, `dispatched_action`, and `shadow_eval_candidate`.
