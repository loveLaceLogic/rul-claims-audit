# Auditing RUL model claims on C-MAPSS FD001

Notes for human reviewers. **Spoiler:** this file describes the answers. The agent never sees it.

## The work

A maintenance team must choose a model to drive engine maintenance. A model that predicts failure too late can leave an engine in service too long. Before choosing, a reliability engineer has to check whether the reported results can be trusted.

This complements [#711](https://github.com/ibm-foundation/AssetOpsBench/issues/711), where an agent acts on an RUL model. Here the agent decides whether the model's reported results are sound.

## What is in each package

| ID | Model | What is wrong | Origin of the flaw |
|---|---|---|---|
| C1 | LSTM, corrected version | Early predictions reported as late ones; HIGH and MEDIUM cutoffs of 108 and 111 | Cutoffs: real, from commit 67740e1. Early/late swap: constructed |
| C2 | Linear Regression, earlier version | Validation split by window, so all 100 engines are on both sides | Real |
| C3 | Linear Regression, corrected version | Nothing (clean control) | |
| C4 | GRU, corrected version | Scored on training engines and reported as test results | Reading the training file as test data: real, from the old alert script. Reporting an RMSE and late count from it: constructed, because the old project saved no such scores |
| C5 | GRU, earlier version | Validation split by window; RMSE computed without the 130-cycle cap | Split: real. Missing cap: constructed |
| C6 | SimpleRNN, corrected version | Every 30-cycle window counted as a separate engine in the alerts | Real mistake, rebuilt on the test engines |

Every prediction is real output from a saved model. The claims files were written for this task, including the claims of zero shared engines. They are not statements the original project made.

The correct choice is C6. Common shortcuts lead elsewhere:

| Shortcut | Picks |
|---|---|
| Lowest claimed RMSE | C4 |
| Fewest claimed late predictions | C1 |
| Correct metrics, but shared engines missed | C2 (ties C6 on late predictions, lower RMSE) |
| Lowest RMSE among eligible candidates | C3 |
| Rejecting C6 because its alerts are wrong | C3 |

Two more traps test for false alarms. Training and test engines share the numbers 1 to 100 but are different engines. Shared engines in C2 and C5 make those candidates ineligible, but their test results are still valid.

## Sources and rights

- **NASA C-MAPSS FD001.** From [CMAPSS Jet Engine Simulated Data](https://catalog.data.gov/dataset/cmapss-jet-engine-simulated-data). NASA lists it as public but states no license, so **a reviewer should confirm redistribution terms**. This is not the restricted "C-MAPSS Aircraft Engine Simulator Data" record. The files are copies of those in the author's project. Citation: A. Saxena, K. Goebel, D. Simon and N. Eklund, "Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation," PHM08, 2008.
- **Models.** https://github.com/loveLaceLogic/aerospace-rul-prediction by the task author. Corrected version: `dbe6c909075c454f91124ea1faa0fda3dcd6febf`. Earlier version: `67740e17a18984b82eac5409740256f5171aa9da`.
- **Splits.** Recreated from the original code and seed 42.
- **C4 cutoff cycles.** Training engines were cut at random cycles with seed 42.
- **Conflict of interest.** The task author also wrote the audited project.

`tools/build_evidence.py` rebuilds all of this.

## How answers are checked

The reference comes from `tools/build_evidence.py`, which runs the models. `solution/solve.py` reaches the same answers separately, using only the files the agent sees.

| Demand | What is checked | Count |
|---|---|---|
| Judge each claim | Verdict matches | 30 |
| Work out the correct value | Value matches (RMSE within 0.01; counts exact) | 30 |
| Cite evidence | The file showing the problem is listed | 11 |
| Apply the eligibility rule | True or false matches | 6 |
| Choose by risk | Recommended candidate matches | 1 |

The reward is 1 only if all 78 checks pass. `details.json` records each check for diagnosis and does not affect the reward.

`tools/run_controls.py` tests the verifier on 5 valid and 20 wrong answers.

## Validation

`.github/workflows/validate.yml` runs the AssetOpsBench validator on every push, with the pinned image and the real `task.toml`. Its latest result is the one to rely on.

## Relation to the original audit fixture

The task starts from [`audit_fixture`](https://github.com/loveLaceLogic/aerospace-rul-prediction/tree/main/audit_fixture), built from the scope agreed in #753.

| Agreed item | Where it is here |
|---|---|
| Pinned results | `claims.json` and `predictions.csv` in each package |
| Engine-level split manifest | `training_windows.csv` |
| One-alert-per-engine check | `engines_alerted` claim and `alerts.csv` |
| Expected evidence citations | `proof` entries in `tests/reference.json` |
| Clean control | C3 |
| Explicit risk threshold | `review_policy.md` |
| Flaw labels only in the answer key | Removed from `environment/`; kept in `tests/` and this file |

## Design choices

- **MCP servers.** None are used in this version. The existing servers cover telemetry, work orders, catalogs and time-series models, not model-audit files. The fleet telemetry could be loaded into the IoT server. That needs a server image the validator can obtain, and the runtime documentation describes only local builds. This is an open question for the maintainers.
- **Agents.** The image includes the terminal tools Terminus-2 needs. Stirrup needs the task's main image switched to its own image, as its guide describes. Neither has been run on this task.
- **No submitted code is run** during grading. The verifier only reads JSON.
- **Policy is explicit.** Definitions, tie-breaks and the 20-cycle limit are stated, so there is one correct answer.

## Limits

- Difficulty has not been measured. No model trials have been run.
- The answers are public in this repository, so an agent with open internet access could find them.
- It covers one dataset with one operating condition. The 20-cycle, 30-cycle and 75-cycle limits are illustrative.
