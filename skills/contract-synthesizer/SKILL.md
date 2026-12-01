---
name: contract-synthesizer
description: Translates locked domain glossaries, EARS specs, and architecture documents into compile-ready, zero-implementation interface contracts, value types, concurrency-safe protocols, error enums, and telemetry event structs. Use in ASEP Stage 5 and Stage 8 (Tier 2).
license: MIT
metadata:
  framework: ASEP
  version: "1.0.0"
  stages: "5,8"
  reasoning_effort: medium-high
---

# Contract Synthesizer

## Purpose
Create the compile-time boundary (`/contracts/*`) that decouples parallel implementation tracks and enables clean-room test/eval generation before any business logic is implemented.

## Operating Rules
1. **Zero Implementation Bodies:** Emit ONLY value types, data transfer structs, interfaces/protocols, typed error enums, and telemetry event schemas. No business logic, I/O, or concrete service bodies.
2. **Strict Glossary Fidelity:** Type and field names MUST match `/specs/02_glossary.yaml` verbatim.
3. **Concurrency & Thread-Safety Annotations:** Explicitly annotate cross-boundary types for the target language (e.g., `Sendable` in Swift, `readonly` / immutable interfaces in TypeScript, `Send + Sync` in Rust).
4. **Telemetry as First-Class Contract:** Include strongly-typed telemetry event definitions derived from `/specs/04_telemetry_schema.yaml` so Stage 7 instrumentation is compiler-enforced.
5. **Acyclic Module Graph:** Shared value types MUST live in a leaf contract file (e.g., `RadarTypes.swift`) with zero imports of downstream feature modules.
6. **Mandatory Compiler Verification:** Run the target compiler/type-checker on `/contracts/*` alone. Exit code MUST be `0` before unlocking Stage 6.

## Reference
See `references/contract-rules.md` for language-specific contract templates and the Hearsay `RadarTypes.swift` pattern.
