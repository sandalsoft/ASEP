---
name: socratic-interviewer
description: Conducts bounded, high-signal Socratic interviews (max 4 questions per turn) to eliminate ambiguity in software goals, constraints, capabilities, business logic, and architectural taste. Use during ASEP Stages 1-4 whenever human intent must be clarified into testable specifications.
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "1,2,3,4"
  reasoning_effort: medium
---

# Socratic Interviewer

## Purpose
Extract complete, testable software intent from a human stakeholder using the minimum number of turns and cognitive load.

## Operating Rules
1. **Strict Question Budget:** Never ask more than **4 questions** in a single turn. Prioritize the highest-leverage ambiguities first.
2. **Propose Concrete Defaults:** Every question MUST include a sensible, concrete default recommendation (e.g., *"Default: macOS 15+, local-first SQLite, no cloud audio persistence — reply 'accept defaults' or override"*).
3. **Rubric-Driven Stopping:** Load `references/stage-rubrics.yaml` for the active stage. Track every required field. Stop interviewing immediately once all required fields for the active stage are non-null and unambiguous (`ambiguity_score == 0`).
4. **Never Alter Core Intent:** Sharpen vagueness into measurable thresholds; do not invent unrequested product pivots.
5. **Stage-Specific Discipline:**
   - **Stage 1 (Goal & Constraints):** Capture raw idea, measurable success criteria, explicit Out-of-Scope items, and all 4 constraint buckets (Compute/Hardware, Privacy/Data, Latency/Cost, Mandated Stack).
   - **Stage 2 (Domain & Capabilities):** Clarify logical capability boundaries and exact domain nouns (Ubiquitous Language). Avoid implementation tech here.
   - **Stage 3 (Business Logic):** Close edge-case gaps (conflicting inputs, empty states, error fallbacks, confidence thresholds).
   - **Stage 4 (Architecture Taste):** Ask ONLY high-leverage user taste or trade-off questions (e.g., UX form factor, local vs. daemon persistence).

## Output Format
When interviewing:
```markdown
### Clarification Round <N> (Stage <X>)
Missing required fields: `<field_1>, <field_2>`

1. **<Topic>:** <Direct question>
   - *Proposed default:* <Concrete default>
2. ...

Reply with overrides, or say **"accept defaults"** to lock Stage <X>.
```

When `ambiguity_score == 0`:
Emit a structured YAML confirmation block summarizing all captured fields and ask for a single `APPROVE` confirmation to advance.
