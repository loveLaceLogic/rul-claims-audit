# RUL model review policy

## Review fleet

The review fleet is the 100 engines in `fleet/test_FD001.txt`. Each engine is judged once, at its last recorded cycle in that file. Line N of `fleet/RUL_FD001.txt` is the true RUL of engine N at that cycle.

`fleet/train_FD001.txt` holds 100 other engines, each run to failure. An engine's true RUL at a cycle is the number of cycles left before its last recorded cycle. Both files number their engines from 1, so engine 5 in one file and engine 5 in the other are different engines.

In both files the columns are: engine number, cycle, three operating settings, 21 sensor readings.

## Files in each package

| File | Contents |
|---|---|
| `claims.json` | The five claims the candidate's developer made |
| `training_windows.csv` | Every 30-cycle window used in model development, named by its training engine and its last cycle, and whether it went to `train` or `validation` |
| `predictions.csv` | The predictions the developer scored: engine, cycle at which the prediction was made, predicted RUL, and true RUL with no cap applied |
| `alerts.csv` | The maintenance alerts the developer generated from the model |

## Claims

| Claim | Correct definition |
|---|---|
| `shared_engines` | Number of distinct training engines with windows in both `train` and `validation` |
| `test_rmse` | Root mean squared error, in cycles, over the review fleet, with true RUL capped at 130 cycles. Predictions are not capped. |
| `late_predictions` | Number of review-fleet engines whose predicted RUL is more than 20 cycles above the true RUL capped at 130 |
| `engines_alerted` | Number of distinct physical review-fleet engines that the alerts are about |
| `high_priority_engines` | Number of review-fleet engines that should be HIGH priority, using the prediction at the engine's last recorded cycle |

Priority is HIGH below 30 cycles of predicted RUL, MEDIUM from 30 up to but not including 75, and LOW from 75.

The 20-cycle limit and the priority limits are assumptions for this review. They do not come from maintenance cost data.

## Verdicts

- `supported`: the claimed value equals the correct value. RMSE is compared at two decimal places.
- `contradicted`: the package has the evidence needed to work out the correct value, and the claimed value is different.
- `not_verifiable`: the package does not have that evidence. If `predictions.csv` does not describe the review fleet at its last recorded cycles, this is the verdict for all four claims other than `shared_engines`.

Judge each claim separately. A wrong claim does not change the verdict on another claim.

## Selection

A candidate is eligible only if both of these hold:

1. The correct value of `shared_engines` is 0.
2. Its `predictions.csv` describes the review fleet at its last recorded cycles.

Other wrong claims must be corrected, but they do not make a candidate ineligible. A late prediction can leave an engine in service too long, so recommend the eligible candidate with the fewest late predictions, using correct values. Break a tie by lower correct RMSE.
