#!/usr/bin/env bash
# teardown.sh — Stop and clean up all swarm agents
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'

info() { echo -e "${BLUE}[teardown]${NC} $*"; }
ok()   { echo -e "${GREEN}[✓]${NC} $*"; }
warn() { echo -e "${YELLOW}[!]${NC} $*"; }

echo -e "\n${BOLD}Tearing down Scion swarm...${NC}\n"

PRESERVE_BRANCHES=false
if [[ "${1:-}" == "--preserve-branches" ]]; then
    PRESERVE_BRANCHES=true
    info "Will preserve git branches"
fi

for role in generator verifier reviser; do
    if scion list 2>/dev/null | grep -q "$role"; then
        info "Stopping $role..."
        scion stop "$role" 2>/dev/null || true

        if [[ "$PRESERVE_BRANCHES" == true ]]; then
            scion delete "$role" --preserve-branch --yes 2>/dev/null || \
                scion delete "$role" -b -y 2>/dev/null || \
                warn "Could not delete $role"
        else
            scion delete "$role" --yes 2>/dev/null || \
                scion delete "$role" -y 2>/dev/null || \
                warn "Could not delete $role"
        fi
        ok "$role removed"
    else
        info "$role not running"
    fi
done

echo ""
ok "Swarm teardown complete"
echo ""
echo "Artifacts remain in shared/ for inspection."
echo "Run 'rm -rf shared/' to clean those up too."
