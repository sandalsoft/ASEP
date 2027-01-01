---
name: asep-orchestrator
description: End-to-end Autonomous Software Engineering Protocol (ASEP) orchestrator. Automatically sequences Stages 1-8 from a simple plain-English app idea—driving multi-round Socratic interviews, EARS specs, constraint audits, contract synthesis, automated SHA-256/chmod write-locking, blinded cross-vendor testing, parallel DAG implementation, defect-ticket recovery, and continuous Stage 8 telemetry triage without requiring the user to name individual skills or pick a tech stack upfront.
license: MIT
metadata:
  framework: ASEP
  version: "1.9.0"
  stages: "1,2,3,4,5,6A,6B,7,8"
  reasoning_effort: high
  role: orchestrator
---

# ASEP Master Orchestrator

## Purpose
Turn any raw software request—even a single sentence like *"Build me an app that splits dinner receipts"*—into a verified, clean-room tested, continuously monitored software system without requiring the user to invoke individual ASEP skills, choose a tech stack upfront, or manually lock directories.

## Trigger & Activation
Activate automatically whenever a user asks to build, design, or evolve an application or feature in an ASEP-enabled workspace, even if no skill names or stack preferences are mentioned.

## Existing apps

Before writing anything, inspect project instructions, current edits and staging, active Git hooks and the documented native build and test commands. Run `asep-gate status --project .`. Preserve owner files, modes, hooks, configuration and existing tests. If a prior lock is missing, inactive or inconsistent, stop and review its history. Keep managed locks in their original mode.

For a first adoption, use an isolated copy of the trusted starting tree, including relevant local work. Establish native results before editing. Pass `--preserve` on both lock commands, even in a newly initialized repository. Snapshot existing protected files before handing work to implementation workers. Keep a trusted copy of the final lock outside their write access and compare it before verification. Never re-lock a worker's changes to make verification pass. If the project uses other test paths, verify them independently. Report gaps and withhold completion if the starting state or required checks cannot be established.

Run the project's native checks again and report their actual outcomes separately from integrity and UI. Require direct verification when Git enforcement is unconfirmed. Disclose that gap and leave hook integration to the owner. Leave preexisting UI findings visible and block new violations. Honor stricter local rules with `--strict-ui`. Review intentional removals or renames that change scan coverage before accepting a new baseline.

## End-to-End Stage Sequencing

### Phase A: High-Impact Plain-English Intent Capture & Architecture Lock (Stages 1–4)
**High-Impact, Framework-Free Native Q&A Checkpoints (CRITICAL):**
- **Ask ONLY high-impact decisions requiring human judgment:** Before asking any question, verify that different answers would meaningfully change the app's workflow, features, or UX and that it is not already implied or an obvious default. Skip rubber-stamp questions (e.g., saving history, confirming deletes, flagging uncertain AI results) and **never** quiz the user on tech stack, storage, architecture, latency/memory math, or logging—if the user wants a specific technology or stack, they will state it upfront; otherwise choose silently (`stage-rubrics.yaml` `agent_derived` vs `ask_user`).
- **Use the native Q&A widget with tight phrasing that fits cleanly:** Keep every question to **1 crisp sentence (<= 15 words)** getting straight to the decision, and every option to **5–12 words** embedding its practical user outcome so nothing truncates in native Q&A modals (fall back to plain text only in text-only CLIs).
- **Zero framework leakage or raw schemas in chat:** Never mention ASEP stages (`Stage 1..4`, `Phase A/B`), internal steps (`EARS`, `specs`, `contracts`, `clean-room tests`, `DAG`, `Vendor B`, `telemetry`), raw YAML, or unrequested tech stacks to the user. Formal artifacts belong strictly in `/specs/*` on disk.
- **Skip empty rounds; confirm cleanly when it matters:** If a stage has 0 genuinely high-impact open product decisions, write its `/specs/*` files silently and flow directly into the next stage without forcing rubber-stamp confirmations. Whenever meaningful decisions were resolved—or at the final pre-build check—show concise plain-English product bullets and **immediately trigger the native confirmation widget** (`(Recommended) Looks good — continue` / `Change something`).

1. **Stage 1 — Goal, Everyday Workflow & Boundaries:**
   - Load `socratic-interviewer` and `ears-compiler`.
   - Ask concise native Q&A questions ONLY for genuinely open, high-impact `ask_user` forks (skip anything already implied by the prompt); derive concrete `ms`/`RAM` bounds silently (record `mandated_stack: deferred_to_stage_4` if no stack was mentioned, and for any GUI surface silently attach `ui_craft_guardrails` per `references/ui-anti-slop-rules.md`).
   - Write `/specs/01_goal.yaml` and `/specs/01_constraints.yaml` to disk (confirming only if meaningful product forks were just decided) and advance to Stage 2.
2. **Stage 2 — Main Features & Domain Boundaries:**
   - Ask via `socratic-interviewer` ONLY if genuine feature or external-integration forks exist (silently default standard persistence/history), while `ears-compiler` + `constraint-auditor` derive CamelCase glossary nouns and module boundaries silently.
   - Write `/specs/02_glossary.yaml` and `/specs/02_capabilities.yaml` to disk and advance to Stage 3.
3. **Stage 3 — Real-World Behavior Forks (EARS):**
   - Evaluate every capability silently and ask ONLY about domain-specific behavior forks where two users would genuinely want different behavior; silently apply universal UX hygiene defaults (confirm destructive deletes, flag uncertain AI results) while `ears-compiler` writes formal EARS `SHALL` statements, numeric thresholds, timeouts, and `GIVEN/WHEN/THEN` skeletons into `/specs/03_business_logic/<capability>.ears.md` (1 per capability).
   - Advance immediately to Stage 4.
4. **Stage 4 — Silent Architecture Synthesis & Final Plain-English Plan Check:**
   - Silently synthesize the optimal stack (honoring any stack the user explicitly requested upfront, without asking otherwise), storage/process architecture, dependencies, **UI Design System & Anti-Slop Contract** (for GUI apps: domain-matched neutral + single solid accent palette, typography/whitespace hierarchy, literal task-focused microcopy, and explicit ban on the 8 LLM UI smells in `references/ui-anti-slop-rules.md`), and OpenTelemetry schema, writing `/specs/04_architecture.md` and `/specs/04_telemetry_schema.yaml` to disk and running `constraint-auditor` automatically.
   - Present a short, framework-free plain-English **Plan Summary** of what the app will do for the user (omitting tech stack unless the user explicitly asked for one) + immediate native confirmation prompt (`(Recommended) Looks good — start building` / `Change something`). Wait for confirmation before Phase B.

### Phase B: Automated Contract Synthesis & Write-Lock (Stage 5)
1. Invoke `contract-synthesizer` (`effort: medium-high`) to generate zero-implementation contracts in `/contracts/*` (static types/protocols or dynamic gradual type stubs/runtime schemas).
2. Run standalone compiler, type-checker, or schema verification (`exit 0` required).
3. **Automated Lock:** Immediately execute:
   ```bash
   <asep_root>/scripts/asep-gate.sh lock-contracts --project .
   ```
   This records SHA-256 hashes in `.asep/lock.json`. Managed mode also removes write permissions and installs a guard only in an available, empty local hook slot. For first adoption follow the preservation instructions above.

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
After three consecutive failed repairs on the same test, stop that track immediately. Escalate the root cause or issue an upstream defect ticket. Record the escalation. Never try a fourth repair, remove a failing test, or combine failures from different cases.

2. Run mechanical clean-room + UI anti-slop verification before declaring completion:
   ```bash
   <asep_root>/scripts/asep-gate.sh verify --project .
   ```
   Stage 7 **MUST FAIL** if `.asep/lock.json` reports any modified, deleted, or injected file under `contracts/`, `tests/`, or `evals/`, **OR** if `asep-ui-audit.py` (invoked automatically by `asep-gate.sh verify` whenever UI files exist) detects a blocking LLM UI code smell under the active policy (`UI-SMELL-01` through `UI-SMELL-08`). Workers must strip unmotivated UI flourishes in `/src/*` and re-run `asep-gate.sh verify` until clean.

### Automated Circuit-Breaker Recovery (`UPSTREAM_DEFECT_TICKET`)
If Stage 6B or Stage 7 emits an `UPSTREAM_DEFECT_TICKET`:
1. Halt affected coding tracks immediately (never guess requirements).
2. Invoke `socratic-interviewer` to ask the user **only** the missing product decision concisely via the native Q&A widget (zero framework or ticket jargon).
3. Run `<asep_root>/scripts/asep-gate.sh unlock --project . --reason "<ticket_id>"`, update the upstream spec (`/specs/01*–04*`), regenerate affected `/contracts/*` and Vendor B `/tests/*` deltas, re-lock via `asep-gate.sh`, and resume Stage 7.

### Independent code review

After verification, follow [the report-only two-agent audit](references/code-review.md). Preserve the locked tests and keep the app monitoring choice independent.

### Performance after verification

Run the [matched performance pass](references/performance.md) once the build passes. Wrap substantive commands such as builds and test runs. Batch tiny checks where possible because starting the recorder itself takes time. Do not wrap individual benchmark samples in the recorder.

### Phase E: Automatic Stage 8 Continuous Triage Setup
Once Stage 7 passes `asep-gate.sh verify`:
1. Ask one concise native Q&A question with zero framework jargon: *"Turn on automatic background error monitoring for this app?"* with crisp outcome options (e.g., `Yes — catch errors & slowdowns automatically` / `No — skip background monitoring`), using the sink path already configured in `/specs/04_telemetry_schema.yaml` silently.
2. Upon confirmation, initialize and start the continuous triage harness:
   ```bash
   python3 <asep_root>/scripts/asep-triage.py --init --project . --telemetry-path <sink_path>
   python3 <asep_root>/scripts/asep-triage.py --watch --project . --daemon
   ```
   From that point onward, runtime anomalies, latency regressions, and CVE feeds are triaged automatically under the 3-Tier Blast-Radius Ceiling (`telemetry-triager` + `constraint-auditor`).

### Local evidence for every ASEP-managed session

At entry run `python3 <asep_root>/scripts/runs.py start` and retain the returned run ID across tracks. Use the same project root and a separate opaque worker ID for each concurrent worker. Keep the ID on resumption. Use these subcommands of that script:

- `tool RUN WORKER build COMMAND [ARGS...]` wraps a foreground command. Classify as build, test, lint, install, agent, network or other. Use `tool --background` for asynchronous work. Preserve tool permissions, working directory and exit status. Never wrap restricted commands to bypass approval. Mark unobservable calls as gaps.
- `repair RUN CASE ATTEMPT ACTION` records the same case ID and increasing attempt number for each repair. Record failed, passed, escalated, retry or weakened. Never log source text or credentials.
- `report RUN` shows overlapping wait time and peak child memory. Compare with elapsed build time and identify waits on the completion path from track dependencies. Record unsupported worker memory as unknown. No cross-project history goes to a test author.

Use the verified ASEP install root (default `~/.asep`) for scripts when skills were copied. Agent evidence is independent of app monitoring.

### Learn from recurring failures

After a managed run, run `python3 <asep_root>/scripts/skill_evals.py` locally. Review patterns across projects. Keep a single incident as a lead. For each repeated pattern make a synthetic case, reproduce the failing action sequence and freeze the expected behavior before modifying a skill. Keep private runs outside the app and CI. Run identical synthetic trials against both skill revisions with the same model, settings, instructions and tools. Capture observed actions per case and compare `--score traces.json` results. Do not promote unconfirmed examples or claim model improvement from deterministic checks.
