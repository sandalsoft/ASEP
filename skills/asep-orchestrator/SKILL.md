---
name: asep-orchestrator
description: End-to-end Autonomous Software Engineering Protocol (ASEP) orchestrator. Automatically sequences Stages 1-8 from a simple plain-English app idea—driving multi-round Socratic interviews, EARS specs, constraint audits, contract synthesis, automated SHA-256/chmod write-locking, blinded cross-vendor testing, parallel DAG implementation, defect-ticket recovery, and continuous Stage 8 telemetry triage without requiring the user to name individual skills or pick a tech stack upfront.
license: MIT
metadata:
  framework: ASEP
  version: "1.2.0"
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

### Phase A: Plain-English Intent Capture & Architecture Lock (Stages 1–4)
**Plain-Language & Human-Readable Checkpoints (CRITICAL):**
- **Ask about product intent with clear implications & choice impacts; derive the engineering silently:** Keep every user question clear, everyday, and jargon-free (no `p95`, `RAM reserves`, `Ubiquitous Language`, `confidence thresholds`, `process isolation`, `OpenTelemetry sinks`, or internal style tags), briefly explaining **why the question matters** (`Why this matters:`) and **the impact of each choice** (`Impact:`). Infer technical metrics, glossary identifiers, thresholds, storage plumbing, and log paths automatically (`stage-rubrics.yaml` `agent_derived` vs `ask_user`).
- **Never truncate questions or choices:** Show the entire question, its implication, and every choice with its impact completely untruncated. Only use a harness's native Q&A widget if it renders everything without clipping; otherwise **revert to full-text Markdown in chat with numbered choices**, letting the user reply with the desired option number(s) plus optional additional context.
- **Never show raw schemas in chat:** Formal YAML and EARS schemas belong strictly in `/specs/*` files on disk.
- **Bullet summary + immediate prompt:** When a stage reaches `ambiguity_score == 0`, present **concise plain-English bullet points** of only what matters to the user, **and in that exact same turn immediately prompt the user to confirm or type changes** (`1. (Recommended) Looks good — continue` / `2. Change something`, using the native widget only if untruncated). Upon confirmation, write `/specs/*` silently to disk and start the next stage immediately.

1. **Stage 1 — Goal, Everyday Workflow & Boundaries:**
   - Load `socratic-interviewer` and `ears-compiler`.
   - Ask plain-English questions (with brief implications and per-choice impacts, never truncated) only on `ask_user` items (who uses it, where it runs, v1 scope, privacy/budget comfort); derive concrete `ms`/`RAM` bounds silently (record `mandated_stack: deferred_to_stage_4` if no stack was mentioned, and for any GUI surface silently attach `ui_craft_guardrails` per `references/ui-anti-slop-rules.md`).
   - Confirm with concise **Goal** and **Constraints** bullets + immediate prompt; write `/specs/01_goal.yaml` and `/specs/01_constraints.yaml` to disk and start Stage 2.
2. **Stage 2 — Main Features & Saved Data:**
   - Propose the plain-English **Features** list and saved-data/integration behavior via `socratic-interviewer`, while `ears-compiler` + `constraint-auditor` derive CamelCase glossary nouns and module boundaries silently.
   - Confirm with concise bullets + immediate prompt; write `/specs/02_glossary.yaml` and `/specs/02_capabilities.yaml` to disk and start Stage 3.
3. **Stage 3 — Everyday Rules & Tricky Cases (EARS):**
   - Check only real-world product behavior and unclear-input UX (`ask_user`) across capabilities, while `ears-compiler` translates answers into formal EARS `SHALL` statements, numeric thresholds, timeouts, and `GIVEN/WHEN/THEN` skeletons on disk.
   - Confirm with concise **Key Behaviors** bullets + immediate prompt; write `/specs/03_business_logic/<capability>.ears.md` (1 per capability) to disk and immediately synthesize Stage 4.
4. **Stage 4 — Architecture Synthesis & Plain-English Plan Check:**
   - Synthesize optimal stack (if deferred), storage/process architecture, dependencies, **UI Design System & Anti-Slop Contract** (for GUI apps: domain-matched neutral + single solid accent palette, typography/whitespace hierarchy, literal task-focused microcopy, and explicit ban on the 8 LLM UI smells in `references/ui-anti-slop-rules.md`), and OpenTelemetry schema, writing `/specs/04_architecture.md` and `/specs/04_telemetry_schema.yaml` to disk and running `constraint-auditor` automatically.
   - Present a short, jargon-free **How We'll Build & Run It** bullet summary (including the recommended stack in 1 simple line so technical users can override if desired) + immediate confirmation prompt (`Looks good — start building` or type changes). Wait for confirmation before Phase B.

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

### Phase D: Autonomous Implementation, Tamper-Proof & UI Anti-Slop Gate (Stage 7)
1. Execute tracks in `/specs/06_plan_dag.yaml` into `/src/*` using parallel workers (`effort: medium`) until all locked tests and evals pass 100%, enforcing **"The Motivated Move"** (`references/ui-anti-slop-rules.md`) on all UI tracks (no monospace `01 //` eyebrows, no leaked tech-stack/prompt copy, no pulsing fake-telemetry dots, no default `#6366f1`/`#8b5cf6` aurora blobs, no card inception, no decorative emojis in controls/headings, no startup-buzzword copy, and no default oatmeal+Fraunces indie-hacker cliché).
2. Run mechanical clean-room + UI anti-slop verification before declaring completion:
   ```bash
   <asep_root>/scripts/asep-gate.sh verify --project .
   ```
   Stage 7 **MUST FAIL** if `.asep/lock.json` reports any modified, deleted, or injected file under `contracts/`, `tests/`, or `evals/`, **OR** if `asep-ui-audit.py` (invoked automatically by `asep-gate.sh verify` whenever UI files exist) detects any blocking LLM UI code smell (`UI-SMELL-01` through `UI-SMELL-08`). Workers must strip unmotivated UI flourishes in `/src/*` and re-run `asep-gate.sh verify` until clean.

### Automated Circuit-Breaker Recovery (`UPSTREAM_DEFECT_TICKET`)
If Stage 6B or Stage 7 emits an `UPSTREAM_DEFECT_TICKET`:
1. Halt affected coding tracks immediately (never guess requirements).
2. Invoke `socratic-interviewer` to ask the user **only** the missing product decision in plain English (with its brief implication, per-choice impacts, and full untruncated display).
3. Run `<asep_root>/scripts/asep-gate.sh unlock --project . --reason "<ticket_id>"`, update the upstream spec (`/specs/01*–04*`), regenerate affected `/contracts/*` and Vendor B `/tests/*` deltas, re-lock via `asep-gate.sh`, and resume Stage 7.

### Phase E: Automatic Stage 8 Continuous Triage Setup
Once Stage 7 passes `asep-gate.sh verify`:
1. Ask a clear, untruncated plain-English question (briefly explaining why it matters and the impact of enabling vs. skipping, using numbered text options if the native widget would clip): *"Turn on automatic background health & error monitoring for this app?"* (using the sink path already configured in `/specs/04_telemetry_schema.yaml` without making the user pick log paths).
2. Upon confirmation, initialize and start the continuous triage harness:
   ```bash
   python3 <asep_root>/scripts/asep-triage.py --init --project . --telemetry-path <sink_path>
   python3 <asep_root>/scripts/asep-triage.py --watch --project . --daemon
   ```
   From that point onward, runtime anomalies, latency regressions, and CVE feeds are triaged automatically under the 3-Tier Blast-Radius Ceiling (`telemetry-triager` + `constraint-auditor`).
