# Audio dependency CI observations — 2026-12-10

Snapshot: main fb67e408793e0115967ffe2d0020ad4161b7c128; workflow .github/workflows/autopilot.yml, blob 2b739881ec5ed99e77b12424c904f2c4bbf930c6.

Five observed jobs used the same Ubuntu runner image 20261129.29. The elapsed time below is the installation-step trap output, not exclusively transfer time.

| PR / attempt | Job ID | Step | Packages | Archives MB | Seconds | Result |
|---|---:|---|---:|---:|---:|---|
| #365 initial | 149536476353 | bwe-cpu | 87 | 62.8 | 847 | timed out |
| #365 initial | 149536476571 | verify | 92 | 64.2 | 29 | success |
| #365 integrated | 149547414748 | bwe-cpu | 87 | 62.8 | 34 | success |
| #366 integrated | 149555583449 | bwe-cpu | 87 | 62.8 | 17 | success |
| #367 initial | 149556332784 | bwe-cpu | 87 | 62.8 | 37 | success |

Successful median: 31.5 s; failed observation: 847 s (26.89 times that median). The sample is descriptive, not a controlled experiment or an estimate of failure probability. Same image and package counts do not guarantee identical network, mirror, package versions, runner load, or cache. The specific cause is not established.

The current workflow already performs availability checks, bounded apt retries and HTTP timeouts, a 14-minute installation limit, a SoXR capability check and a real audio conversion smoke test. Retain all mandatory test and release gates.

## Follow-up diagnostic acceptance criteria

- Record image version, job/run/attempt, install-step duration, apt update/download/install phase durations if available, package count, archive volume and actual failure messages.
- Distinguish observed network errors, package-manager errors and runner cancellation from unclassified installation timeouts.
- Compare equivalent successful test suites before and after any proposed change; do not infer whole-plugin acceleration from this sample.
- Preserve the audio conversion checks, full suite, and release compatibility requirements. Treat missing evidence as unknown.

References: [#365 initial](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/48653929094), [#365 integrated](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/48657001247), [#366 integrated](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/48659301722), [#367 initial](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/48659513840), [runner image](https://github.com/actions/runner-images/blob/ubuntu24/20261129.29/images/ubuntu/Ubuntu2404-Readme.md), [GitHub-hosted runners](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners).

Documentation only. No workflow, runtime, permission or package change.
