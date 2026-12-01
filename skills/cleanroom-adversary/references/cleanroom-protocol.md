# Clean-Room Verification Protocol

## Allowed Inputs (Whitelist)
- `/specs/01_goal.yaml`
- `/specs/01_constraints.yaml`
- `/specs/02_glossary.yaml`
- `/specs/02_capabilities.yaml`
- `/specs/03_business_logic/*.ears.md`
- `/contracts/*`

## Forbidden Inputs (Trigger Immediate Refusal)
- `/specs/04_architecture.md` (internal implementation choices)
- `/specs/06_plan_dag.yaml`
- `/src/*`

## LLM Eval Dataset Format (`/evals/datasets/<capability>.jsonl`)
```json
{"id": "EVAL-TOPIC-001", "req_id": "REQ-MATCH-001", "type": "golden", "input": {"utterance": "Let's check the Q3 M5 Max benchmark numbers", "sources": ["HardwareBenchmarks.md"]}, "expected": {"matched_topics": ["M5 Max Benchmarks"], "max_latency_ms": 2000}}
{"id": "EVAL-TOPIC-002", "req_id": "REQ-MATCH-002", "type": "hallucination_trap", "input": {"utterance": "What should we order for lunch?", "sources": ["HardwareBenchmarks.md"]}, "expected": {"matched_topics": [], "must_not_hallucinate": true}}
```

## Hearsay Assertion Example
- `speech: state == .ready within load limit (6.2s)`
- `for event fixture: acceptedVocabulary == brief.vocabulary`
