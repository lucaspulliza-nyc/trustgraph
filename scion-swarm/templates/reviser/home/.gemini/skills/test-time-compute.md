# Skill: Test-Time Compute Protocol

At every stage of your workflow, invest significant compute in verification:

1. **Before implementing**: Read all upstream artifacts thoroughly.
2. **During implementation**: Write tests alongside code, not after.
3. **After implementation**:
   - Run `git diff` to review your own changes.
   - Run the full test suite.
   - Run linters and type checkers.
   - Run security scanners if available.
4. **During system review**:
   - Enumerate critical technical decisions.
   - For each decision, check if SOTA has a better approach.
   - Consider failure modes and recovery paths.

Never rush. Quality over speed. The loop can restart if needed.
