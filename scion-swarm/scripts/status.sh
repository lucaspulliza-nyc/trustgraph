#!/usr/bin/env bash
# status.sh — Check the status of all swarm agents and their artifacts
set -euo pipefail

BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

echo -e "\n${CYAN}${BOLD}═══ Scion Swarm Status ═══${NC}\n"

echo -e "${BOLD}Agent Status:${NC}"
scion list 2>/dev/null || echo "  (scion not running or no agents)"

echo ""
echo -e "${BOLD}Shared Artifacts:${NC}"

SHARED_DIR="$(git rev-parse --show-toplevel 2>/dev/null || pwd)/shared"

for f in task.md generator-plan.md verifier-report.md reviser-decisions.md reviser-signoff.md reviser-critique.md loop-count.txt; do
    if [[ -f "$SHARED_DIR/$f" ]]; then
        size=$(wc -c < "$SHARED_DIR/$f")
        echo -e "  ${GREEN}✓${NC} $f (${size} bytes)"
    else
        echo -e "  ${YELLOW}·${NC} $f (not yet created)"
    fi
done

echo ""
echo -e "${BOLD}Loop Count:${NC}"
if [[ -f "$SHARED_DIR/loop-count.txt" ]]; then
    count=$(cat "$SHARED_DIR/loop-count.txt" | tr -d '[:space:]')
    echo "  Iteration: $count / 3"
else
    echo "  Not started"
fi

echo ""
echo -e "${BOLD}Recent Messages:${NC}"
scion messages list 2>/dev/null || echo "  (no messages)"

echo ""
