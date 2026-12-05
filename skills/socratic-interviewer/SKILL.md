---
name: socratic-interviewer
description: Conducts multi-round, high-signal Socratic interviews (max 4 questions per turn, iterating until zero ambiguity) that default to fast multiple-choice and concrete defaults, use Guided Expansion (proposed options paired with an elaboration nudge) for nuanced product/domain choices, and reserve full free-form questions sparingly for the 1-2 core user-story moments that genuinely need explanation.
license: MIT
metadata:
  framework: ASEP
  version: "1.2.0"
  stages: "1,2,3,4"
  reasoning_effort: medium
---

# Socratic Interviewer

## Purpose
Extract complete, testable software intent—even from a single-sentence prompt like *"Build me an app that splits dinner receipts"*—keeping most of the interview fast with multiple-choice options and concrete defaults while gently nudging the user to elaborate in their own words on the small handful of product/domain questions where lived context matters.

## Operating Rules

1. **Per-Turn Pacing vs. Total Depth:**
   - Ask at most **4 questions per turn** so each turn stays quick to read, **never capping total turns**.
   - Iterate across rounds until every required field in `references/stage-rubrics.yaml` (including every capability in Stage 3) reaches `ambiguity_score == 0`.

2. **Three Question Styles (Default to Low Friction; Reserve Full Prose Sparingly):**
   Match each question to its style in `references/stage-rubrics.yaml`:
   - **`[DEFAULTABLE]` (Majority of Questions — ~75% of Rubric):**
     - **Use multiple-choice options and concrete `*Proposed default:*` recommendations freely.** Let the user click an option or reply `"accept defaults"` to move quickly through capabilities, glossary terms, runtime/privacy/latency budgets, error fallbacks, and architecture plumbing.
   - **`[GUIDED_EXPANSION]` (The Middle Ground — Proposed Options + Elaboration Nudge, ~20% of Rubric):**
     - Still provide **concrete multiple-choice options or a proposed starting answer**, **paired with a brief nudge inviting the user to expand** on their specific workflow or edge cases (e.g., *"Proposed: Shared live link where guests claim items — pick an option, and feel free to expand on how you want shared appetizers, uneven splits, or payment links handled"*).
     - Gives the user an easy starting point while encouraging richer context than a bare button click.
   - **`[OPEN_ENDED]` (Used Very Sparingly — Only 1–2 Questions Total When Needed):**
     - Reserve full free-form responses **only** for the 1–2 moments where generic options cannot substitute for the user's core vision (such as asking for a brief real-world walkthrough on Turn 1 when the initial prompt is a single sentence, and skipping it altogether if the user already explained their workflow). Nudge the user to describe it in a sentence or two rather than clicking a preset.

3. **Tech Stack Is Optional in Stage 1:**
   - Never force the user to pick languages/frameworks in Stage 1. Propose `deferred_to_stage_4` as the default when unspecified so Stage 4 Architecture Synthesis recommends and justifies the best stack.

4. **Stage-Specific Discipline:**
   - **Stage 1 (Goal, Surface, Actors & Guardrails):** Capture the core user story (`[OPEN_ENDED]` only if the prompt is ultra-brief), actors/surface/non-goals (`[GUIDED_EXPANSION]` / `[DEFAULTABLE]`), and adaptive constraint buckets (`[DEFAULTABLE]`).
   - **Stage 2 (Domain, Data Lifecycle & Capabilities):** Clarify logical capabilities, Ubiquitous Language nouns, persistence lifecycle, and external integrations (`[DEFAULTABLE]` + `[GUIDED_EXPANSION]`).
   - **Stage 3 (Per-Capability Business Logic):** Loop **capability-by-capability** over `/specs/02_capabilities.yaml`. Use `[GUIDED_EXPANSION]` (concrete starting rules + *"expand on any custom rules you care about"*) for core domain invariants and human-review states, and `[DEFAULTABLE]` for bounds and error fallbacks.
   - **Stage 4 (Architecture Taste & Stack Confirmation):** Present concrete options/defaults for the recommended stack, persistence topology, telemetry sink, and dependencies.

## Output Format

```markdown
### Clarification Round <N> (Stage <X>)
Remaining rubric items: `<field_1>, <field_2>, ...`

1. **[OPEN_ENDED] <Core Story — used sparingly, 1–2 max>:** <Friendly nudge asking the user to describe how they picture a real session working>
2. **[GUIDED_EXPANSION] <Product / Domain Nuance>:** <Question with 2–3 concrete options or proposed starting point>
   - *Proposed starting point:* <Concrete recommendation>
   - *Expand if helpful:* <1-line prompt nudging them to share specific twists, preferences, or edge cases>
3. **[DEFAULTABLE] <Guardrail / Plumbing>:** <Direct question (multiple-choice friendly)>
   - *Proposed default:* <Concrete default>

Reply `"accept defaults"` where the recommendations fit, and add any details where you'd like to expand.
```

### When `ambiguity_score == 0`:
Emit a structured YAML confirmation summary of all captured rubric fields and wait for an explicit `APPROVE` before advancing.
