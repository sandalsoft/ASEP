# ASEP Orchestration & Cross-Vendor Handoff Protocol

## 1. Resolving `<asep_root>`
Locate the ASEP framework root by resolving the symlink target of this skill directory (`dirname $(dirname $(realpath ~/.claude/skills/asep-orchestrator))` or equivalent vendor skill path) so `scripts/asep-gate.sh`, `scripts/asep-ui-audit.py`, and `scripts/asep-triage.py` can be invoked from any target project repository.

## 2. Automated Cross-Vendor Dispatch (Stage 6A)
To preserve Clean-Room Blinding without manual copy-pasting:
1. Detect installed secondary LLM CLIs (`command -v codex`, `command -v gemini`, `command -v claude`) that differ from the active Vendor A runtime.
2. Launch Vendor B in a clean directory view or explicit file-allowlist prompt containing **only**:
   - `specs/01_goal.yaml`, `specs/01_constraints.yaml`
   - `specs/02_glossary.yaml`, `specs/02_capabilities.yaml`
   - `specs/03_business_logic/*.ears.md`
   - `contracts/*`
3. **Never** pass `specs/04_architecture.md`, `specs/06_plan_dag.yaml`, or `src/*` into Vendor B's prompt or file arguments.
4. Immediately after Vendor B exits `0`, execute `asep-gate.sh lock-verification --project .`.

## 3. Circuit-Breaker (`UPSTREAM_DEFECT_TICKET`) State Machine
```text
[Stage 6B / Stage 7 Emits UPSTREAM_DEFECT_TICKET]
        │
        ▼
[Pause Affected Tracks] ──► [socratic-interviewer asks targeted delta question]
        │
        ▼
[asep-gate.sh unlock --reason TICKET-ID]
        │
        ▼
[Update /specs/01..04 + Re-run Stage 5 Contract Delta + Vendor B Test Delta]
        │
        ▼
[asep-gate.sh lock-contracts && asep-gate.sh lock-verification]
        │
        ▼
[Resume Stage 6B / Stage 7]
```

## 4. Stage 8 Continuous Loop Activation
At the conclusion of Stage 7:
- Confirm telemetry sink path from `specs/04_telemetry_schema.yaml` and preferred check cadence (default: `300s` watch loop or CI cron).
- Run `asep-triage.py --init` followed by `asep-triage.py --watch --daemon` (or emit `.github/workflows/asep-stage8-triage.yml` for GitHub-hosted schedules).
