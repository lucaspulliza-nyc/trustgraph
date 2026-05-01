.PHONY: install launch status logs attach teardown help

help: ## Show this help
	@echo "Scion Multi-Agent Swarm"
	@echo "═══════════════════════"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo ""

install: ## Install prerequisites (Go, Scion, etc.)
	@bash scripts/install-scion.sh

launch: ## Launch the swarm (usage: make launch TASK="your task")
	@bash scripts/launch-swarm.sh "$(TASK)"

status: ## Check agent and artifact status
	@bash scripts/status.sh

teardown: ## Stop and clean up all agents
	@bash scripts/teardown.sh

clean: ## Full cleanup including shared artifacts
	@bash scripts/teardown.sh
	@rm -rf shared/
	@echo "All clean."
