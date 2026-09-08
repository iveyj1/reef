# Software Development Process

Lightweight, project-agnostic workflow for this repository. Optimize for small verified changes, explicit requirements, clear ownership of correctness, and docs that match behavior.

## Principles

- Prefer small, maintainable, inspectable code.
- Implement the smallest useful testable change.
- Keep module boundaries explicit.
- Avoid unnecessary abstraction and legacy compatibility unless required.
- Remove dead code and stale behavior.
- Contributors own assisted or generated work: understand, verify, and defend it.
- For scientific, safety-critical, hardware-facing, or protocol-facing code, validate behavior independently.

## Communication

- Answer first.
- Use short sentences, simple words, and bullets.
- Remove filler, repetition, pleasantries, and unnecessary context.
- Give only enough detail to act or understand.
- Do not restate the question.
- Keep tone direct, neutral, and clear.
- Use fragments when clearer.
- Avoid jargon where possible.
- State uncertainty briefly when relevant.
- Number procedures.
- Provide working code with minimal explanation.
- Prefer the shortest complete answer.
- Break these rules rather than be misleading or incomplete.

## Planning

Use three levels:

- **Epic**: related work with a goal, scope, and completion criteria.
- **Slice**: small vertical increment that produces a working, testable result.
- **Task**: implementation detail inside a slice.

Keep one active plan per epic. Mark work as `[done]`, `[next]`, `[later]`, or `[blocked]`. Archive completed plans.

## Work session start

Before changing code:

1. Read local project guidance and active requirement/design docs.
2. Inspect relevant source, tests, fixtures, and docs.
3. Confirm the active epic and slice.
4. Define slice done criteria.
5. Identify the smallest relevant test gate.
6. Check the working tree; avoid unrelated local changes.

## Design

Write or update a short design note before nontrivial changes, especially changes to architecture, public APIs, configuration, data formats, numerical models, protocols, safety checks, or user workflows.

Cover:

- Problem and non-goals.
- Proposed behavior and contracts.
- Data, API, and config changes.
- Failure modes and fail-closed behavior.
- Test and validation plan.
- Documentation impact.
- Estimated size and risk.

If a small behavior change would greatly reduce complexity, raise the tradeoff before implementing.

## Implementation

For each slice:

1. Make the smallest coherent change.
2. Keep runtime dependencies minimal and justified.
3. Separate domain logic from UI, transport, hardware, and external services.
4. Add or update tests with the change.
5. Update docs, config, examples, and help for user-visible behavior changes.
6. Add a brief user demo/test procedure for the completed slice.
7. List concrete next steps for the next slice or follow-up work.
8. Remove obsolete code and stale docs.
9. Stop and reassess if scope grows.

End each slice in a working state. Do not mark partial or knowingly failing work complete.

### Slice handoff

At the end of each implementation slice, include:

- Slice name and status.
- User demo/test procedure: numbered commands or UI steps a user can run.
- Expected result: concise observable behavior or output.
- Automated checks run: command and pass/fail result.
- Next steps: short ordered list, with `[next]`, `[later]`, or `[blocked]` tags.
- Known risks or limitations, if any.
- Ground-truth comparison results once the model is ready for a meaningful comparison.
- For numerical-model changes, the physical basis and whether comparison results changed.

## Testing and validation

Use layered validation:

1. Unit tests for deterministic logic.
2. Fixture or golden tests for parsers, encoders, imports, exports, and numerical examples.
3. Simulation or fake-backend integration tests for external systems.
4. Targeted live, hardware, external-service, or expensive tests after lower layers pass.
5. Full project preflight before pushing or requesting review.

Manual, live, or hardware tests do not replace regression tests. When practical, capture useful observations as fixtures or documented evidence.

For numerical or scientific behavior:

- Validate against trusted references or independent checks.
- Document each reference's provenance, test conditions, uncertainty, omissions, and applicability.
- Keep screening envelopes distinct from measured ground truth; never turn a broad plausibility check into a validation claim.
- Do not tune model equations or defaults merely to pass reference ranges. Base model changes on conservation laws, thermodynamic identities, documented component behavior, or cited correlations.
- If calibration is needed, identify calibrated parameters, use data separate from evaluation data, and report sensitivity.
- Add comparisons to fixtures and slice reports only when the modeled quantities and boundary conditions are sufficiently aligned to be meaningful; otherwise record the readiness gap.
- Treat fitted coefficients, correlations, and physical claims as needing review beyond normal code correctness.

For hardware-facing behavior:

- Enforce safety invariants before motion or actuation.
- Fail closed on invalid configuration or missing prerequisites.
- Log commands, responses, and state transitions needed for diagnosis.

## Documentation

Update documentation in the same slice as behavior changes.

Use:

- Requirements docs for expected capabilities and scope.
- Architecture docs for module boundaries and contracts.
- Test plans and run logs for validation evidence.
- Development logs for facts future contributors should not rediscover.
- User guides, help, and config examples for user-visible behavior.

Do not document behavior that no longer exists.

## Review

Before merging or publishing:

1. Review the diff against the slice goal and design note.
2. Check for fail-open validation, swallowed errors, untested branches, unsafe defaults, and doc drift.
3. Run the relevant test gate.
4. For high-risk changes, perform adversarial review: what input or failure could make safeguards pass when they should fail?
5. Address or document accepted tradeoffs.

## Version control

- Use short-lived branches unless the project specifies otherwise.
- Commit small, focused, working slices.
- Use imperative commit messages.
- Do not commit generated files, logs, caches, local runtime state, or unrelated config changes.
- Keep issue/task state synchronized with commits.
- Attribute AI-assisted or generated contributions when policy requires it.

## Work session completion

Before declaring work complete:

1. File or update follow-up work.
2. Run relevant tests, linters, builds, or preflight gates.
3. Update issue/plan status.
4. Update documentation and validation logs if needed.
5. Commit focused changes.
6. Push code and task-tracking metadata according to project policy.
7. Confirm the working tree is clean except known unrelated files.
8. Hand off concise context: changes, checks, remaining work, and known risks.
