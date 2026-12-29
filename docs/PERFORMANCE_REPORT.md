# Performance Report

- Packet retrieval keeps prompts under the configured `2500` token budget by selecting top-4 matching packets and trimming oldest/lowest-ranked packets before rules.
- Exact live provider token usage and free-tier daily conversation capacity must be measured once real API keys are added to `.env` via `scripts/check_keys.py`.
- Phase 0 token-budget enforcement and Phase 2 trimming tests pass.
