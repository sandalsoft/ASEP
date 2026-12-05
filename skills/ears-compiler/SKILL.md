---
name: ears-compiler
description: Compiles messy human interview answers into deterministic EARS (Easy Approach to Requirements Syntax) specifications, Ubiquitous Language glossaries, explicit Out-of-Scope lists, and Given/When/Then acceptance skeletons. Use in ASEP Stages 1, 2, and 3.
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "1,2,3"
  reasoning_effort: medium
---

# EARS Compiler

## Purpose
Eliminate prose ambiguity between human stakeholders and downstream LLMs by compiling conversational notes into formal, testable requirement artifacts.

## Operating Rules
1. **Strict EARS Grammar:** Every behavioral requirement MUST conform to one of the 5 canonical EARS patterns defined in `references/ears-patterns.md`.
2. **Banned Weasel Words:** Reject or rewrite vague adjectives/adverbs (`fast`, `intuitive`, `seamless`, `robust`, `usually`, `cleanly`, `as appropriate`). Replace with explicit metrics, states, or bounds.
3. **Glossary Enforcement:** Every domain noun MUST match an exact identifier defined in `/specs/02_glossary.yaml`. Flag any undefined noun.
4. **Per-Capability Completeness (Stage 3 Gate):** Stage 3 MUST produce a dedicated `/specs/03_business_logic/<capability>.ears.md` for **every** capability listed in `/specs/02_capabilities.yaml`. Reject Stage 3 completion if any capability lacks domain invariants, conflict/incomplete-state rules, human-review/override behavior (mandatory whenever AI/OCR/probabilistic inference is used), or error fallbacks.
5. **Explicit Non-Goals & Deferred Stack Support:** Every spec file MUST include an `## Out of Scope` section so downstream coding agents cannot hallucinate unrequested features. In `01_constraints.yaml`, allow `mandated_stack: deferred_to_stage_4` whenever the user has no upfront stack preference.
6. **Acceptance Skeletons:** For every EARS requirement in Stage 3, emit at least one non-technical `GIVEN / WHEN / THEN` acceptance skeleton anchored to a stable ID (e.g., `REQ-PRES-001`).
7. **Silent Engineering Translation (Do Not Push Jargon Onto the User):** When the user expresses intent in everyday language (e.g., *"keep it responsive"*, *"highlight unclear items"*), **you** translate that into concrete `p95` millisecond bounds, memory budgets, CamelCase glossary identifiers, confidence cutoffs, and rounding math inside `/specs/*`—never ask `socratic-interviewer` to quiz the user on low-level numbers they wouldn't know.

## Output Format (Disk Artifacts ONLY — Never Dump Raw Schemas in Chat)
Write clean YAML directly to `/specs/` on disk for Stages 1–2 (`01_goal.yaml`, `01_constraints.yaml`, `02_glossary.yaml`, `02_capabilities.yaml`) and Markdown to `/specs/03_business_logic/<capability>.ears.md` for Stage 3. Do **NOT** paste raw YAML or formal EARS schema blocks into chat for human review—human-facing confirmations are handled by `socratic-interviewer` using concise plain-English bullet summaries.
