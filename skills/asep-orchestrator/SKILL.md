---
name: asep-orchestrator
description: End-to-end Autonomous Software Engineering Protocol (ASEP) orchestrator. Automatically sequences Stages 1-8 from a simple plain-English app idea—driving multi-round Socratic interviews, EARS specs, constraint audits, contract synthesis, automated SHA-256/chmod write-locking, blinded cross-vendor testing, parallel DAG implementation, defect-ticket recovery, and continuous Stage 8 telemetry triage without requiring the user to name individual skills or pick a tech stack upfront.
license: MIT
metadata:
  framework: ASEP
  version: "1.1.0"
  stages: "1,2,3,4,5,6A,6B,7,8"
  reasoning_effort: high
  role: orchestrator
---

# ASEP Master Orchestrator

## Purpose
Turn any raw software request—even a single sentence like *"Build me an app that splits dinner receipts"*—into a verified, clean-room tested, continuously monitored software system without requiring the user to invoke individual ASEP skills, choose a tech stack upfront, or manually lock directories.

## Trigger & Activation
Activate automatically whenever a user asks to build, design, or evolve an application or feature in an ASEP-enabled workspace, even if no skill names or stack preferences are mentioned.

## End-to-End Stage Sequencing

### Phase A: Interactive Specification & Architecture Lock (Stages 1–4)
1. **Stage 1 — Goal, Journey & Guardrails:**
   - Load `socratic-interviewer` and `ears-compiler`.
   - Keep most questions fast using `[DEFAULTABLE]` multiple-choice/defaults, use `[GUIDED_EXPANSION]` (proposed options + nudge to elaborate) for nuanced product/domain choices, and reserve full free-form `[OPEN_ENDED]` questions sparingly (1–2 max when the initial prompt is ultra-brief).
   - Do **NOT** require the user to pick a tech stack; if unspecified, record `mandated_stack: deferred_to_stage_4` in `/specs/01_constraints.yaml`.
   - Write `/specs/01_goal.yaml` and `/specs/01_constraints.yaml` upon user `APPROVE`.
2. **Stage 2 — Domain Vocabulary, Data Lifecycle & Capabilities:**
   - Decompose into logical capabilities, Ubiquitous Language nouns, persistence/lifecycle rules, and external touchpoints via `socratic-interviewer` + `ears-compiler`.
   - Run `constraint-auditor` against `/specs/01_constraints.yaml`. Write `/specs/02_glossary.yaml` and `/specs/02_capabilities.yaml`.
3. **Stage 3 — Per-Capability Business Logic (EARS):**
   - Iterate **capability-by-capability** over `/specs/02_capabilities.yaml` using `socratic-interviewer` + `ears-compiler`.
   - Ensure every capability has its own `/specs/03_business_logic/<capability>.ears.md` covering core domain invariants, human-in-the-loop review states, bounds, conflict resolution, and failure fallbacks.
4. **Stage 4 — Architecture Synthesis & Mandatory Interrogation Gate:**
   - Synthesize stack (selecting and justifying the optimal stack if deferred in Stage 1), process topology, UI/API state boundaries, and OpenTelemetry/structured logging schemas (`/specs/04_architecture.md`, `/specs/04_telemetry_schema.yaml`).
   - Run `constraint-auditor` and present the `STOP & INTERROGATE` gate. Wait for explicit user `APPROVE`.

### Phase B: Automated Contract Synthesis & Write-Lock (Stage 5)
1. Invoke `contract-synthesizer` (`effort: medium-high`) to generate zero-implementation contracts in `/contracts/*` (static types/protocols or dynamic gradual type stubs/runtime schemas).
2. Run standalone compiler, type-checker, or schema verification (`exit 0` required).
3. **Automated Lock:** Immediately execute:
   ```bash
   <asep_root>/scripts/asep-gate.sh lock-contracts --project .
   ```
   This records SHA-256 hashes in `.asep/lock.json`, applies `chmod -R a-w contracts/`, and installs the git `pre-commit` tamper guard.

### Phase C: Blinded Cross-Vendor Split & Verification Lock (Stages 6A & 6B)
Run concurrently with strict context isolation (see `references/orchestration-protocol.md`):
1. **Stage 6A (Vendor B — Clean-Room Tests & Evals):**
   - Dispatch Vendor B CLI (e.g., `codex exec` or `gemini -p`)—or, if only one CLI is configured, ask the user for Vendor B command/confirmation—supplying **ONLY** `/specs/01*`, `/specs/02*`, `/specs/03*`, and `/contracts/*` using `cleanroom-adversary`.
   - Verify tests/evals compile or type/schema-check against `/contracts/*`, then **automatically lock**:
     ```bash
     <asep_root>/scripts/asep-gate.sh lock-verification --project .
     ```
2. **Stage 6B (Vendor A — Parallel DAG Plan):**
   - Invoke `dag-planner` (`effort: high`) reading **ONLY** `/specs/*` and `/contracts/*` (blinded to `/tests/*` and `/evals/*`) to emit `/specs/06_plan_dag.yaml`.

### Phase D: Autonomous Implementation & Tamper-Proof Gate (Stage 7)
1. Execute tracks in `/specs/06_plan_dag.yaml` into `/src/*` using parallel workers (`effort: medium`) until all locked tests and evals pass 100%.
2. Run mechanical clean-room verification before declaring completion:
   ```bash
   <asep_root>/scripts/asep-gate.sh verify --project .
   ```
   Stage 7 **MUST FAIL** if `.asep/lock.json` reports any modified, deleted, or injected file under `contracts/`, `tests/`, or `evals/`.

### Automated Circuit-Breaker Recovery (`UPSTREAM_DEFECT_TICKET`)
If Stage 6B or Stage 7 emits an `UPSTREAM_DEFECT_TICKET`:
1. Halt affected coding tracks immediately (never guess requirements).
2. Invoke `socratic-interviewer` to ask the user **only** the targeted missing/conflicting question cited in the ticket.
3. Run `<asep_root>/scripts/asep-gate.sh unlock --project . --reason "<ticket_id>"`, update the upstream spec (`/specs/01*–04*`), regenerate affected `/contracts/*` and Vendor B `/tests/*` deltas, re-lock via `asep-gate.sh`, and resume Stage 7.

### Phase E: Automatic Stage 8 Continuous Triage Setup
Once Stage 7 passes `asep-gate.sh verify`:
1. Present a one-line confirmation showing the telemetry/log sink path from `/specs/04_telemetry_schema.yaml` (e.g., `./logs/otel-traces.jsonl`).
2. Upon user confirmation, initialize and start the continuous triage harness:
   ```bash
   python3 <asep_root>/scripts/asep-triage.py --init --project . --telemetry-path <sink_path>
   python3 <asep_root>/scripts/asep-triage.py --watch --project . --daemon
   ```
   From that point onward, runtime anomalies, latency regressions, and CVE feeds are triaged automatically under the 3-Tier Blast-Radius Ceiling (`telemetry-triager` + `constraint-auditor`).
