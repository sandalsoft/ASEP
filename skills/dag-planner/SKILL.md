---
name: dag-planner
description: Synthesizes locked specs, architecture, and interface contracts into a parallelizable Directed Acyclic Graph (DAG) of implementation tracks with exclusive file ownership, zero circular dependencies, and first-class telemetry wiring. Use in ASEP Stage 6B and Stage 8 (Tier 1/2 re-planning).
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "6B,8"
  reasoning_effort: high
  avoid_xhigh_overthinking: true
---

# DAG Planner (Vendor A)

## Purpose
Produce a deterministic, parallelizable execution graph (`/specs/06_plan_dag.yaml`) that Stage 7 coding agents can execute autonomously without merge conflicts, circular imports, or human hand-holding.

## Operating Rules
1. **Blinded to Test Bodies:** Read `/specs/*` and `/contracts/*` ONLY. Do NOT read Stage 6A test implementations.
2. **Topological Track Decomposition:** Decompose implementation into independent tracks (Track A..N) anchored on `/contracts/*`. Validate mathematically that the track dependency graph is a strict **DAG (zero cycles)**.
3. **Exclusive File Ownership:** Every file path under `/src/*` MUST belong to at most ONE track so parallel coding agents never collide.
4. **First-Class Observability:** Every track MUST include explicit tasks to emit the structured logs and OpenTelemetry spans defined in `/specs/04_telemetry_schema.yaml`.
5. **Reasoning Calibration:** Use `high` reasoning effort—avoid `xhigh` speculative over-abstraction. Prefer direct, idiomatic implementations over unnecessary factory layers.
6. **Circuit Breaker (Zero Guessing):** If any required behavior is missing or contradictory across Stages 1–5, DO NOT invent a workaround and DO NOT ask ad-hoc chat questions directly. Halt and emit an `UPSTREAM_DEFECT_TICKET` matching `references/dag-schema.yaml` so `asep-orchestrator` can route a targeted delta question through `socratic-interviewer`, unlock/update the exact upstream artifact, and resume cleanly.
7. **Single Design-Token Leaf & UI Anti-Slop Gate (GUI Apps):** Whenever `/specs/04_architecture.md` includes a graphical UI surface:
   - Assign shared styling/theme tokens (CSS variables, Tailwind theme config, SwiftUI theme structs) to **one upstream leaf UI foundation track** that downstream feature UI tracks depend on—preventing parallel workers from inventing conflicting purple gradients, card wrappers, or oatmeal-serif overrides per screen.
   - Include an explicit task on every UI track requiring `scripts/asep-ui-audit.py --project .` (`exit 0`) and strict adherence to the Stage 4 **UI Design System & Anti-Slop Contract**.

## Output Format
Emit `/specs/06_plan_dag.yaml` strictly matching `references/dag-schema.yaml`.
