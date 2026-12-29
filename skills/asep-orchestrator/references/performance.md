# Measure performance after a verified build

1. Time clean and incremental builds, the full test suite, representative app work and a heavy case on a working baseline. Look at startup, rendering, storage, network and memory. Use the local wait report to check whether a slow tool actually holds up delivery. Report unavailable workloads and the reason. Do not assume a target speedup.
2. Give each promising change a separate branch and clean worktree. Use trusted workloads outside both trees. Review every command, including preparation, before execution. Never load commands from an untrusted PR. Pin tool versions, inputs, power mode, concurrency and cache state. Avoid simultaneous benchmarks. Separate cold setup from warm work. Include setup in the timed command when its cost matters.
3. Run `python3 <asep_root>/scripts/benchmark.py BASE_TREE FIX_TREE WORKLOADS.json`. The workload list uses argument arrays, for example
   ```json
   [{"name":"warm tests","prepare":["make","build"],"command":["make","test"],"uses_per_day":8,"risk":"low","timeout_s":600}]
   ```
   Preparation is optional and runs before each sample. Tool failures invalidate the comparison. Five trials alternate checkout order. Overlapping ranges are inconclusive. Include both commit IDs, settings, samples, absolute and percentage savings, frequency assumptions, regressions and risk in the PR. Rank independent fixes by risk then estimated time saved. Avoid double counting overlaps.
4. Keep only demonstrated wins. A low-risk agent-authored implementation fix may self-merge once protected tests, evaluations, UI, privacy, resource limits and CI pass and comments are resolved. Compare against the original trusted lock, including in worktrees. No auto-merge for missing material evidence, slower workloads, behavior changes, protected file changes, or existing human approval categories. Address review feedback and remeasure after rebasing or combining fixes. Merge only the verified head. Never bypass repository rules.
5. Report no gain if none survives. Revert shipped regressions with a new checked PR and measure again. Never delay the separate app monitoring decision on optional experiments.
