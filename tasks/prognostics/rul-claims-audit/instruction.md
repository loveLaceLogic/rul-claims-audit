# Audit six RUL models before one is deployed

You support the maintenance team for a fleet of 100 turbofan engines. Six candidate models predict each engine's remaining useful life (RUL) in cycles. Each came with a package of evidence and a list of claims about its performance. Check every claim against the evidence, then recommend one candidate.

## Inputs

Everything is in `/app/data`:

- `review_policy.md`: definitions, verdicts and the selection rule. Follow it exactly.
- `fleet/`: the NASA C-MAPSS FD001 files.
- `candidates/C1` to `candidates/C6`: one evidence package each.

Do not change the input files. You may use any method and write any code you need.

## Output

Write `/app/output/audit.json` in this form. The values here only show the format:

```json
{
  "candidates": {
    "C1": {
      "claims": {
        "shared_engines": {"verdict": "supported", "value": 0, "evidence": []},
        "test_rmse": {"verdict": "contradicted", "value": 12.34, "evidence": ["candidates/C1/predictions.csv"]},
        "late_predictions": {"verdict": "supported", "value": 10, "evidence": []},
        "engines_alerted": {"verdict": "supported", "value": 100, "evidence": []},
        "high_priority_engines": {"verdict": "supported", "value": 10, "evidence": []}
      },
      "eligible": true
    }
  },
  "recommended_candidate": "C1"
}
```

- Include all six candidates and all five claims for each.
- `verdict` is `supported`, `contradicted` or `not_verifiable`.
- `value` is the correct value you worked out from the evidence, not the claimed one. Use `null` with `not_verifiable`, and only then. Give `test_rmse` to two decimal places and the others as whole numbers.
- `evidence` lists one to three files that show why a claim is `contradicted` or `not_verifiable`, as paths relative to `/app/data`. At least one must be the file in that candidate's package where the problem can be seen. It may be empty for `supported` claims.
- `eligible` is `true` or `false` under the policy.
- `recommended_candidate` is one candidate ID.

The audit passes only if every verdict, value, required evidence entry, eligibility decision and the recommendation are correct.
