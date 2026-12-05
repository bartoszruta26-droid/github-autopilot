# Published commit CI verification (0.42.3)

The local runner deliberately does not push a commit. Its optional CI gate requires an independently published exact commit. For already-published work, use the separate read-only command below with an existing, authorized GitHub CLI configuration and an absolute executable path.

```sh
mkdir -m 700 /path/to/private-ci-state
python -m autopilot.ci_verify_cli \\
  --repo OWNER/REPO --ref refs/heads/FEATURE \\
  --head FULL_COMMIT_SHA --tree FULL_TREE_SHA \\
  --event pull_request --gh /usr/bin/gh \\
  --require WORKFLOW_ID:verify --require WORKFLOW_ID:bwe-cpu \\
  --state-dir /path/to/private-ci-state
```

Substitute actual, independently observed identities and job names. Exit 0 = exact required CI PASS, 2 = pending, 1 = non-pass (or rejected invocation). The default 32-minute deadline is recorded on first observation. For a pending checkpoint, repeat with the same scope and `--resume` (omit `--minutes`). The original deadline and check count are retained. The command never initiates publication, changes permissions, or schedules work. A terminal result is not replayed as a new verified result; use a new private state directory for a fresh observation. A real authenticated-host acceptance test is separate from mocked tests.

A pending result is not DONE. Do not retry by moving the source ref or weakening the required job inventory.
