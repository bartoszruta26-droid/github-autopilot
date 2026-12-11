# Historical PR reconciliation — 2026-12-10

Snapshot: main 80f441e278538279e3ca5275ed97efc7cdb07a87, tree 5841be004f29d755c4307b351d68168aecd4f462. This is a read-only classification of complete, non-truncated Git leaf inventories (path, mode, type, blob SHA) relative to each PR's merge base. It is not a semantic acceptance, a release, a new execution policy, or permission to apply changes.

| PR | Head | Merge base | Behind at snapshot | Already identical | Unique review | Diverged |
|---|---|---|---:|---:|---:|---:|
| #331 | 23f1f0ba51eb6598c9b8fdeae1ed6acdb1f6c774 | c0f3f93516e43434a5e4fb82c8d97991841cdb3a | 93 | 0 | 1 | 3 |
| #333 | 5800e8941448af83889445b8b0c693b22d16f8ee | c0f3f93516e43434a5e4fb82c8d97991841cdb3a | 93 | 0 | 4 | 3 |
| #335 | 6c22e718eb618d3defa4559eaec3bfc88e8df8cd | 968995d654ee2cb3ad8592b1aa4b49d3d1e8eda5 | 86 | 5 | 5 | 9 |

Counts overlap across PRs; do not add them as independent work units. No candidate deletion observed. UNIQUE_REVIEW means unchanged on main relative to the common base; DIVERGED means both sides differ from the base and each other; ALREADY_PRESENT means exact matching leaf identity. None of these proves functional equivalence.

## Disposition

- Recover the historical [acceptance matrix](CROSS_CHAT_ACCEPTANCE_20261207.md) verbatim, blob 0cc7bf64126b9f28be205b5ac75e16e5dfd96402, shared by #333 and #335. All ten scenarios remain NOT_RUN. Treat its dated priority wording as historical context, not a replacement for the current roadmap.
- #335 exact existing files: autopilot/ci_wait.py, autopilot/time_budget.py, tests/test_ci_wait.py, tests/test_live_clock.py, tests/test_time_budget.py. No duplicate copy needed.
- Other unique review paths: ROADMAP.md, docs/development/UNIFIED_ROADMAP_039_040.json, chatgpt-plugin/skills/github-batch-operator/references/bootstrap.md and scheduled-bootstrap.md. Do not copy stale status claims or operational instructions wholesale.
- Diverged paths: autopilot/repository_bridge.py, autopilot/live_clock.py, autopilot/portfolio_budget.py, chatgpt-plugin/skills/github-batch-operator/SKILL.md, its host-execution-contract.md and initialization.md references, tests/test_repository_bridge.py, tests/test_modular_skills.py, tests/test_portfolio_budget.py. Require individual semantic review; preserve newer restrictions, source, tests and scope.

The old PRs remain open. This document and the recovered historical matrix change no runtime, plugin package, authorization, workflow, scheduler, or canonical AP status. No host acceptance is claimed. References: [#331](https://github.com/bartoszruta26-droid/github-autopilot/pull/331), [#333](https://github.com/bartoszruta26-droid/github-autopilot/pull/333), [#335](https://github.com/bartoszruta26-droid/github-autopilot/pull/335), [Git trees](https://docs.github.com/en/rest/git/trees).
