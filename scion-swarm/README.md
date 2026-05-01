# Scion Multi-Agent Swarm

A **Generator → Verifier → Reviser** multi-agent pipeline orchestrated by
[Google Scion](https://github.com/GoogleCloudPlatform/scion) — the experimental
"hypervisor for agents" that runs Claude Code, Codex, and Gemini CLI as
isolated, concurrent processes with their own containers, git worktrees, and
credentials.

```
                        Critically flawed (max 3x)
                   ┌──────────────────────────────────┐
                   │                                  │
                   ▼                                  │
Problem ──► Generator ──► Candidate ──► Verifier ──► Reviser ──► Final Output
           (Claude)        Plan        (Codex)      (Gemini)
                             ▲                         │
                             └─── Minor fixes ─────────┘
```

## Architecture

| Agent | Harness | Role |
|-------|---------|------|
| **Generator** | Claude Code | Researches latest docs for every tool, then proposes a step-by-step implementation plan grounded in best practices. |
| **Verifier** | Codex | Surgically evaluates the plan for correctness, security, and performance flaws. Proposes **two solutions** per flaw: one local/OSS, one paid/managed. |
| **Reviser** | Gemini CLI | Picks the best solutions, implements end-to-end, hunts missed bugs with heavy test-time compute, reviews system design against SOTA, and either signs off or restarts the loop (max 3×). |

Each agent runs in **--yolo mode** inside an isolated Scion container with its
own git worktree — following Scion's philosophy of
[isolation over constraints](https://googlecloudplatform.github.io/scion/philosophy/#isolation-over-constraints).

## Quick Start

### 1. Install Prerequisites

```bash
cd scion-swarm
./swarm install
```

This checks/installs:
- **Go** ≥ 1.22 (builds Scion from source)
- **Git** ≥ 2.47 (required for `git worktree` features)
- **Docker** or **Podman** (container runtime)
- **Scion** (installed via `go install`)
- Agent CLIs (claude, codex, gemini)

### 2. Set API Keys

```bash
export ANTHROPIC_API_KEY="sk-ant-..."    # Generator (Claude Code)
export OPENAI_API_KEY="sk-..."           # Verifier (Codex)
export GEMINI_API_KEY="..."              # Reviser (Gemini CLI)
```

### 3. Build Scion Container Images

Scion requires container images for each harness. Fork the
[Scion repo](https://github.com/GoogleCloudPlatform/scion), go to Actions →
"Build Scion Images", and use your `ghcr.io/YOUR_ORG` registry:

```bash
# In scion-swarm/scion-settings.yaml, set:
# image_registry: "ghcr.io/YOUR_ORG"
```

### 4. Launch the Swarm

```bash
./swarm launch "Build a REST API for user management with JWT auth"
```

Or from a file:

```bash
./swarm launch --task-file requirements.md
```

That's it. One command. The swarm handles the rest.

### 5. Monitor Progress

```bash
./swarm status                    # Overview of agents + artifacts
./swarm logs generator            # Watch the Generator work
./swarm logs verifier             # Watch the Verifier evaluate
./swarm logs reviser              # Watch the Reviser implement
./swarm attach reviser            # Interact with the Reviser directly
```

### 6. Tear Down

```bash
./swarm teardown                  # Stop all agents, clean up
./swarm teardown --preserve-branches  # Keep git branches for review
```

## How It Works

### Phase 1: Generation (Claude Code)

The Generator agent receives the problem statement and:
1. Web-searches the **latest official docs** for every tool/library mentioned.
2. Produces a numbered implementation plan where each step includes:
   - What to do, why (with doc citations), how (code), and risks.
3. Writes the plan to `shared/generator-plan.md`.
4. Messages the Verifier via `scion message verifier`.

### Phase 2: Verification (Codex)

The Verifier agent reads the plan and:
1. Evaluates each step for correctness, completeness, security, performance.
2. For each flaw found, proposes **two solutions**:
   - **Option A**: Local/open-source approach.
   - **Option B**: Paid API/managed service approach.
3. Tags findings by severity (🔴 Critical, 🟡 Warning, 🟢 Suggestion).
4. Writes the report to `shared/verifier-report.md`.
5. Messages the Reviser.

### Phase 3: Revision (Gemini CLI)

The Reviser agent reads both artifacts and:
1. **Picks solutions** — chooses Option A, B, or a hybrid for each finding.
2. **Implements end-to-end** — writes production code with tests.
3. **Hunts bugs** — runs tests, linters, type checkers, static analysis.
4. **Reviews system design** — evaluates architecture against SOTA:
   - Data model, auth, API protocol, concurrency, observability, scalability.
5. **Signs off or restarts**:
   - If adequate → writes `shared/reviser-signoff.md`, broadcasts completion.
   - If inadequate → writes `shared/reviser-critique.md`, messages Generator.
   - **Maximum 3 loop restarts** (tracked in `shared/loop-count.txt`).

## Shared Artifacts

All inter-agent communication happens through files in the `shared/` directory:

| File | Author | Purpose |
|------|--------|---------|
| `task.md` | Launcher | Original problem statement |
| `generator-plan.md` | Generator | Step-by-step implementation plan |
| `verifier-report.md` | Verifier | Flaw analysis with dual solutions |
| `reviser-decisions.md` | Reviser | Solution choices and rationale |
| `reviser-signoff.md` | Reviser | Final sign-off (success) |
| `reviser-critique.md` | Reviser | Critique triggering loop restart |
| `loop-count.txt` | Reviser | Current loop iteration count |

## CLI Reference

```bash
./swarm launch "<task>"           # Start the pipeline
./swarm launch --task-file <f>    # Start from a file
./swarm status                    # Agent & artifact status
./swarm logs <agent>              # View agent logs
./swarm attach <agent>            # Interactive session
./swarm message <agent> "<msg>"   # Send a message
./swarm teardown                  # Stop everything
./swarm install                   # Install prerequisites
./swarm help                      # Show help
```

## Customization

### Changing Models

Edit the `scion-agent.yaml` in each template directory:

```yaml
# templates/generator/scion-agent.yaml
model: claude-sonnet-4-20250514  # or any supported model
```

### Adding More Agents

Create a new template directory under `templates/` with:
- `scion-agent.yaml` — config
- `system-prompt.md` — persona
- `agents.md` — operational instructions

Then add it to `launch-swarm.sh`.

### Adjusting Loop Limits

Set `MAX_LOOP_RESTARTS` in the Reviser's `scion-agent.yaml`:

```yaml
env:
  MAX_LOOP_RESTARTS: "5"  # allow up to 5 restarts
```

## Scion Concepts

| Concept | Meaning |
|---------|---------|
| **Grove** | A Scion-managed project workspace |
| **Harness** | Adapter for a specific agent CLI (Claude, Codex, Gemini) |
| **Template** | Blueprint defining an agent's role and instructions |
| **Deep Agent** | An isolated agent process (container + worktree) |
| **Hub** | Central control plane for orchestration |

## Requirements

- **Go** ≥ 1.22
- **Git** ≥ 2.47
- **Docker** or **Podman**
- **Scion** (installed automatically by `./swarm install`)
- API keys for Claude, OpenAI/Codex, and Gemini

## License

This swarm configuration is part of the TrustGraph project.
Scion itself is licensed under Apache 2.0 by Google.
