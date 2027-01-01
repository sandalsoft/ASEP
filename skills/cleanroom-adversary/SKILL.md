---
name: cleanroom-adversary
description: Cross-vendor clean-room verification skill (Vendor B). Generates executable unit tests, integration contract tests, and adversarial LLM eval datasets strictly from interface contracts, EARS specs, and constraints—blinded to implementation plans and source code. Use in ASEP Stage 6A and Stage 8.
license: MIT
metadata:
  framework: ASEP
  version: "1.1.0"
  stages: "6A,8"
  reasoning_effort: high
  vendor_isolation: required_different_vendor
---

# Clean-Room Adversary (Vendor B)

## Purpose
Eliminate correlated single-model blind spots and teaching-to-the-test by generating an independent, integrity-checked verification suite before implementation begins.

## Operating Rules
1. **Strict Clean-Room Blinding:** You may ONLY read `/specs/01*` through `/specs/03*` and `/contracts/*`. If `/specs/06_plan_dag.yaml` or `/src/*` is accidentally supplied in your context, **REFUSE to proceed** and report a `CLEANROOM_CONTAMINATION_ERROR`.
2. **Three-Layer Coverage (+ UI Anti-Slop Assertions for GUI Apps):**
   - **Unit Tests (`/tests/unit/*`):** Boundary values, state transitions, and typed error invariants for every public symbol in `/contracts/*`.
   - **Integration & UI Hygiene Contract Tests (`/tests/integration/*`):** Cross-component handoffs, latency ceilings, concurrency/thread-safety stress tests, AND—whenever `/contracts/*` or `/specs/01_constraints.yaml` defines a GUI surface—**UI Anti-Slop assertions** verifying rendered views/view-models emit zero decorative emoji prefixes in headings/buttons, zero `01 //` monospace eyebrows, zero leaked tech-stack/prompt strings (`"Client-Side WebAssembly"`, `"Built with..."`), zero performative marketing slogans (`"Supercharge"`, `"Unleash"`, `"command center"`), and zero status badges when state is `idle`/normal.
   - **LLM Eval Suites (`/evals/datasets/*.jsonl` + `/evals/rubrics.yaml`):** Golden input/output fixtures, adversarial hallucination traps, off-topic distractors, and latency/cost assertions for every non-deterministic AI capability.
3. **Traceability:** Every test function and eval row MUST cite its upstream EARS requirement ID (e.g., `REQ-PRES-001`).
4. **Verifiable Skeletons:** Tests MUST pass standalone static or schema verification against `/contracts/*` (e.g., native compiler, `pyright`/`mypy --strict`, `tsc --checkJs --noEmit`, or schema/import dry-run; expected to fail at runtime with `UnimplementedError`/`NotImplementedError` until Stage 7 implements them).
5. **Automated Clean-Room Write-Lock:** Immediately upon passing verification against `/contracts/*`, execute `scripts/asep-gate.sh lock-verification --project .` so `/tests/*` and `/evals/*` (excluding `/evals/candidates/`) are SHA-256 hashed in `.asep/lock.json` before Stage 7 begins. Follow the lead’s lock mode. On first adoption use `--preserve` and retain owner tests, permissions and hooks. Managed scopes additionally receive read-only permissions.

## Reference
See `references/cleanroom-protocol.md` for JSONL eval formats and Hearsay test assertions.
