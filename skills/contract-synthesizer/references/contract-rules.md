# Contract Synthesis Rules & Reference Pattern

## Checklist
- [ ] All shared cross-track value types isolated in leaf contract module
- [ ] Every public protocol/interface maps to a capability in `02_capabilities.yaml`
- [ ] Every failure mode in `03_business_logic/*.ears.md` maps to a typed error case
- [ ] Telemetry events from `04_telemetry_schema.yaml` represented as strongly-typed structs
- [ ] Zero executable implementation logic inside `/contracts/*`
- [ ] Native compiler/type-checker exits 0 on `/contracts/*` alone

## Hearsay Reference (`RadarTypes.swift` Concept)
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
