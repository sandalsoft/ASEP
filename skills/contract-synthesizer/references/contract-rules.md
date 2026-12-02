# Contract Synthesis Rules & Reference Pattern

## Checklist
- [ ] All shared cross-track value types/schemas isolated in leaf contract module
- [ ] Every public protocol/interface/abstract stub maps to a capability in `02_capabilities.yaml`
- [ ] Every failure mode in `03_business_logic/*.ears.md` maps to a typed error case or exception class
- [ ] Telemetry events from `04_telemetry_schema.yaml` represented as strongly-typed structs or validated schemas
- [ ] Zero executable implementation logic inside `/contracts/*`
- [ ] Native compiler, gradual type-checker (`pyright`/`mypy`, `tsc --checkJs`), or standalone schema check exits 0 on `/contracts/*` alone

## Statically-Typed Reference (`RadarTypes.swift`)
```swift
import Foundation

public struct Utterance: Sendable, Equatable, Codable {
    public let id: UUID
    public let text: String
    public let timestamp: Date
}

public struct TopicBrief: Sendable, Equatable, Codable {
    public let id: UUID
    public let title: String
    public let vocabulary: [String]
    public let confidence: Double
}

public enum SpeechEngineState: Sendable, Equatable {
    case idle
    case loading
    case ready
    case failed(SpeechEngineError)
}

public protocol SpeechRecognizerProtocol: Sendable {
    var state: SpeechEngineState { get async }
    var acceptedVocabulary: [String] { get async }
    func load(brief: TopicBrief?) async throws
}
```

## Dynamically / Weakly-Typed References

### Python (`typing.Protocol` + `Pydantic`, verified via `pyright` / `mypy --strict`)
```python
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class TopicBrief(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    id: UUID
    title: str
    vocabulary: tuple[str, ...]
    confidence: float = Field(ge=0.0, le=1.0)

class SpeechEngineError(Exception):
    """Base contract error mapped from 03_business_logic."""

class SpeechRecognizerProtocol(Protocol):
    @property
    def state(self) -> Literal["idle", "loading", "ready", "failed"]: ...
    async def load(self, brief: TopicBrief | None) -> None: ...
```

### JavaScript (`Zod` runtime schemas + `JSDoc`, verified via `tsc --allowJs --checkJs --noEmit`)
```javascript
// @ts-check
import { z } from "zod";

export const TopicBriefSchema = z.object({
  id: z.string().uuid(),
  title: z.string().min(1),
  vocabulary: z.array(z.string()).readonly(),
  confidence: z.number().min(0).max(1),
}).readonly();

/** @typedef {z.infer<typeof TopicBriefSchema>} TopicBrief */

/**
 * @interface SpeechRecognizerContract
 * @property {() => Promise<"idle" | "loading" | "ready" | "failed">} getState
 * @property {(brief: TopicBrief | null) => Promise<void>} load
 */
```
