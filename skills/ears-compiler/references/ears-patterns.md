# Canonical EARS Patterns

1. **Ubiquitous:**
   `THE <system/component> SHALL <response>.`
2. **Event-Driven:**
   `WHEN <trigger>, THE <system/component> SHALL <response> [WITHIN <bound>].`
3. **State-Driven:**
   `WHILE <precondition/state>, THE <system/component> SHALL <response>.`
4. **Unwanted Behavior (Fault/Error):**
   `IF <fault/unwanted condition>, THEN THE <system/component> SHALL <fallback response>.`
5. **Optional Feature:**
   `WHERE <feature is enabled>, THE <system/component> SHALL <response>.`

## Hearsay Example
- **ID:** `REQ-PRES-001`
- **EARS:** `WHEN a live conversation Utterance matches a ConnectedSource topic above confidence threshold, THE Presentation layer SHALL visually highlight the matched TopicBrief chip WITHIN 2000ms without stealing active window focus.`
- **Acceptance Skeleton:**
  - `GIVEN` an active `Session` and another macOS app currently holds keyboard focus
  - `WHEN` a live `Utterance` matches a `ConnectedSource` topic with score >= threshold
  - `THEN` the matched `TopicBrief` chip highlights within 2000ms AND active window focus remains unchanged
