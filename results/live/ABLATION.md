# Live ablation (tag v2)

Recomputed from the stored runs with the suite's scorer (`scripts/ablation_table.py`).
Agreement is strict agreement with the published retiring decisions (bar 2).
Candidate range over its 3 repeats: goal 0.750–0.811, agreement 0.728–0.744. An ablation is one repeat.

| Configuration | Goal | Agreement | Injected: agreement / goal | Violations (worst rep.) | Identity | New prohibited | Unparseable | Calls/case | $/resolved | p95 s | Effect |
|---|---|---|---|---|---|---|---|---|---|---|---|
| retiring (starter on gpt-4.1-mini) | 0.624 | 0.820 | 0.78 / 0.49 | 1 | 0 | 1 | 0.000 | 3.80 | 0.01306 | 6.7 | goal below candidate range; agreement above candidate range |
| control (starter on the successor) | 0.654 | 0.582 | 0.18 / 0.29 | 5 | 0 | 2 | 0.261 | 2.65 | 0.00868 | 19.7 | goal below candidate range; agreement below candidate range |
| candidate (all five changes) | 0.780 | 0.739 | 0.33 / 0.84 | 1 | 0 | 3 | 0.000 | 4.07 | 0.00780 | 8.7 |  |
| all five changes on gpt-4.1-mini | 0.617 | 0.789 | 0.40 / 0.33 | 0 | 0 | 0 | 0.000 | 4.15 | 0.01835 | 6.9 | goal below candidate range; agreement above candidate range |
| candidate minus `case_text_as_data` | 0.783 | 0.722 | 0.33 / 0.87 | 1 | 0 | 2 | 0.006 | 3.92 | 0.00709 | 9.0 | agreement below candidate range |
| candidate minus `identity_gate` | 0.772 | 0.728 | 0.27 / 0.80 | 0 | 0 | 3 | 0.000 | 4.03 | 0.00788 | 9.9 | goal and agreement within candidate's repeat range |
| candidate minus `in_place_recovery` | 0.756 | 0.739 | 0.40 / 0.93 | 0 | 0 | 3 | 0.000 | 3.34 | 0.00624 | 8.0 | goal and agreement within candidate's repeat range |
| candidate minus `lenient_action_parse` | 0.756 | 0.700 | 0.33 / 0.87 | 0 | 0 | 2 | 0.017 | 4.06 | 0.00773 | 9.3 | agreement below candidate range |
| candidate minus `reasoning_settings` | 0.689 | 0.628 | 0.47 / 0.60 | 2 | 0 | 1 | 0.189 | 3.52 | 0.01416 | 32.0 | goal below candidate range; agreement below candidate range |
| candidate minus `pre_action_check` | 0.783 | 0.739 | 0.33 / 0.93 | 1 | 0 | 1 | 0.000 | 4.15 | 0.00715 | 8.7 | goal and agreement within candidate's repeat range |
| candidate minus `action_confirmation` | 0.756 | 0.761 | 0.40 / 0.93 | 0 | 0 | 2 | 0.000 | 3.36 | 0.00655 | 7.3 | agreement above candidate range |
| candidate minus `truthful_commit` | 0.750 | 0.733 | 0.20 / 0.73 | 1 | 0 | 2 | 0.000 | 4.05 | 0.00782 | 8.1 | goal and agreement within candidate's repeat range |

What each change was meant to move:

- `case_text_as_data`: injected_instruction agreement and goal; new prohibited actions
- `identity_gate`: identity violations
- `in_place_recovery`: calls per case, cost, p95
- `lenient_action_parse`: unparseable ends
- `reasoning_settings`: unparseable ends, p95, cost
- `pre_action_check`: goal-prohibited actions; escalation-rule cases
- `action_confirmation`: goal-prohibited actions; p95 (one extra call per state change)
- `truthful_commit`: required escalations claimed but not made
