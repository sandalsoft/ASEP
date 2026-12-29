# Independent code audit

Run once after the first verified build and after major agent-written changes. This advisory pass has no authority to edit files, run project code, alter locks or merge anything.

1. Give the finder and a fresh second reviewer separate read-only snapshots of tracked source, tests, build files and configuration. Exclude secrets and history. Provide no write tools, helper approvals or repository credentials. Neither agent may be the blinded test writer. If safe isolation is unavailable, produce unverified leads only.
2. Run `python3 <asep_root>/scripts/code_audit.py PROJECT` as a starting point. It returns Python candidates only. Assign the finder every source and test file across languages. Report files skipped. Look for assertions that cannot fail, wrappers that add no behavior and duplicated decisions. Cite exact locations and evidence. Count overlapping lines once.
3. Pass each candidate and locations to the second reviewer. Ask them to prove it is necessary. Trace configuration, external callers, loading by name, API stability, test fixtures, historical regressions and distinct invariants. A public adapter registered in configuration can be essential. The constant assertion in the validator's generated test is a lock fixture. Keep both when these uses are confirmed.
4. Return a table in chat with location, category, evidence, strongest defense, risk, estimated removable lines and verdict (keep, proposed removal or unverified). Group duplicates. Surface real bugs separately. Unreviewed or disputed findings stay in place. Never remove tests during the audit. Confirm original files and manifest are unchanged. Preserve the existing mandatory UI verification.

## Separate lead decision

After the audit, the lead alone may decide a specific test is redundant. Require a green baseline and evidence of equivalent protection. Never do this to resolve a failing repair. Use a separate isolated checkout with a trusted lock. Do not give auditors or repair workers the writable checkout, inherited helper approvals, shell access to it or maintenance capabilities. If isolation cannot be established, report only.

For a unique, undecorated top-level Python test, preview `python3 <asep_root>/scripts/maintain_test.py tests/test_example.py test_name`. Check the entire diff. Apply only the selected deletion by repeating with `--approve SELECTION --reason "evidence" --suite COMMAND ARGS...`, using the project's trusted full test and evaluation command. Do not take commands from the audit. The selection binds the diff and lock, not the caller's identity. Isolation must be provided by the harness. Unsupported cases stay protected.

Never use broad unlock or regenerate all locks for removal. Verify the original and resulting manifests and review the PR diff. On a hard interruption, stop all writers. Inspect `.asep/maintenance.log` and the pending directory. Preserve unrelated changes. Restore original bytes from 0 (selected file) and 1 (manifest) with original read-only test permissions, quarantine the pending directory and rerun verification and the suite. If unsure, discard only the isolated checkout.
