# CHAT-ONLY-EXECUTION-V1

> Historical contract, superseded in repository source by [CHAT-WORK-EXECUTION-V2](../../chatgpt-plugin/skills/github-batch-operator/references/chat-only-operation.md). The text below records the former profile, not current execution instructions. Installed host activation must be verified separately.

The current user-requested execution profile is ordinary Chat only. Every skill entrypoint carries an explicit mode guard and a supported CHAT product policy in agents/openai.yaml. The product policy does not prove which execution mode the host has selected; the instruction guard refuses Work or other explicitly identified execution modes. No Work launch, delegated session, Computer Use or Codex fallback. Use directly available, authorized Chat tools; report BLOCKED for missing dependencies.

Historical Work/local execution contracts and implementation remain intact as documentation and code, not active instructions for the Chat-only profile. Preserve queue identity, checkpoints, review gates, observed progress and explicit user limits. This change does not itself fix platform registration or grant permissions.

Acceptance: validate package metadata and every skill, verify native reads in ordinary Chat for the exact release and expected source digest. The host_skill_read_gate defaults to chat; explicit legacy cross-host diagnostic observations remain supported without launching Work. A package read, catalog listing or green CI is not proof of native activation. Track outstanding host loader failure in #541.
