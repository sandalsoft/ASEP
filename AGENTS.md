# ASEP Repository Maintainer Rules

## Atomic Change, Commit & Skill-Update Workflow (REQUIRED)

Whenever any change is made to this repository, execute the following steps atomically before finishing your response:

1. **Validate:** Run `python3 scripts/validate-skills.py` and confirm all checks and smoke tests pass.
2. **Commit:** Stage and commit the changes to git with a clear commit message.
3. **Update Installed Skills:** Immediately run `./scripts/link-skills.sh --copy` (so all detected local skill directories are updated and stamped with the new repo `commit` and per-skill `skill_commit` in both `.asep-managed` and each copied `SKILL.md`'s `metadata:` block).
4. **Push:** Push to `origin/master` when pushing is enabled so `install.sh` on other machines/projects can pull the updated commit immediately.
5. **Report:** At the end of your response, explicitly summarize:
   - What changes were made and committed (including the commit hash).
   - Which skill directories were updated and the exact `version`, `commit`, and `skill_commit` stamped onto the updated skill files.
