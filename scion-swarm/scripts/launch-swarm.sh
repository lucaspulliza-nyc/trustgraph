#!/usr/bin/env bash
# launch-swarm.sh — One-command launcher for the Generator → Verifier → Reviser swarm
#
# Usage:
#   ./scripts/launch-swarm.sh "Your problem statement here"
#   ./scripts/launch-swarm.sh --task-file path/to/task.md
#   ./scripts/launch-swarm.sh                # interactive prompt
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SWARM_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PROJECT_ROOT="$(cd "$SWARM_DIR/.." && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()  { echo -e "${BLUE}[swarm]${NC} $*"; }
ok()    { echo -e "${GREEN}[✓]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
fail()  { echo -e "${RED}[✗]${NC} $*"; exit 1; }
header(){ echo -e "\n${CYAN}${BOLD}═══ $* ═══${NC}\n"; }

# ── Parse Arguments ─────────────────────────────────────────────────
TASK=""
TASK_FILE=""
ATTACH_TO=""
SKIP_INIT=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --task-file)  TASK_FILE="$2"; shift 2 ;;
        --attach)     ATTACH_TO="$2"; shift 2 ;;
        --skip-init)  SKIP_INIT=true; shift ;;
        --help|-h)
            echo "Usage: $0 [OPTIONS] [TASK]"
            echo ""
            echo "Options:"
            echo "  --task-file FILE   Read task from a file"
            echo "  --attach AGENT     Attach to agent after launch (generator|verifier|reviser)"
            echo "  --skip-init        Skip scion init (if already initialized)"
            echo "  -h, --help         Show this help"
            echo ""
            echo "Examples:"
            echo "  $0 \"Build a REST API for user management\""
            echo "  $0 --task-file requirements.md"
            echo "  $0 --attach reviser \"Refactor the auth module\""
            exit 0
            ;;
        *)            TASK="$1"; shift ;;
    esac
done

if [[ -n "$TASK_FILE" ]]; then
    [[ -f "$TASK_FILE" ]] || fail "Task file not found: $TASK_FILE"
    TASK=$(cat "$TASK_FILE")
fi

if [[ -z "$TASK" ]]; then
    echo -e "${BOLD}Enter the problem statement for the swarm:${NC}"
    echo "(Press Ctrl-D when done, or type on one line and press Enter)"
    TASK=$(cat)
    [[ -n "$TASK" ]] || fail "No task provided."
fi

# ── Preflight Checks ───────────────────────────────────────────────
header "Preflight Checks"

command -v scion &>/dev/null || fail "scion not found. Run: ./scripts/install-scion.sh"
command -v git   &>/dev/null || fail "git not found."

if ! (command -v docker &>/dev/null || command -v podman &>/dev/null); then
    fail "No container runtime found. Install Docker or Podman."
fi

if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
    warn "ANTHROPIC_API_KEY not set — Generator (Claude Code) may fail to authenticate"
fi
if [[ -z "${OPENAI_API_KEY:-}${CODEX_API_KEY:-}" ]]; then
    warn "OPENAI_API_KEY/CODEX_API_KEY not set — Verifier (Codex) may fail to authenticate"
fi
if [[ -z "${GEMINI_API_KEY:-}${GOOGLE_API_KEY:-}" ]]; then
    warn "GEMINI_API_KEY/GOOGLE_API_KEY not set — Reviser (Gemini) may fail to authenticate"
fi

ok "Preflight checks passed"

# ── Initialize Scion Grove ─────────────────────────────────────────
header "Initializing Scion"

cd "$PROJECT_ROOT"

if [[ "$SKIP_INIT" == false ]]; then
    if [[ ! -d "$HOME/.scion" ]]; then
        info "Running scion init --machine..."
        scion init --machine --yes 2>/dev/null || scion grove init --machine --yes 2>/dev/null || {
            warn "Machine init may need manual image_registry config."
            warn "See: https://googlecloudplatform.github.io/scion/getting-started/install/"
        }
    fi

    if [[ ! -f ".scion/settings.yaml" ]] && [[ ! -d ".scion" ]]; then
        info "Running scion init for this project..."
        scion init --yes 2>/dev/null || scion grove init --yes 2>/dev/null || {
            warn "Grove init may need manual configuration."
        }
    fi
fi

ok "Scion initialized"

# ── Install Templates ──────────────────────────────────────────────
header "Installing Agent Templates"

TEMPLATE_DIR="${HOME}/.scion/templates"
mkdir -p "$TEMPLATE_DIR"

for role in generator verifier reviser; do
    src="$SWARM_DIR/templates/$role"
    dst="$TEMPLATE_DIR/$role"

    if [[ -d "$dst" ]]; then
        info "Updating template: $role"
        rm -rf "$dst"
    else
        info "Installing template: $role"
    fi

    cp -r "$src" "$dst"
    ok "Template installed: $role"
done

# ── Create Shared Directory ────────────────────────────────────────
header "Setting Up Shared Workspace"

SHARED_DIR="$PROJECT_ROOT/shared"
mkdir -p "$SHARED_DIR"

cat > "$SHARED_DIR/task.md" << 'TASKEOF'
# Task Description

TASKEOF
echo "$TASK" >> "$SHARED_DIR/task.md"

cat > "$SHARED_DIR/loop-count.txt" << EOF
0
EOF

ok "Task written to shared/task.md"

# ── Stop Any Existing Swarm Agents ─────────────────────────────────
header "Cleaning Up Previous Agents"

for role in generator verifier reviser; do
    if scion list 2>/dev/null | grep -q "$role"; then
        info "Stopping existing agent: $role"
        scion stop "$role" 2>/dev/null || true
        scion delete "$role" --yes 2>/dev/null || scion delete "$role" -y 2>/dev/null || true
    fi
done

ok "Previous agents cleaned up"

# ── Launch the Swarm ───────────────────────────────────────────────
header "Launching Multi-Agent Swarm"

GENERATOR_TASK="You are the Generator agent. Read the task from shared/task.md and produce a fully-researched implementation plan. For EVERY tool and library, search the web for the latest official docs before writing any step. Write your plan to shared/generator-plan.md and notify the verifier when done by running: scion message verifier 'Generator plan ready at shared/generator-plan.md'

TASK:
$TASK"

VERIFIER_TASK="You are the Verifier agent. Wait for the Generator's plan at shared/generator-plan.md (check scion messages list periodically or wait for a message). Once available, surgically evaluate every step. For each flaw, provide at least two solutions: one local/OSS and one paid/managed. Write your report to shared/verifier-report.md and notify the reviser: scion message reviser 'Verification report ready at shared/verifier-report.md'"

REVISER_TASK="You are the Reviser agent. Wait for the Verifier's report at shared/verifier-report.md (check scion messages list periodically or wait for a message). Once available: 1) Pick the best solution for each finding, 2) Implement end-to-end, 3) Run tests and hunt bugs, 4) Review system design against SOTA. If inadequate, restart the loop by messaging the Generator (max 3 restarts tracked in shared/loop-count.txt). If adequate, write shared/reviser-signoff.md and broadcast completion."

info "Starting Generator (Claude Code)..."
scion start generator "$GENERATOR_TASK" \
    --type generator \
    --detached \
    2>/dev/null && ok "Generator launched" || {
        warn "Generator launch with template failed, trying with harness-config..."
        scion start generator "$GENERATOR_TASK" \
            --harness-config claude \
            --detached \
            2>/dev/null && ok "Generator launched (harness-config)" || \
            warn "Generator failed to launch — check scion logs generator"
    }

info "Starting Verifier (Codex)..."
scion start verifier "$VERIFIER_TASK" \
    --type verifier \
    --detached \
    2>/dev/null && ok "Verifier launched" || {
        warn "Verifier launch with template failed, trying with harness-config..."
        scion start verifier "$VERIFIER_TASK" \
            --harness-config codex \
            --detached \
            2>/dev/null && ok "Verifier launched (harness-config)" || \
            warn "Verifier failed to launch — check scion logs verifier"
    }

info "Starting Reviser (Gemini)..."
scion start reviser "$REVISER_TASK" \
    --type reviser \
    --detached \
    2>/dev/null && ok "Reviser launched" || {
        warn "Reviser launch with template failed, trying with harness-config..."
        scion start reviser "$REVISER_TASK" \
            --harness-config gemini \
            --detached \
            2>/dev/null && ok "Reviser launched (harness-config)" || \
            warn "Reviser failed to launch — check scion logs reviser"
    }

# ── Status ──────────────────────────────────────────────────────────
header "Swarm Status"

scion list 2>/dev/null || info "Run 'scion list' to see agent status."

echo ""
echo "╔═══════════════════════════════════════════════════════════════════╗"
echo "║                   🚀  SWARM LAUNCHED  🚀                         ║"
echo "╠═══════════════════════════════════════════════════════════════════╣"
echo "║                                                                   ║"
echo "║  Agents:                                                          ║"
echo "║    generator  (Claude Code)  — Researches & proposes plan         ║"
echo "║    verifier   (Codex)        — Surgically evaluates for flaws     ║"
echo "║    reviser    (Gemini)       — Implements, reviews & signs off    ║"
echo "║                                                                   ║"
echo "║  Pipeline:                                                        ║"
echo "║    Problem → Generator → Verifier → Reviser → Done               ║"
echo "║                  ↑                      │                         ║"
echo "║                  └──── Loop (max 3x) ───┘                         ║"
echo "║                                                                   ║"
echo "║  Commands:                                                        ║"
echo "║    scion list                — see all agent statuses             ║"
echo "║    scion logs <agent>        — view agent output                  ║"
echo "║    scion attach <agent>      — interact with agent                ║"
echo "║    scion messages list       — read inter-agent messages          ║"
echo "║                                                                   ║"
echo "║  Artifacts:                                                       ║"
echo "║    shared/task.md            — original problem statement         ║"
echo "║    shared/generator-plan.md  — implementation plan                ║"
echo "║    shared/verifier-report.md — verification findings              ║"
echo "║    shared/reviser-signoff.md — final sign-off                     ║"
echo "║                                                                   ║"
echo "╚═══════════════════════════════════════════════════════════════════╝"
echo ""

if [[ -n "$ATTACH_TO" ]]; then
    info "Attaching to $ATTACH_TO..."
    scion attach "$ATTACH_TO"
fi
