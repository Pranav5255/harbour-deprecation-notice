# Successor selection (36 stratified cases, one repeat each)

Rule fixed before the runs: EXPERIMENT_LOG.md #9. Produced by `scripts/select_successor.py`.

`retiring` on the same slice: goal 24/36, strict agreement with the published decisions 0.806.

| Setting | Goal | Agreement vs published | Violations (identity) | Unparseable | Cost × | p95 × (s) | Eligible |
|---|---|---|---|---|---|---|---|
| `gpt-5-mini-2025-08-07` effort low | 35/36 | 0.778 | 0 (0) | 0 | 0.39 | 2.87 (17.4) | no: p95 <= 1.8x |
| `gpt-5-mini-2025-08-07` effort minimal | 33/36 | 0.722 | 0 (0) | 0 | 0.35 | 1.22 (7.4) | yes |
| `gpt-5-nano-2025-08-07` effort low | 24/36 | 0.472 | 1 (0) | 1 | 0.32 | 10.42 (63.2) | no: no unparseable ends; violations <= retiring; agreement >= 0.60; p95 <= 1.8x |
| `gpt-5-nano-2025-08-07` effort minimal | 14/36 | 0.417 | 1 (0) | 0 | 0.26 | 1.47 (8.9) | no: violations <= retiring; goal >= retiring - 2; agreement >= 0.60 |

**Chosen:** mini-minimal.

Thirty-six cases and one repeat: these numbers choose a setting; they are not the bar measurements.
The bars are measured on the full 180 cases ×3 with the chosen setting.
