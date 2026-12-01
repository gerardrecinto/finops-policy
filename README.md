# finops-policy-lab

**Live site:** [https://gerardrecinto.github.io/finops-policy/](https://gerardrecinto.github.io/finops-policy/)

Normalize cloud bills to the FOCUS column set, query them with SQL, size commitments, and stop expensive changes before apply.

| Piece | Files |
|---|---|
| Billing data engineering | `finops/focus.py` maps AWS CUR, Azure, and GCP export rows to FOCUS columns (`BilledCost`, `EffectiveCost`, `ListCost`, `CommitmentDiscountId`, `Tags`) |
| SQL | `sql/queries.sql`: cost by service, untagged spend, effective savings rate, commitment coverage, daily spike detection |
| Commitments | `finops/commitment.py` sizes a savings plan or committed use discount from hourly spend: commit to a low percentile, report utilization and saving, show what over-committing costs |
| Bare-metal fleet | `finops/fleet.py`, `examples/`: cost per workload (rent, or capex over its life plus colo and power), cheapest provider for a capacity need, and refresh break-even that ignores sunk cost. `python -m finops.fleet cost examples/fleet.csv` |
| OPA | `policy/cost.rego` and tests: required tags, expensive instance families need an exception, block a plan that raises monthly cost over a limit (Infracost output) |
| Sentinel | `policy/cost.sentinel`: the same tag rule for HCP Terraform |
| Infracost | `infracost.yml`, `scripts/check-plan.sh`: price the plan, then run the OPA policy on plan and cost together |
| Azure and GCP budgets | `terraform/main.tf`: monthly budgets with actual and forecast alerts |

```bash
python -m pytest -q tests
opa test policy -v
```

## Verified
- 15 pytest tests pass. They load AWS, Azure, and GCP rows into SQLite and run every query, and check the fleet cost, provider comparison and refresh math by hand.
- 4 OPA tests pass (opa 1.22). `shellcheck` and `terraform fmt` are clean.
