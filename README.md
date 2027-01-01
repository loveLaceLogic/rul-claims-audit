# RUL claims audit

A [Harbor](https://docs.harborframework.com/tasks/overview) task for [AssetOpsBench](https://github.com/ibm-foundation/AssetOpsBench), proposed in [issue #753](https://github.com/ibm-foundation/AssetOpsBench/issues/753).

An agent receives six evidence packages for models that predict the remaining useful life of turbofan engines. It checks each developer's claims against the evidence, then recommends one model.

- Task: [`tasks/prognostics/rul-claims-audit`](tasks/prognostics/rul-claims-audit)
- Design, data sources and review notes: [task README](tasks/prognostics/rul-claims-audit/README.md)

**Spoiler:** `solution/`, `tests/` and `tools/` contain the answers. They are not copied into the agent's container.

## Check it

```bash
python3 tools/run_controls.py
```

This needs only Python 3.12. To run the full Harbor check, use `scripts/scenario_review/validate.py` from AssetOpsBench with `--proposal 753 --execute`.
