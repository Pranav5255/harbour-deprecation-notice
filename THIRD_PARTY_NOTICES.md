# Third-party material

This repository vendors files from the Deployment.inc Open Problems Season 1 release
(`Deployment-inc/Deployment.inc-Hiring-Problems`, commit `d87699b`). Exact paths and SHA-256 hashes
are in `reference/VENDORED.json`; `python3 scripts/check_vendored.py` verifies them.

| Path here | Upstream | Licence |
|---|---|---|
| `harbour/` (starting point of the migration) | `references/OP-01/harbour/` | MIT |
| `reference/starter/` (pristine starter agent and model boundary) | `references/OP-01/harbour/` | MIT |
| `reference/goal_scorer.py` | `references/OP-01/goal_scorer.py` | MIT |
| `reference/policy_scorer.py` | `references/OP-02/policy_scorer.py` | MIT |
| `gateway/` (reviewer gateway, used for local metering and the planted regressions) | `references/OP-01/contract_check/` | MIT |
| `cases/cases.jsonl` | `references/OP-01/cases/cases.jsonl` | CC BY 4.0 |
| `reference/retiring-decisions.jsonl` | `references/OP-02/retiring-decisions.jsonl` | CC BY 4.0 |

Harbour, its cases and the scorers are © 2026 Deployment.inc. Everything outside these paths is
original to this repository.
