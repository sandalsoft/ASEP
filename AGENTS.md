# ASEP Repository Maintainer Rules

## Atomic Change, Commit & Skill-Update Workflow (REQUIRED)

Whenever any change is made to this repository, execute the following steps atomically before finishing your response:

1. **Validate:** Run `python3 scripts/validate-skills.py` and confirm all checks and smoke tests pass.
2. **Commit:** Stage and commit the changes to git with a clear commit message.
3. **Publish through a PR.** Push a topic branch and open a PR targeting master. Address review feedback. Agents may merge their own eligible fixes only after current ASEP validation succeeds on the up-to-date candidate. Match the checked head SHA when merging. Never bypass protection. Sync local master after merging.
4. **Update Installed Skills:**
   - If working in a separate clone, run `sh ./install.sh --no-approve` so `~/.asep`, `~/.local/bin`, and all detected local CLI/IDE skill directories stay synced.
   - If editing `~/.asep` directly, run `./scripts/link-skills.sh --copy`.
   - Either path stamps the new repo `commit` and per-skill `skill_commit` into `.asep-managed` and each copied `SKILL.md`'s `metadata:` block.
5. **Report:** At the end of your response, explicitly summarize:
   - What changes were made and committed (including the commit hash).
   - Which skill directories were updated and the exact `version`, `commit`, and `skill_commit` stamped onto the updated skill files.

## Interview Design Principles (Do Not Regress)

- **Native Q&A widget:** Always use the harness's **native Q&A widget**—keep questions crisp (`<= 15` words) and options concise (`5–12` words with the practical user outcome embedded) so they fit cleanly without truncation instead of falling back to verbose text menus.
- **High-impact human-judgment filter:** Only ask questions where different answers meaningfully change the app and two reasonable users would disagree. Skip obvious defaults (saving history, delete confirmations, flagging uncertain AI output) and anything already implied by the user's prompt.
- **Zero framework or technical leakage:** Never mention ASEP stage numbers, internal steps (`EARS`, `specs`, `contracts`, `DAG`, `Vendor B`, `telemetry`), or quiz the user on tech stack/architecture—if the user wants a specific stack, they will state it upfront; otherwise decide silently.

## Skill Version Stamping

- Never create extra "stamp commits" in git.
- Repo `commit` and per-skill `skill_commit` are stamped strictly at copy time by `scripts/link-skills.sh --copy` into `.asep-managed` and each copied `SKILL.md`'s `metadata:` block (full git history is cloned by `install.sh`).
