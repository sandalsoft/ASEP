---
name: contract-synthesizer
description: Translates locked domain glossaries, EARS specs, and architecture documents into verifiable, zero-implementation contracts—compile-ready types/protocols in statically-typed languages or gradual type stubs and runtime schemas (Pydantic, Zod, JSON Schema) in dynamically/weakly-typed languages. Use in ASEP Stage 5 and Stage 8 (Tier 2).
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "5,8"
  reasoning_effort: medium-high
---

# Contract Synthesizer

## Purpose
Create the verification boundary (`/contracts/*`) that decouples parallel implementation tracks and enables clean-room test/eval generation before any business logic is implemented—across both statically-typed and dynamically/weakly-typed languages.

## Operating Rules
1. **Zero Implementation Bodies:** Emit ONLY value types, data transfer structs/schemas, API/UI view-state boundary contracts, interfaces/protocols/abstract stubs, typed error enums/classes, and telemetry event schemas. No business logic, I/O, or concrete service bodies.
2. **Strict Glossary Fidelity:** Type, schema, and field names MUST match `/specs/02_glossary.yaml` verbatim.
3. **Language-Appropriate Contract Representation:**
   - **Statically-typed languages:** Native value types, protocols/traits/interfaces, and concurrency/immutability annotations (e.g., `Sendable` in Swift, `readonly` in TypeScript, `Send + Sync` in Rust).
   - **Dynamically / weakly-typed languages:** Combine gradual type annotations/stubs (e.g., Python `typing.Protocol` + `@dataclass(frozen=True)`, JS `JSDoc @typedef`, Ruby `RBS`/`Sorbet`) and/or strict runtime schema validators (e.g., `Pydantic`, `Zod`, JSON Schema, OpenAPI) that enforce structural & immutability guarantees at module boundaries.
4. **Telemetry as First-Class Contract:** Include strongly-typed or schema-validated telemetry event definitions derived from `/specs/04_telemetry_schema.yaml` so Stage 7 instrumentation is mechanically enforced.
5. **Acyclic Module Graph:** Shared value types/schemas MUST live in a leaf contract file (e.g., `RadarTypes.swift`, `contracts/schemas.py`, `contracts/schemas.mjs`) with zero imports of downstream feature modules.
6. **Mandatory Standalone Verification & Automated Lock:** Run the target compiler, static type-checker (`pyright`, `mypy --strict`, `tsc --allowJs --checkJs --noEmit`), or schema validator/import check on `/contracts/*` alone (exit code `0` required), then immediately execute `scripts/asep-gate.sh lock-contracts --project .` to record SHA-256 hashes in `.asep/lock.json` and write-lock `/contracts/*`.
7. **Motivated UI View-State Contracts (Anti-Slop):** When generating UI view-state types or schemas, model status indicators strictly as transient/exceptional discriminated unions or enums (e.g., `idle` — renders no badge — vs. `syncing { remainingCount }` or `failed { userMessage }`). Never emit decorative `"eyebrow"` metadata fields, static `"SYSTEM_READY"` / `"ONLINE"` badge constants, or raw internal stack/queue state strings in user-facing view models.

## Reference
See `references/contract-rules.md` for static and dynamic/weakly-typed contract templates (`RadarTypes.swift`, Python `Protocol` + `Pydantic`, JS `Zod` + `JSDoc`).
