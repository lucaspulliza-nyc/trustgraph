#!/usr/bin/env bash
# install-scion.sh — Install Scion and all prerequisites
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

info()  { echo -e "${BLUE}[scion-swarm]${NC} $*"; }
ok()    { echo -e "${GREEN}[✓]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
fail()  { echo -e "${RED}[✗]${NC} $*"; exit 1; }

check_command() {
    if command -v "$1" &>/dev/null; then
        ok "$1 found: $(command -v "$1")"
        return 0
    else
        return 1
    fi
}

# ── Go ──────────────────────────────────────────────────────────────
install_go() {
    if check_command go; then
        GO_VERSION=$(go version | grep -oP '\d+\.\d+(\.\d+)?')
        info "Go version: $GO_VERSION"
        return 0
    fi

    info "Installing Go 1.24..."
    local GO_TAR="go1.24.2.linux-amd64.tar.gz"
    curl -fsSL "https://go.dev/dl/${GO_TAR}" -o "/tmp/${GO_TAR}"
    sudo rm -rf /usr/local/go
    sudo tar -C /usr/local -xzf "/tmp/${GO_TAR}"
    rm "/tmp/${GO_TAR}"
    export PATH="/usr/local/go/bin:$HOME/go/bin:$PATH"

    if ! grep -q '/usr/local/go/bin' "$HOME/.bashrc" 2>/dev/null; then
        echo 'export PATH="/usr/local/go/bin:$HOME/go/bin:$PATH"' >> "$HOME/.bashrc"
    fi
    ok "Go installed"
}

# ── Git (>= 2.47) ──────────────────────────────────────────────────
check_git() {
    if ! check_command git; then
        fail "git is required. Install git >= 2.47.0"
    fi
    local ver
    ver=$(git --version | grep -oP '\d+\.\d+(\.\d+)?')
    info "Git version: $ver"
}

# ── Docker ──────────────────────────────────────────────────────────
check_docker() {
    if check_command docker; then
        if docker info &>/dev/null; then
            ok "Docker daemon is running"
        else
            warn "Docker is installed but daemon may not be running."
            warn "Start Docker Desktop or run: sudo systemctl start docker"
        fi
        return 0
    fi

    if check_command podman; then
        ok "Podman found (will be used as container runtime)"
        return 0
    fi

    warn "No container runtime found (Docker or Podman)."
    warn "Install Docker: https://docs.docker.com/engine/install/"
    warn "Or Podman: https://podman.io/docs/installation"
    warn ""
    warn "Scion requires a container runtime to isolate agents."
    warn "Without one, agents will not start."
}

# ── Scion ───────────────────────────────────────────────────────────
install_scion() {
    if check_command scion; then
        ok "Scion already installed: $(scion version 2>/dev/null || echo 'unknown version')"
        return 0
    fi

    info "Installing Scion from source..."
    go install github.com/GoogleCloudPlatform/scion/cmd/scion@latest
    export PATH="$HOME/go/bin:$PATH"

    if check_command scion; then
        ok "Scion installed: $(scion version 2>/dev/null || echo 'installed')"
    else
        fail "Scion installation failed. Check Go and PATH configuration."
    fi
}

# ── Agent CLIs ──────────────────────────────────────────────────────
check_agent_clis() {
    info "Checking agent CLI tools..."

    if check_command claude; then
        ok "Claude Code CLI found"
    else
        warn "Claude Code CLI not found. Install: npm install -g @anthropic-ai/claude-code"
    fi

    if check_command codex; then
        ok "Codex CLI found"
    else
        warn "Codex CLI not found. Install: npm install -g @openai/codex"
    fi

    if check_command gemini; then
        ok "Gemini CLI found"
    else
        warn "Gemini CLI not found. Install: npm install -g @anthropic-ai/gemini  OR  npm install -g @google/gemini-cli"
    fi
}

# ── API Keys ────────────────────────────────────────────────────────
check_api_keys() {
    info "Checking API keys..."

    if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
        ok "ANTHROPIC_API_KEY is set"
    else
        warn "ANTHROPIC_API_KEY is not set (needed for Claude Code / Generator)"
    fi

    if [[ -n "${OPENAI_API_KEY:-}" ]] || [[ -n "${CODEX_API_KEY:-}" ]]; then
        ok "OpenAI/Codex API key is set"
    else
        warn "OPENAI_API_KEY / CODEX_API_KEY is not set (needed for Codex / Verifier)"
    fi

    if [[ -n "${GEMINI_API_KEY:-}" ]] || [[ -n "${GOOGLE_API_KEY:-}" ]]; then
        ok "Gemini API key is set"
    else
        warn "GEMINI_API_KEY / GOOGLE_API_KEY is not set (needed for Gemini / Reviser)"
    fi
}

# ── Main ────────────────────────────────────────────────────────────
main() {
    echo ""
    echo "╔═══════════════════════════════════════════════════════════╗"
    echo "║   Scion Multi-Agent Swarm — Prerequisite Installer       ║"
    echo "╚═══════════════════════════════════════════════════════════╝"
    echo ""

    install_go
    check_git
    check_docker
    install_scion
    check_agent_clis
    check_api_keys

    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    info "Installation check complete."
    info "Next: run ./scripts/launch-swarm.sh to start the multi-agent swarm."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

main "$@"
