# Karakana Release Process

Release commands are local and draft-only.

## Check Readiness

```bash
karakana release check
karakana capacity check
karakana release check --full
```

The default release check is lightweight. Before `--full` starts validation,
evals and tests, it checks current headroom and writes a 4 KiB disposable probe
to each storage destination. It holds the run when measured capacity falls
below 2 GiB available memory, 2 GiB free temporary storage or 1 GiB free workspace
storage, or when a storage probe fails.

Use `karakana capacity check --json` to check the same conditions before another
costly local task. The command reports `ready`, `warning`, or `hold`. A hold
exits with code 2. On Linux it uses available memory and respects a smaller
visible cgroup v2 limit. The report also shows swap and CPU load when available.
On a host without readable memory counters, check memory separately.

If the temporary filesystem is the bottleneck, select an existing disk-backed
directory with `karakana capacity check --temp-dir PATH`. Set `TMPDIR` to that
directory for the Unix process that runs validation, then rerun the check.
Use the reported memory and storage measurements to decide if workload-specific
minimums should be higher. A small write checks immediate access and quota
errors. Capacity can change during execution, and the reported filesystem free
space can exceed a user's remaining quota. Use an approved cloud or CI run
when the local workload cannot fit safely.

## Draft Notes

```bash
karakana release notes --version 0.1.0
```

Release notes are generated from local evidence and must be reviewed before use.

## Checklist

```bash
karakana release checklist
```

## Manual Release

Tagging, package publishing, GitHub releases, pushing, and deployment are manual steps outside Karakana automation for this milestone.
