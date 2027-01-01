#!/usr/bin/env python3
"""
ASEP UI Anti-Slop Static Scanner & Design Guardrail (`asep-ui-audit`)

Zero-dependency mechanical scanner enforcing the "Motivated Move" (Filmmaker's Rulebook)
across Stage 7 and Stage 8 UI builds (Web HTML/JSX/TSX/Vue/Svelte/CSS, SwiftUI, Flutter,
Compose, Qt/Tkinter). Auto-skips cleanly (`exit 0`) when no UI surface exists.

Detects the 8 canonical LLM UI code smells:
  UI-SMELL-01: Monospace "Eyebrows" & Tactical Furniture (`01 // OVERVIEW — ACTIVE`)
  UI-SMELL-02: Context Leakage in User-Facing Copy ("100% Client-Side", "Built with React")
  UI-SMELL-03: Pulsing Badges & Fake Telemetry (`animate-ping` + `SYSTEM READY` / `LIVE` / `ONLINE`)
  UI-SMELL-04: Generic Purple / Aurora Monoculture (`#6366f1`, `#8b5cf6`, indigo-to-purple gradients, blur blobs)
  UI-SMELL-05: "Fingernail" Cards & Card Inception (3+ nested card wrappers or rigid card grids)
  UI-SMELL-06: Emoji & Icon Over-Decoration (decorative emojis in UI headings, nav, buttons, labels)
  UI-SMELL-07: Performative Marketing Copy ("Supercharge", "Unleash", "Elevate", "It's not just a X — it's...")
  UI-SMELL-08: Second-Order "Tasteful AI" Indie-Hacker Trap (`#FBF9F5` oatmeal + Fraunces/Playfair + JetBrains Mono + terracotta)

Escape hatch for intentional brand choices:
  - Explicit brand tokens declared in `/specs/01_constraints.yaml` or `/specs/04_architecture.md`
    (e.g., `brand_accent: "#6366f1"` or `allow_emojis: true`) automatically whitelist matching checks.
  - Line-level inline suppression with explicit motivation: `asep-ui-ignore: UI-SMELL-04 (brand palette)`
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

UI_EXTENSIONS: Set[str] = {
    ".tsx",
    ".jsx",
    ".html",
    ".htm",
    ".vue",
    ".svelte",
    ".astro",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".swift",
    ".dart",
    ".kt",
}

STYLE_ONLY_EXTENSIONS: Set[str] = {".css", ".scss", ".sass", ".less"}

# JS/TS/Py files are scanned only if they reside in UI directories or import UI frameworks
CONDITIONAL_UI_EXTENSIONS: Set[str] = {".ts", ".js", ".mjs", ".py"}
UI_DIR_NAMES: Set[str] = {
    "ui",
    "views",
    "pages",
    "components",
    "screens",
    "frontend",
    "web",
    "client",
    "templates",
    "app",
}
UI_FRAMEWORK_IMPORT_RE = re.compile(
    r"(?:\bfrom\s+['\"](?:react|preact|solid-js|vue|svelte|next/|@mui|lucide-react|tkinter|PyQt|PySide| textual|streamlit|gradio)|\bimport\s+SwiftUI\b|\bimport\s+androidx\.compose\b)",
    re.MULTILINE,
)

EXCLUDED_DIRS: Set[str] = {
    ".git",
    ".asep",
    "node_modules",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".svelte-kit",
    "coverage",
    "__pycache__",
    ".venv",
    "venv",
    "target",
    ".build",
    "tests",
    "test",
    "__tests__",
    "evals",
    "specs",
    "contracts",
    "logs",
}

EXCLUDED_FILE_SUFFIXES: Tuple[str, ...] = (
    ".test.tsx",
    ".test.jsx",
    ".test.ts",
    ".test.js",
    ".spec.tsx",
    ".spec.jsx",
    ".spec.ts",
    ".spec.js",
    ".stories.tsx",
    ".stories.jsx",
    ".d.ts",
    ".min.js",
    ".min.css",
)

INLINE_IGNORE_RE = re.compile(
    r"asep-ui-ignore:\s*(UI-SMELL-\d{2}|ALL)(?:\s*\(([^)]+)\)|\s+-\s+(.+))?",
    re.IGNORECASE,
)

# --- Smell 01: Monospace Eyebrows & Tactical Furniture ---
SMELL_01_TACTICAL_TEXT_RE = re.compile(
    r"""(?x)
    (?:
        (?://\s*)?\b0[1-9]\s*(?:—|--|//|/)\s*[A-Z][A-Z0-9\s_/-]{3,}
        |
        //\s*(?:SYSTEM\s+STATUS|MODULE|SECTION|ACTIVE|CONFIG(?:URATION)?\s+MODULE|TELEMETRY|OVERVIEW)\b[A-Z0-9\s:|—-]*
        |
        \b[A-Z]{3,}(?:\s+[A-Z]{2,})*\s*//\s*(?:ACTIVE|OPTIMAL|ONLINE|READY|[0-9]+\s+UNITS)\b
    )
    """
)
SMELL_01_EYEBROW_CLASS_RE = re.compile(
    r"""class(?:Name)?\s*=\s*["'`][^"'`]*\bfont-mono\b[^"'`]*\buppercase\b[^"'`]*\btracking-(?:widest|wider|\[0\.[1-9][0-9]*em\])[^"'`]*["'`]"""
    r"""|class(?:Name)?\s*=\s*["'`][^"'`]*\buppercase\b[^"'`]*\btracking-(?:widest|wider|\[0\.[1-9][0-9]*em\])[^"'`]*\bfont-mono\b[^"'`]*["'`]"""
)

# --- Smell 02: Context Leakage in User-Facing Copy ---
SMELL_02_LEAKAGE_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"""[>"'`]\s*(?:100%\s+)?(?:All\s+(?:files?|data)\s+(?:are\s+|is\s+)?)?(?:processed|runs?|executed)\s+(?:100%\s+)?(?:locally|client-side|in[- ]browser)\b""",
            re.IGNORECASE,
        ),
        "Architecture/prompt context leaked into UI copy ('processed client-side / locally in browser')",
    ),
    (
        re.compile(
            r"""[>"'`]\s*(?:Built|Powered|Crafted|Written)\s+(?:with|in|from)\s+(?:React|Next\.?js|Vite|Tailwind|TypeScript|WebAssembly|WASM|Rust|SwiftUI|SQLite|FastAPI|Hugo|Neovim|Hooks|Modern\s+(?:React|Web))\b""",
            re.IGNORECASE,
        ),
        "Tech-stack self-narration in user-facing UI ('Built/Powered with <framework>')",
    ),
    (
        re.compile(
            r"""[>"'`]\s*(?:100%\s+)?(?:Zero[- ]backend|No\s+mocks?,?\s+real\s+services|Real\s+services,?\s+no\s+mocks?|Client-Side\s+(?:WebAssembly|WASM)(?:\s+Processing)?|Local-First\s+SQLite\s+Engine|Stateless\s+Edge\s+Architecture)\b""",
            re.IGNORECASE,
        ),
        "Internal engineering constraint plastered onto user-facing UI header/badge",
    ),
]

# --- Smell 03: Pulsing Badges & Fake Telemetry ---
SMELL_03_FAKE_TELEMETRY_LABEL_RE = re.compile(
    r"""[>"'`]\s*(?:●\s*)?(?:SYSTEM\s+(?:READY|OPTIMAL|ONLINE|ACTIVE|NOMINAL)|ALL\s+SYSTEMS\s+(?:OPERATIONAL|NOMINAL)|ENGINE\s+READY|TELEMETRY\s+ACTIVE|LIVE\s+SYNC\s+ACTIVE)\s*[<"'`]"""
)
SMELL_03_PULSE_CLASS_RE = re.compile(r"\banimate-(?:ping|pulse)\b")
SMELL_03_STATIC_STATUS_NEAR_PULSE_RE = re.compile(
    r"\b(?:SYSTEM\s+(?:READY|ONLINE|OPTIMAL|ACTIVE)|ONLINE|ACTIVE|LIVE|VERIFIED|SYNCED|READY)\b"
)

# --- Smell 04: Generic Purple / Aurora Monoculture ---
SMELL_04_PURPLE_HEX_RE = re.compile(r"#(?:6366f1|8b5cf6|7c3aed|a855f7|4f46e5)\b", re.IGNORECASE)
SMELL_04_TAILWIND_INDIGO_VIOLET_GRADIENT_RE = re.compile(
    r"\bfrom-(?:indigo|violet|purple)-[4567]00\b[^\n\"'`]{0,80}\b(?:via|to)-(?:indigo|violet|purple|fuchsia|pink)-[4567]00\b"
)
SMELL_04_AURORA_BLOB_RE = re.compile(
    r"""class(?:Name)?\s*=\s*["'`][^"'`]*\bblur-(?:3xl|2xl|\[\d{2,3}px\])[^"'`]*\b(?:bg-(?:indigo|violet|purple|fuchsia)|from-(?:indigo|violet|purple))[^"'`]*["'`]"""
    r"""|class(?:Name)?\s*=\s*["'`][^"'`]*\b(?:bg-(?:indigo|violet|purple|fuchsia)|from-(?:indigo|violet|purple))[^"'`]*\bblur-(?:3xl|2xl|\[\d{2,3}px\])[^"'`]*["'`]"""
)

# --- Smell 05: Fingernail Cards & Card Inception ---
SMELL_05_TAILWIND_CARD_RE = re.compile(
    r"""class(?:Name)?\s*=\s*["'`][^"'`]*\brounded-(?:xl|2xl|3xl)\b[^"'`]*\bborder\b[^"'`]*\bshadow(?:-(?:sm|md|lg|xl))?\b[^"'`]*["'`]"""
    r"""|class(?:Name)?\s*=\s*["'`][^"'`]*\bborder\b[^"'`]*\brounded-(?:xl|2xl|3xl)\b[^"'`]*\bshadow(?:-(?:sm|md|lg|xl))?\b[^"'`]*["'`]"""
)
SMELL_05_RIGID_AUTO_GRID_RE = re.compile(
    r"repeat\(\s*auto-(?:fit|fill)\s*,\s*minmax\(\s*2[4-9]0px\s*,\s*1fr\s*\)\s*\)"
)
SMELL_05_FINGERNAIL_TAB_RE = re.compile(
    r"""class(?:Name)?\s*=\s*["'`][^"'`]*\b-top-[234]\b[^"'`]*\brounded-full\b[^"'`]*\bpx-[234]\b[^"'`]*["'`]"""
)

# --- Smell 06: Emoji & Icon Over-Decoration ---
DECORATIVE_EMOJI_CHAR_CLASS = (
    "\U0001F680"  # 🚀
    "\u2728"      # ✨
    "\U0001F4A1"  # 💡
    "\U0001F525"  # 🔥
    "\u26A1"      # ⚡
    "\U0001F3AF"  # 🎯
    "\U0001F31F"  # 🌟
    "\U0001F48E"  # 💎
    "\U0001F9E0"  # 🧠
    "\U0001F6E1"  # 🛡️
    "\U0001F4CA"  # 📊
    "\U0001F4C8"  # 📈
    "\U0001F389"  # 🎉
    "\U0001F50D"  # 🔍
    "\u2699"      # ⚙️
)
SMELL_06_HEADING_BUTTON_EMOJI_RE = re.compile(
    rf"""(?:<(?:h[1-6]|button|a|label|nav|th|span|Badge)\b[^>]*>\s*[{DECORATIVE_EMOJI_CHAR_CLASS}]"""
    rf"""|(?:title|label|heading|placeholder|cta)\s*[:=]\s*["'`]\s*[{DECORATIVE_EMOJI_CHAR_CLASS}]"""
    rf"""|\b(?:Text|Button|Label)\(\s*["'][{DECORATIVE_EMOJI_CHAR_CLASS}])"""
)
SMELL_06_ANY_DECORATIVE_EMOJI_RE = re.compile(rf"[{DECORATIVE_EMOJI_CHAR_CLASS}]")

# --- Smell 07: Performative Marketing Copy ("Study-Group Slop") ---
SMELL_07_BUZZWORD_COPY_RE = re.compile(
    r"""[>"'`]\s*(?:Supercharge|Unleash|Elevate|Revolutionize|Streamline|Empower|Unlock\s+the\s+(?:power|full\s+potential)|Transform\s+the\s+way\s+you|Experience\s+the\s+(?:power|future)\s+of|Next-generation)\b[^<"'`\n]{3,120}[<"'`]"""
)
SMELL_07_NOT_JUST_FORMULA_RE = re.compile(
    r"""\bIt['’]s\s+not\s+just\s+(?:a|an)\s+[a-zA-Z0-9\s-]{2,30}\s*(?:—|--|-|,)\s*it['’]s\s+(?:your|a|the)\b""",
    re.IGNORECASE,
)
SMELL_07_COMMAND_CENTER_RE = re.compile(
    r"""[>"'`][^<"'`\n]{0,60}\byour\s+(?:personal\s+|all-in-one\s+|intelligent\s+)?command\s+center\b[^<"'`\n]{0,60}[<"'`]""",
    re.IGNORECASE,
)

# --- Smell 08: Second-Order "Tasteful AI" Indie-Hacker Trap ---
SMELL_08_OATMEAL_BG_RE = re.compile(r"#(?:fbf9f5|faf8f5|f9f6f0|f7f4ed)\b", re.IGNORECASE)
SMELL_08_EDITORIAL_SERIF_RE = re.compile(r"\b(?:Fraunces|Playfair\s+Display|Cormorant(?:\s+Garamond)?|Instrument\s+Serif)\b", re.IGNORECASE)
SMELL_08_MONO_PAIR_RE = re.compile(r"\b(?:JetBrains\s+Mono|Space\s+Mono|IBM\s+Plex\s+Mono)\b", re.IGNORECASE)
SMELL_08_TERRACOTTA_SAGE_RE = re.compile(r"#(?:c86d51|c26d53|d97757|e07a5f|7d9b76|8da47e)\b", re.IGNORECASE)


@dataclass
class Finding:
    rule_id: str
    severity: str  # "ERROR" | "WARN"
    file: str
    line: int
    title: str
    evidence: str
    remediation: str


@dataclass
class SpecAllowances:
    allowed_rules: Set[str]
    allowed_hex_colors: Set[str]
    allow_purple: bool
    allow_emojis: bool
    allow_marketing_landing: bool


def load_spec_allowances(project: Path) -> SpecAllowances:
    """Inspect Stage 1/4 specs so explicit user/brand choices are honored without false positives."""
    allowed_rules: Set[str] = set()
    allowed_hex: Set[str] = set()
    allow_purple = False
    allow_emojis = False
    allow_marketing = False

    spec_candidates = [
        project / "specs" / "01_goal.yaml",
        project / "specs" / "01_constraints.yaml",
        project / "specs" / "04_architecture.md",
    ]
    combined = ""
    for sp in spec_candidates:
        if sp.is_file():
            combined += "\n" + sp.read_text(encoding="utf-8", errors="replace")

    if combined:
        for m in re.finditer(r"asep-ui-allow:\s*(UI-SMELL-\d{2})", combined, re.IGNORECASE):
            allowed_rules.add(m.group(1).upper())
        for m in re.finditer(
            r"(?:brand_(?:color|accent|primary)|accent_color|primary_color)\s*[:=]\s*['\"]?(#[0-9a-fA-F]{6})\b",
            combined,
            re.IGNORECASE,
        ):
            hx = m.group(1).lower()
            allowed_hex.add(hx)
            if hx in {"#6366f1", "#8b5cf6", "#7c3aed", "#a855f7", "#4f46e5"}:
                allow_purple = True
        if re.search(r"brand_palette\s*[:=].*\b(?:purple|indigo|violet)\b", combined, re.IGNORECASE):
            allow_purple = True
        if re.search(r"allow_ui_emojis\s*[:=]\s*true\b", combined, re.IGNORECASE):
            allow_emojis = True
        if re.search(r"surface_type\s*[:=]\s*['\"]?marketing_landing_page\b", combined, re.IGNORECASE):
            allow_marketing = True

    return SpecAllowances(
        allowed_rules=allowed_rules,
        allowed_hex_colors=allowed_hex,
        allow_purple=allow_purple,
        allow_emojis=allow_emojis,
        allow_marketing_landing=allow_marketing,
    )


def spec_declares_non_ui(project: Path) -> bool:
    """Return True if Stage 1 specs explicitly mark the project as headless/CLI/API-only AND no UI files exist."""
    goal_file = project / "specs" / "01_goal.yaml"
    if not goal_file.is_file():
        return False
    text = goal_file.read_text(encoding="utf-8", errors="replace")
    return bool(re.search(r"surface\s*:\s*['\"]?(?:cli|headless|api_only|daemon|library)['\"]?\s*$", text, re.MULTILINE | re.IGNORECASE))


def discover_ui_files(project: Path, scan_roots: Optional[Sequence[str]] = None) -> List[Path]:
    roots: List[Path] = []
    if scan_roots:
        for r in scan_roots:
            p = (project / r).resolve()
            if p.exists():
                roots.append(p)
    else:
        for candidate in ("src", "app", "ui", "frontend", "web", "client", "pages", "components", "views", "public"):
            p = project / candidate
            if p.exists():
                roots.append(p)
        if not roots:
            roots.append(project)

    discovered: List[Path] = []
    seen: Set[Path] = set()

    def consider_file(fpath: Path) -> None:
        resolved = fpath.resolve()
        if resolved in seen or fpath.is_symlink():
            return
        name_lower = fpath.name.lower()
        if any(name_lower.endswith(sfx) for sfx in EXCLUDED_FILE_SUFFIXES):
            return
        ext = fpath.suffix.lower()
        if ext in UI_EXTENSIONS:
            seen.add(resolved)
            discovered.append(fpath)
            return
        if ext in CONDITIONAL_UI_EXTENSIONS:
            rel_parts = {part.lower() for part in fpath.relative_to(project).parts[:-1]}
            head = fpath.read_text(encoding="utf-8", errors="replace")[:8192]
            if (rel_parts & UI_DIR_NAMES) or UI_FRAMEWORK_IMPORT_RE.search(head):
                seen.add(resolved)
                discovered.append(fpath)

    # Also check root index.html if scanning default roots
    if not scan_roots and (project / "index.html").is_file():
        consider_file(project / "index.html")

    def scan_error(error):
        raise error

    for root in roots:
        if root.is_file():
            consider_file(root)
            continue
        for dirpath, dirnames, filenames in os.walk(root, onerror=scan_error):
            dirnames[:] = sorted(
                d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".")
            )
            for fname in sorted(filenames):
                consider_file(Path(dirpath) / fname)

    return discovered


def is_line_ignored(lines: Sequence[str], idx: int, rule_id: str) -> bool:
    """Check current or immediately preceding line for `asep-ui-ignore: UI-SMELL-XX (<reason>)`."""
    for check_idx in (idx, idx - 1):
        if 0 <= check_idx < len(lines):
            for m in INLINE_IGNORE_RE.finditer(lines[check_idx]):
                target = m.group(1).upper()
                reason = (m.group(2) or m.group(3) or "").strip()
                # Require an explicit motivation reason so agents cannot blindly silence checks
                if reason and (target == "ALL" or target == rule_id):
                    return True
    return False


def snippet(line: str, limit: int = 110) -> str:
    s = " ".join(line.strip().split())
    return s if len(s) <= limit else s[: limit - 3] + "..."


def scan_file(
    fpath: Path,
    project: Path,
    allowances: SpecAllowances,
    full_evidence: bool = False,
) -> Tuple[List[Finding], Dict[str, Tuple[str, int]]]:
    findings: List[Finding] = []
    indie_signals: Dict[str, Tuple[str, int]] = {}
    rel_posix = fpath.relative_to(project).as_posix()
    ext = fpath.suffix.lower()
    is_style_only = ext in STYLE_ONLY_EXTENSIONS

    content = fpath.read_text(encoding="utf-8", errors="replace")

    lines = content.splitlines()

    def add_finding(rule_id: str, severity: str, line_idx: int, title: str, evidence_str: str, remediation: str) -> None:
        if rule_id in allowances.allowed_rules:
            return
        if is_line_ignored(lines, line_idx, rule_id):
            return
        findings.append(
            Finding(
                rule_id=rule_id,
                severity=severity,
                file=rel_posix,
                line=line_idx + 1,
                title=title,
                evidence=lines[line_idx].strip() if full_evidence else evidence_str,
                remediation=remediation,
            )
        )

    purple_hits_in_file = 0
    card_lines: List[int] = []
    emoji_cluster_count = 0
    first_emoji_line = 0

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("// ") and "0" not in stripped and "SYSTEM" not in stripped:
            # Keep scanning JSX/HTML text that may contain `// 01` or `// SYSTEM`, skip plain code comments
            pass

        is_code_comment = (
            stripped.startswith("#")
            or stripped.startswith("/*")
            or stripped.startswith("*")
            or (stripped.startswith("//") and not re.search(r"[<>\"'`]", line) and not SMELL_01_TACTICAL_TEXT_RE.search(stripped))
        )

        # --- UI-SMELL-01: Monospace Eyebrows & Tactical Furniture ---
        if not is_style_only:
            m01_text = SMELL_01_TACTICAL_TEXT_RE.search(line)
            if m01_text and (re.search(r"[<>\"'`]", line) or not stripped.startswith("//")):
                # Avoid flagging genuine code comments unless inside quotes or JSX tags
                if re.search(r"[<>\"'`]", line):
                    add_finding(
                        "UI-SMELL-01",
                        "ERROR",
                        idx,
                        "Monospace eyebrow / tactical furniture label",
                        snippet(line),
                        "Delete decorative '01 // MODULE' eyebrows; let the section heading speak for itself.",
                    )
            elif SMELL_01_EYEBROW_CLASS_RE.search(line):
                add_finding(
                    "UI-SMELL-01",
                    "WARN",
                    idx,
                    "Monospace uppercase tracked eyebrow class combo",
                    snippet(line),
                    "Reserve monospace uppercase labels for real serial numbers, SHAs, or terminal output—not section eyebrows.",
                )

        # --- UI-SMELL-02: Context Leakage in Copy & Headers ---
        if not is_style_only and not is_code_comment:
            for pat, desc in SMELL_02_LEAKAGE_PATTERNS:
                if pat.search(line):
                    add_finding(
                        "UI-SMELL-02",
                        "ERROR",
                        idx,
                        desc,
                        snippet(line),
                        "Remove architecture, build-tool, and prompt self-descriptions from user-facing copy.",
                    )
                    break

        # --- UI-SMELL-03: Pulsing Badges & Fake Telemetry ---
        if not is_style_only and not is_code_comment:
            if SMELL_03_FAKE_TELEMETRY_LABEL_RE.search(line):
                add_finding(
                    "UI-SMELL-03",
                    "ERROR",
                    idx,
                    "Fake telemetry / perpetual status badge",
                    snippet(line),
                    "Only show status badges for exceptional or non-default states (e.g., Offline, Syncing 3 items, Error).",
                )
            elif SMELL_03_PULSE_CLASS_RE.search(line):
                window = "\n".join(lines[max(0, idx - 2) : min(len(lines), idx + 4)])
                if SMELL_03_STATIC_STATUS_NEAR_PULSE_RE.search(window):
                    add_finding(
                        "UI-SMELL-03",
                        "ERROR",
                        idx,
                        "Pulsing radar dot attached to static/perpetual status label",
                        snippet(line),
                        "Never animate a badge unless an active in-flight background job is currently running.",
                    )

        # --- UI-SMELL-04: Generic Purple / Aurora Monoculture ---
        if not allowances.allow_purple and purple_hits_in_file < 2:
            if SMELL_04_AURORA_BLOB_RE.search(line):
                purple_hits_in_file += 1
                add_finding(
                    "UI-SMELL-04",
                    "ERROR",
                    idx,
                    "Blurred purple/indigo 'aurora' background blob",
                    snippet(line),
                    "Delete ambient aurora blur orbs; use clean neutral surfaces and deliberate hierarchy.",
                )
            elif SMELL_04_TAILWIND_INDIGO_VIOLET_GRADIENT_RE.search(line):
                purple_hits_in_file += 1
                add_finding(
                    "UI-SMELL-04",
                    "ERROR",
                    idx,
                    "Default LLM indigo/violet/purple diagonal gradient",
                    snippet(line),
                    "Replace generic indigo-to-purple gradients with a flat, high-contrast domain-appropriate accent.",
                )
            else:
                m_hex = SMELL_04_PURPLE_HEX_RE.search(line)
                if m_hex and m_hex.group(0).lower() not in allowances.allowed_hex_colors:
                    purple_hits_in_file += 1
                    add_finding(
                        "UI-SMELL-04",
                        "WARN",
                        idx,
                        f"Default LLM indigo/violet hex ({m_hex.group(0)}) without brand spec",
                        snippet(line),
                        "Choose a deliberate neutral + single domain accent in 04_architecture.md (or declare brand_accent to allow).",
                    )

        # --- UI-SMELL-05: Fingernail Cards & Card Inception ---
        if SMELL_05_FINGERNAIL_TAB_RE.search(line):
            add_finding(
                "UI-SMELL-05",
                "WARN",
                idx,
                "'Fingernail' notch/pill tab protruding from card top edge",
                snippet(line),
                "Remove decorative protruding card pills; use clean typographic hierarchy instead.",
            )
        if SMELL_05_TAILWIND_CARD_RE.search(line):
            card_lines.append(idx)
        if SMELL_05_RIGID_AUTO_GRID_RE.search(line) and len(card_lines) >= 2:
            add_finding(
                "UI-SMELL-05",
                "WARN",
                idx,
                "Rigid auto-fit card grid combined with repeated bordered card containers",
                snippet(line),
                "Make the primary workspace large and asymmetric; separate secondary sections with whitespace or dividers.",
            )

        # --- UI-SMELL-06: Emoji & Icon Over-Decoration ---
        if not allowances.allow_emojis and not is_style_only and not is_code_comment:
            if SMELL_06_HEADING_BUTTON_EMOJI_RE.search(line):
                add_finding(
                    "UI-SMELL-06",
                    "ERROR",
                    idx,
                    "Decorative emoji inside UI heading, button, link, or control label",
                    snippet(line),
                    "Ban emojis from UI headings and controls; use plain text or a consistent single-weight SVG icon set.",
                )
            else:
                emojis_found = SMELL_06_ANY_DECORATIVE_EMOJI_RE.findall(line)
                if emojis_found:
                    if emoji_cluster_count == 0:
                        first_emoji_line = idx
                    emoji_cluster_count += len(emojis_found)

        # --- UI-SMELL-07: Performative Marketing Copy ---
        if not allowances.allow_marketing_landing and not is_style_only and not is_code_comment:
            if SMELL_07_NOT_JUST_FORMULA_RE.search(line):
                add_finding(
                    "UI-SMELL-07",
                    "ERROR",
                    idx,
                    "Performative 'It's not just X — it's Y' LLM copy formula",
                    snippet(line),
                    "Write literal, humble copy describing what the user can do on this screen.",
                )
            elif SMELL_07_COMMAND_CENTER_RE.search(line):
                add_finding(
                    "UI-SMELL-07",
                    "ERROR",
                    idx,
                    "Performative 'your command center' dashboard cliché",
                    snippet(line),
                    "Replace startup-slogan headers with literal page nouns (e.g., 'Projects', 'Receipts', 'Open Tasks').",
                )
            elif SMELL_07_BUZZWORD_COPY_RE.search(line):
                add_finding(
                    "UI-SMELL-07",
                    "ERROR",
                    idx,
                    "Performative startup-marketing verb in UI copy",
                    snippet(line),
                    "Replace 'Supercharge / Unleash / Elevate / Streamline / Empower' with concrete nouns and verbs.",
                )

        # --- UI-SMELL-08: Second-Order "Tasteful AI" Indie-Hacker Trap (collect signals) ---
        if "oatmeal_bg" not in indie_signals and SMELL_08_OATMEAL_BG_RE.search(line):
            indie_signals["oatmeal_bg"] = (rel_posix, idx + 1)
        if "editorial_serif" not in indie_signals and SMELL_08_EDITORIAL_SERIF_RE.search(line):
            indie_signals["editorial_serif"] = (rel_posix, idx + 1)
        if "mono_pair" not in indie_signals and SMELL_08_MONO_PAIR_RE.search(line):
            indie_signals["mono_pair"] = (rel_posix, idx + 1)
        if "terracotta_sage" not in indie_signals and SMELL_08_TERRACOTTA_SAGE_RE.search(line):
            indie_signals["terracotta_sage"] = (rel_posix, idx + 1)

    # Post-file aggregate check for UI-SMELL-05 (Card Inception / excessive card wrapping)
    if len(card_lines) >= 6:
        add_finding(
            "UI-SMELL-05",
            "WARN",
            card_lines[0],
            f"Card over-containerization ({len(card_lines)} bordered/rounded/shadowed card wrappers in one file)",
            snippet(lines[card_lines[0]]),
            "Avoid wrapping every datum in a bordered card; use whitespace, typographic scale, and subtle divider rules.",
        )
    else:
        # Check tight nesting: 3 bordered card containers opened within 18 lines
        for i in range(len(card_lines) - 2):
            if card_lines[i + 2] - card_lines[i] <= 18:
                add_finding(
                    "UI-SMELL-05",
                    "ERROR",
                    card_lines[i],
                    "Card inception (3 bordered/rounded/shadowed card wrappers nested within 18 lines)",
                    snippet(lines[card_lines[i]]),
                    "Flatten nested cards-inside-cards; reserve bordered containers for top-level groupings only.",
                )
                break

    # Post-file aggregate check for UI-SMELL-06 (3+ decorative emojis scattered in a UI file)
    if not allowances.allow_emojis and emoji_cluster_count >= 3:
        add_finding(
            "UI-SMELL-06",
            "ERROR",
            first_emoji_line,
            f"Emoji over-decoration ({emoji_cluster_count} decorative emojis in UI component)",
            snippet(lines[first_emoji_line]),
            "Remove decorative emojis (🚀, ✨, 💡, 🔥, ⚡) from UI components; use clean SVG icons only where functional.",
        )

    return findings, indie_signals


def audit_project(
    project: Path,
    strict_warnings: bool = False,
    scan_roots: Optional[Sequence[str]] = None,
    *,
    snapshot: bool = False,
    baseline: Optional[dict] = None,
) -> Tuple[int, dict]:
    allowances = load_spec_allowances(project)
    # Include nested packages even when a conventional top-level UI root exists.
    comparing = snapshot or baseline is not None
    ui_files = discover_ui_files(project, scan_roots=["."] if comparing else scan_roots)
    if comparing:
        # Keep the rules and scan coverage stable across the two complete scans.
        policy = json.dumps(asdict(allowances), default=sorted, sort_keys=True)
        record = {
            "policy": hashlib.sha256(Path(__file__).read_bytes() + policy.encode()).hexdigest(),
            "paths": sorted(p.relative_to(project).as_posix() for p in ui_files),
            "findings": [],
        }
        if baseline is not None:
            if record["policy"] != baseline["policy"]:
                sys.exit("UI scanner or allowances changed. Review the baseline before continuing.")
            missing = set(baseline["paths"]) - set(record["paths"])
            if missing:
                sys.exit("Lost UI scan coverage for " + ", ".join(sorted(missing)))

    if not ui_files:
        reason = (
            "headless/CLI/API surface declared in specs"
            if spec_declares_non_ui(project)
            else "no UI source files detected"
        )
        summary = {
            "status": "SKIPPED_NO_UI",
            "reason": reason,
            "scanned_files": 0,
            "error_count": 0,
            "warning_count": 0,
            "findings": [],
        }
        if snapshot:
            summary["baseline"] = record
        return 0, summary

    all_findings: List[Finding] = []
    project_indie_signals: Dict[str, Tuple[str, int]] = {}

    for fpath in ui_files:
        file_findings, file_signals = scan_file(fpath, project, allowances, comparing)
        all_findings.extend(file_findings)
        for k, v in file_signals.items():
            project_indie_signals.setdefault(k, v)

    # Project-wide check for UI-SMELL-08: Second-Order "Tasteful AI" Trap
    # Fires only when >=3 of the 4 signature indie-hacker tokens co-occur (oatmeal + editorial serif + JetBrains Mono + terracotta/sage)
    if (
        "UI-SMELL-08" not in allowances.allowed_rules
        and "oatmeal_bg" in project_indie_signals
        and "editorial_serif" in project_indie_signals
        and len(project_indie_signals) >= 3
    ):
        anchor_file, anchor_line = project_indie_signals["editorial_serif"]
        matched_parts = ", ".join(sorted(project_indie_signals.keys()))
        all_findings.append(
            Finding(
                rule_id="UI-SMELL-08",
                severity="WARN",
                file=anchor_file,
                line=anchor_line,
                title=f"Second-order 'Tasteful AI' indie-hacker stereotype ({matched_parts})",
                evidence="Co-occurrence of oatmeal cream (#FBF9F5) + Fraunces/Playfair serif + mono eyebrows/terracotta",
                remediation="Match typography and palette to the actual problem domain rather than defaulting to editorial-serif oatmeal.",
            )
        )

    existing = []
    if comparing:
        # Ignore line numbers. Consume each prior occurrence at most once.
        prior = Counter(baseline["findings"] if baseline is not None else [])
        current = []
        for finding in all_findings:
            identity = [finding.file, finding.rule_id, finding.severity, finding.title, finding.evidence]
            key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
            record["findings"].append(key)
            if prior[key] and not strict_warnings:
                prior[key] -= 1
                existing.append(asdict(finding))
            else:
                current.append(finding)
        all_findings = current

    errors = [f for f in all_findings if f.severity == "ERROR"]
    warnings = [f for f in all_findings if f.severity == "WARN"]

    failed = len(errors) > 0 or (strict_warnings and len(warnings) > 0)
    status = "FAIL" if failed else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    summary = {
        "status": status,
        "scanned_files": len(ui_files),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "findings": [asdict(f) for f in all_findings],
    }
    if snapshot:
        summary["baseline"] = record
    if existing:
        summary["existing"] = existing
    return (1 if failed else 0), summary


def format_human_report(summary: dict) -> str:
    status = summary["status"]
    if status == "SKIPPED_NO_UI":
        return f"[SKIP] UI smell audit skipped ({summary['reason']})."

    lines: List[str] = []
    for item in summary.get("existing", []):
        lines.append(f"[EXISTING] {item['rule_id']} {item['file']}:{item['line']} — {item['title']}")
    scanned = summary["scanned_files"]
    err_n = summary["error_count"]
    warn_n = summary["warning_count"]

    if status == "PASS":
        if lines:
            return "\n".join(lines + [f"[PASS] No new UI findings across {scanned} UI file(s)."])
        return f"[PASS] UI anti-slop audit clean across {scanned} UI file(s) (0 smells detected)."

    header_tag = "[UI_SMELL_DETECTED]" if status == "FAIL" else "[UI_SMELL_WARN]"
    lines.append(
        f"{header_tag} Audited {scanned} UI file(s): {err_n} blocking smell(s), {warn_n} warning(s)."
    )
    for item in summary["findings"]:
        lines.append(
            f"  - [{item['severity']}] {item['rule_id']} {item['file']}:{item['line']} — {item['title']}"
        )
        lines.append(f"      Evidence: {snippet(item['evidence'])}")
        lines.append(f"      Fix:      {item['remediation']}")
    if status == "FAIL":
        lines.append(
            "  Note: Every pixel and word must be motivated. Fix the smells above (or declare intentional brand tokens in specs/04_architecture.md)."
        )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="asep-ui-audit",
        description="Static detector for the 8 canonical LLM UI code smells ('The Motivated Move' guardrail).",
    )
    parser.add_argument(
        "--project",
        default=".",
        help="Target project directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--paths",
        nargs="*",
        default=None,
        help="Optional relative subdirectories or files within --project to audit.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat WARN-level design smells (e.g., unmotivated purple hexes, card density) as exit-1 failures.",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Emit machine-readable JSON report.",
    )
    args = parser.parse_args(argv)

    project = Path(args.project).resolve()
    if not project.exists():
        print(f"[FAIL] Project path does not exist: {project}", file=sys.stderr)
        return 1

    exit_code, summary = audit_project(
        project=project,
        strict_warnings=args.strict,
        scan_roots=args.paths,
    )

    if args.as_json:
        print(json.dumps(summary, indent=2))
    else:
        stream = sys.stderr if exit_code != 0 else sys.stdout
        print(format_human_report(summary), file=stream)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
