# UniFinder AI — Multi-Agent Evaluation Report

- **Run Timestamp (UTC)**: `2026-12-05T08:33:29Z`
- **Mode**: `full_live_and_local`
- **Scenarios Executed**: `60`

## Aggregate Measured Metrics

| Metric | Measured Value | Raw Counts |
|---|---:|---:|
| Task-Completion Rate | **100.0%** | 60 / 60 |
| Tool-Call Success Rate | **100.0%** | 98 / 98 |
| Structured-Output Success | **100.0%** | 60 / 60 |
| Hallucination Rate | **0.0%** | 0 / 43 |
| Guardrail Blocking Rate | **100.0%** | 7 / 7 (FP: 0.0%) |
| Response Latency (mean / p50 / p95) | **1904.41 / 0.44 / 13113.13 ms** | 60 samples |
| Cost Per Request | **$0.000000 USD** | Free-tier / local fallback |

## Per-Agent Breakdown

| Agent / Module | Scenarios | Passed | Completion Rate | Mean Latency (ms) |
|---|---:|---:|---:|---:|
| `guardrail_safety` | 12 | 12 | 100.0% | 0.05 |
| `discovery_agent` | 15 | 15 | 100.0% | 0.5 |
| `country_job_intel_agent` | 8 | 8 | 100.0% | 1115.74 |
| `visa_roi_scholarship_agent` | 10 | 10 | 100.0% | 198.4 |
| `sop_crag_agent` | 8 | 8 | 100.0% | 0.3 |
| `full_orchestrator` | 7 | 7 | 100.0% | 14763.48 |

## Failed Scenarios

None — all executed scenarios passed.
