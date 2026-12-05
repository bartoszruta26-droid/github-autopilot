# AP-140/142 — post-liveness recovery inventory

Observed main: 42680aa3916c56ba7e1ff8a7c99db8e3249bebb6. Open PR inventory at read: 21. The historical inventory remains intact. PR #191–193 were merged through #198 and are not repeated. PR #196, #197, #198 and #200 integrated tested candidate trees. PR #199 remains a separate continuation candidate at this observation. This is path-level three-way comparison, not proof of semantic equivalence, completion or a permission grant.

## PR #149

Head: 76e7914c2dbd0bbcd06ad104dd0151be8278d536; common ancestor: b3f68b28669ee79253c73dd2fba6243de84e428b. Main changed paths: 136; candidate changed paths: 23; overlaps: 10.

Overlap requiring three-way review:
- .github/workflows/native-compare.yml
- .github/workflows/native-ffi.yml
- autopilot/audio_resampler_compare.py
- autopilot/bounded_documents.py
- autopilot/native_evidence.py
- autopilot/native_parallel_compare.py
- tests/test_audio_resampler_compare.py
- tests/test_bounded_documents.py
- tests/test_native_evidence.py
- tests/test_native_parallel_compare.py

Candidate-only path changes (not yet independently accepted):
- .github/workflows/native-go-compare.yml
- .github/workflows/native-simd.yml
- .github/workflows/native-wasm.yml
- autopilot/onnx_provider_evidence.py
- autopilot/simd_evidence.py
- docs/development/HYBRID_ENGINE_EXECUTION_PLAN.md
- native/identity/cpp/simd_scan_bench.cpp
- native/identity/go/main_test.go
- native/identity/wasm-check.mjs
- native/identity/wasm-evidence.mjs
- native/identity/wasm-evidence.test.mjs
- tests/test_audio_bwe_provider_evidence.py
- tests/test_simd_evidence.py

## PR #124

Head: cf34e93a4191d1ce1174d108519229da94ac62db; common ancestor: 31265147bad8c0773a5736fa80a9b2d6c3fa5582. Main changed paths: 195; candidate changed paths: 32; overlaps: 9.

Overlap requiring three-way review:
- .github/workflows/autopilot.yml
- autopilot/checkpoint.py
- autopilot/runner.py
- autopilot/time_budget.py
- chatgpt-plugin/skills/application-bridge/SKILL.md
- chatgpt-plugin/skills/github-batch-operator/references/checkpoint.md
- chatgpt-plugin/skills/github-batch-operator/references/checkpoint.schema.json
- chatgpt-plugin/skills/github-batch-operator/references/recovery.md
- chatgpt-plugin/skills/parallel-task-manager/SKILL.md

Candidate-only path changes (not yet independently accepted):
- .github/workflows/application-contract.yml
- autopilot/application_registry.py
- autopilot/artifact_stream.py
- autopilot/continuity.py
- autopilot/local_coordinator.py
- autopilot/multi_repo.py
- autopilot/next_task.py
- autopilot/portfolio_budget.py
- autopilot/skill_audit.py
- chatgpt-plugin/skills/github-batch-operator/references/artifact-transfer.md
- docs/development/ADR_040_APPLICATION_PROTOCOL.md
- docs/development/ADR_040_GATEWAY_TRANSPORT.md
- docs/development/AP026_RECONCILIATION_PR36.md
- tests/test_application_command.py
- tests/test_application_handoff_recovery.py
- tests/test_application_registry.py
- tests/test_artifact_retention.py
- tests/test_coordinator_diagnostics.py
- tests/test_local_coordinator_processes.py
- tests/test_portfolio_retry_after.py
- tests/test_retry_after_checkpoint.py
- tests/test_runner_state_directory.py
- tests/test_skill_frontmatter_aliases.py

## PR #130

Head: 6f716d3216b171d80eab202573a506285f21d393; common ancestor: 31265147bad8c0773a5736fa80a9b2d6c3fa5582. Main changed paths: 195; candidate changed paths: 41; overlaps: 9.

Overlap requiring three-way review:
- .github/workflows/autopilot.yml
- autopilot/checkpoint.py
- autopilot/runner.py
- autopilot/time_budget.py
- chatgpt-plugin/skills/application-bridge/SKILL.md
- chatgpt-plugin/skills/github-batch-operator/references/checkpoint.md
- chatgpt-plugin/skills/github-batch-operator/references/checkpoint.schema.json
- chatgpt-plugin/skills/github-batch-operator/references/recovery.md
- chatgpt-plugin/skills/parallel-task-manager/SKILL.md

Candidate-only path changes (not yet independently accepted):
- .github/workflows/application-contract.yml
- autopilot/application_events.py
- autopilot/application_ledger.py
- autopilot/application_registry.py
- autopilot/artifact_stream.py
- autopilot/continuity.py
- autopilot/gateway_read_adapter.py
- autopilot/local_coordinator.py
- autopilot/multi_repo.py
- autopilot/next_task.py
- autopilot/portfolio_budget.py
- autopilot/skill_audit.py
- chatgpt-plugin/skills/github-batch-operator/references/artifact-transfer.md
- docs/development/ADR_040_APPLICATION_PROTOCOL.md
- docs/development/ADR_040_GATEWAY_TRANSPORT.md
- docs/development/AP026_RECONCILIATION_PR36.md
- tests/test_application_command.py
- tests/test_application_event_integration.py
- tests/test_application_event_stream.py
- tests/test_application_event_wire.py
- tests/test_application_gateway_read.py
- tests/test_application_handoff_recovery.py
- tests/test_application_ledger.py
- tests/test_application_ledger_status.py
- tests/test_application_registry.py
- tests/test_artifact_retention.py
- tests/test_coordinator_diagnostics.py
- tests/test_local_coordinator_processes.py
- tests/test_portfolio_retry_after.py
- tests/test_retry_after_checkpoint.py
- tests/test_runner_state_directory.py
- tests/test_skill_frontmatter_aliases.py

## Next reconciliation

Preserve original histories and current release metadata. Resolve shared paths by three-way content review; do not overwrite main from an old tree. In the native candidate (#149), preserve current workflow and bounded-native tests; in #124/#130, preserve durable checkpoints, local worker, profile loop and current deadlines. Compare PR #201 (review_policy) with #199 (adaptive_review) semantically: minimum-time admission is a potentially useful difference, but no duplicate closure or automatic replacement without review. Keep dependent PRs open until unique code is integrated and exact current CI is green. No old PR is closed by this inventory.

## Checkpoint after 0.43.3-6

Observed main 77be6534ce3e55bede300571c30db43cf404a5c4, exact tested tree dae302627d445121a46bb696e42e8339d77b3973. PR #199 merged, CI 47545926483 and compatibility 47545926498 successful. Private plugin readback 0.43.3-6, 76 package files, 8 changed package files checked. All AP-169–183 have PARTIAL source status; full host acceptance remains open. PR #202 (AP-177) and #201 (AP-179) were observed as concurrent candidates; compare their unique changes and current base before any integration. Next: reconcile those candidates, then AP-181/182/183 actual authorized remote worker/CI isolation and real paired latency measurement. Never claim these host capabilities on local tests alone.
