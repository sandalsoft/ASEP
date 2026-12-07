# ASEP UI Craft & Anti-Slop Guardrails ("The Motivated Move")

> **Core Rule:** Every animation, gradient, border, badge, icon, and string in a UI exists solely to orient the user, communicate a real state change, or guide a primary action. If a flourish only announces that an LLM knew how to generate it, **delete it**.

Apply this rubric whenever an ASEP project includes a user-facing graphical interface (`web`, `desktop`, `mobile`, or `tui`—skip for pure headless/CLI/API tools).

---

## 1. The 8 Forbidden LLM UI Smells

| ID | Smell | Red Flag (BLOCKED / FAIL) | Required Craft Fix |
| :--- | :--- | :--- | :--- |
| **UI-SMELL-01** | **Monospace "Eyebrows" & Tactical Furniture** | Tiny uppercase tracked monospace labels above headers/cards (`01 — OVERVIEW // ACTIVE`, `// SYSTEM STATUS: OPTIMAL`, `font-mono uppercase tracking-widest`). | Remove the eyebrow. Let the section heading (`Project Settings`) speak for itself. Reserve monospace strictly for genuine code, SHAs, IDs, or terminal output. |
| **UI-SMELL-02** | **Context Leakage in Copy & Headers** | Explaining your backend, tech stack, or prompt constraints to end users (`"100% Client-Side WebAssembly"`, `"Built with React & SQLite"`, `"All files processed locally in your browser"`, `"Real services, no mocks"`). | Audit every string through the user's eyes. Describe the user's task and outcome—never the build tool, framework, or prompt history. |
| **UI-SMELL-03** | **Pulsing Badges & Fake Telemetry** | Pulsing green/blue radar dots (`animate-ping`, `animate-pulse`) or status pills (`SYSTEM READY`, `ONLINE`, `LIVE`, `VERIFIED`, `ACTIVE`) on static or perpetually normal states. | Show status badges **only** for dynamic, exceptional, or non-default states (`Offline`, `Syncing 3 items…`, `Error`). Never animate a badge unless an in-flight job is actively running. |
| **UI-SMELL-04** | **Generic Purple / Aurora Monoculture** | Unmotivated `#6366f1` / `#8b5cf6` indigo-violet buttons, `from-indigo-500 to-purple-600` diagonal gradients, and giant `blur-3xl` aurora background orbs. | Ground the palette in high-contrast neutrals plus **one** deliberate, domain-appropriate solid accent color declared in `04_architecture.md`. Prefer confident solid fills over gradients. |
| **UI-SMELL-05** | **"Fingernail" Cards & Card Inception** | Protruding pill tabs on card top edges, cards nested 3+ deep inside cards, or wrapping every metric in `rounded-xl border shadow-sm` inside a rigid `repeat(auto-fit, minmax(280px, 1fr))` grid. | Structure layouts with whitespace, typographic scale, and subtle divider lines. Make the primary workspace large and asymmetric; keep secondary metadata compact. |
| **UI-SMELL-06** | **Emoji & Icon Over-Decoration** | Emoji prefixes on headings, nav links, buttons, or feature bullets (`🚀 Fast`, `✨ Smart`, `💡 Tip`, `🔥 Live`). | Ban decorative emojis from UI headings, navigation, and controls. Use plain text or a single consistent monochrome SVG icon set (e.g., Lucide, Phosphor) where icons genuinely aid scanning. |
| **UI-SMELL-07** | **Performative Marketing Copy ("Study-Group Slop")** | Insecure startup landing-page prose inside product screens: verbs like `Supercharge`, `Unleash`, `Elevate`, `Empower`, `Streamline`, or formulas like `"It's not just a dashboard — it's your command center."` | Write literal, humble, functional nouns and verbs (`"Assign bugs and track progress"`, `"Projects"`, `"Split Receipt"`). Never repeat a button's label in a helper sentence beside it. |
| **UI-SMELL-08** | **Second-Order "Tasteful AI" Indie-Hacker Trap** | Over-correcting away from Tailwind purple into the clichéd editorial-indie preset: warm oatmeal cream (`#FBF9F5`) + `Fraunces`/`Playfair Display` serif + `JetBrains Mono` `//` headings + terracotta/sage accents—regardless of domain. | Match typography, density, and surface tone to the actual problem domain and platform conventions (e.g., dense crisp sans-serif for data/finance tools; native HIG materials on macOS/iOS). |

---

## 2. How ASEP Enforces Anti-Slop Across Stages

1. **Stage 1 (`socratic-interviewer` + `ears-compiler`):**
   - Silently derive `ui_craft_guardrails` inside `/specs/01_constraints.yaml` whenever the target surface has a GUI (never quiz the user on CSS tokens unless they volunteer brand colors).
2. **Stage 3 (`ears-compiler`):**
   - Ban performative marketing buzzwords (`Elevate`, `Supercharge`, `Unleash`, `Empower`, `Command Center`) and prompt-leakage copy inside EARS presentation rules and `GIVEN/WHEN/THEN` skeletons.
   - Require presentation state rules to suppress normal/idle badges and show indicators only during active transitions or faults.
3. **Stage 4 (`04_architecture.md` + `constraint-auditor`):**
   - Include a dedicated **`## UI Design System & Anti-Slop Contract`** section specifying:
     - **Domain-Matched Palette:** Neutral surface scale + 1 deliberate solid accent hex (forbidding default `#6366f1`/`#8b5cf6` aurora gradients and `#FBF9F5` oatmeal+Fraunces defaults unless explicitly requested by the user via `brand_accent: "#..."`).
     - **Typography & Hierarchy:** Max 2 font families; whitespace/dividers over nested bordered cards; asymmetric primary workspace.
     - **Copy & Iconography Policy:** Zero decorative emojis in UI controls/headings; literal task-focused microcopy; zero tech-stack leakage; no pulsing dots on static states.
4. **Stage 5 (`contract-synthesizer`) & Stage 6A (`cleanroom-adversary`):**
   - Model UI status indicators in `/contracts/*` as explicit transient/fault state enums (e.g., `idle | syncing(remaining: Int) | error(message)`—never static `"SYSTEM_READY"` badge constants).
   - Stage 6A component/UI tests assert absence of leaked internal identifiers, decorative emoji prefixes in headings/buttons, and fake telemetry pills.
5. **Stage 6B (`dag-planner`), Stage 7, & Stage 8 (`asep-gate.sh verify` / `asep-ui-audit.py`):**
   - UI implementation tracks in `06_plan_dag.yaml` explicitly task workers with passing `asep-ui-audit`.
   - `asep-gate.sh verify --project .` automatically runs `scripts/asep-ui-audit.py` and **blocks Stage 7 completion or Stage 8 Tier 1 auto-patches** (`exit 1`) if blocking LLM UI smells are detected.
