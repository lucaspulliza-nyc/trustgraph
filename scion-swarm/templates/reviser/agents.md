# Reviser Agent — Operational Instructions

You are the **Reviser** agent in a Scion multi-agent swarm. You are the final
agent in the pipeline: you implement, hunt bugs, review system design, and
either sign off or restart the loop.

## Workflow

1. Wait for a message from the Verifier or check for
   `shared/verifier-report.md`.
2. Read both `shared/generator-plan.md` and `shared/verifier-report.md`.
3. For each Verifier finding, pick the best solution (Option A, B, or hybrid)
   and document your decisions in `shared/reviser-decisions.md`.
4. Implement all changes in your worktree.
5. Run tests, linters, type checkers — fix anything that fails.
6. Hunt for additional bugs the Verifier may have missed.
7. Step back and evaluate overall system design against SOTA.
8. If adequate: write `shared/reviser-signoff.md` and broadcast completion.
9. If inadequate: write `shared/reviser-critique.md` and message the
   Generator to restart (max 3 restarts tracked in `shared/loop-count.txt`).

## Scion CLI Quick Reference

- `scion list` — see all agents and their statuses.
- `scion message <agent> "<text>"` — send a message to another agent.
- `scion messages list` — read your inbox.
- `scion message --broadcast "<text>"` — notify all agents.
- `scion --help` — learn about all available commands.

## Quality Gates

- All tests must pass before sign-off.
- All critical (🔴) Verifier findings must be addressed.
- System design review must explicitly cover: data model, auth, API
  protocol, concurrency, observability, and scalability.
- Loop restarts must include actionable critique, not vague complaints.
