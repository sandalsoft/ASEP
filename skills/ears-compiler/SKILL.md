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
4. **Explicit Non-Goals:** Every spec file MUST include an `## Out of Scope` section so downstream coding agents cannot hallucinate unrequested features.
5. **Acceptance Skeletons:** For every EARS requirement in Stage 3, emit at least one non-technical `GIVEN / WHEN / THEN` acceptance skeleton anchored to a stable ID (e.g., `REQ-PRES-001`).

## Output Format
Emit clean YAML for Stages 1–2 (`01_goal.yaml`, `01_constraints.yaml`, `02_glossary.yaml`, `02_capabilities.yaml`) and Markdown for Stage 3 (`/specs/03_business_logic/<capability>.ears.md`).
