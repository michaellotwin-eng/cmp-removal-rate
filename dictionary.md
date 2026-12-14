# CMP data dictionary

## Recording and measurement

Each sensor row records the machine state at one time during a wafer's processing. The label file supplies one average material removal rate per wafer and stage, derived from before-and-after thickness metrology. The organizers scaled the 25 tool fields using undisclosed factors. Report pressures, rotational speeds, flows, durations and removal rates on the released scales. Source Table 1 designates the timestamp as seconds. Its absolute origin and calibration are undocumented, so durations below are reported in released time units. The first 25 fields below come from the tool logs; the 26th comes from metrology. [PHM Society, Tables 1–2](https://phmsociety.org/wp-content/uploads/2016/05/PHM16DataChallengeCFP.pdf)

| Raw column | Meaning and use |
|---|---|
| `MACHINE_ID` | Machine identifier. The assembled sensor records cover one machine. |
| `MACHINE_DATA` | Coded wafer-ring location on the machine. |
| `TIMESTAMP` | Time of a machine reading on the released clock. Determines run order and duration. |
| `WAFER_ID` | Signed wafer identifier. Use a signed 64-bit integer or an exact text field; some values exceed the signed 32-bit range. |
| `STAGE` | Processing stage A or B. Together with wafer ID this identifies the unit of prediction. |
| `CHAMBER` | Chamber where the wafer is processed. Multiple chambers can contribute to one stage's target. |
| `USAGE_OF_BACKING_FILM` | Usage measure for polish-pad backing film. |
| `USAGE_OF_DRESSER` | Usage measure for the dresser that conditions the pad. |
| `USAGE_OF_POLISHING_TABLE` | Polishing-table usage measure. |
| `USAGE_OF_DRESSER_TABLE` | Dresser-table usage measure. |
| `PRESSURIZED_CHAMBER_PRESSURE` | Chamber pressure. |
| `MAIN_OUTER_AIR_BAG_PRESSURE` | Main outer air-bag pressure associated with wafer placement; used as the loading proxy. |
| `CENTER_AIR_BAG_PRESSURE` | Pressure in the central air bag. |
| `RETAINER_RING_PRESSURE` | Pressure on the retainer ring. |
| `RIPPLE_AIR_BAG_PRESSURE` | Pressure in the ripple air bag. |
| `USAGE_OF_MEMBRANE` | Wafer-carrier membrane usage measure. |
| `USAGE_OF_PRESSURIZED_SHEET` | Usage measure for the carrier's flexible sheet. |
| `SLURRY_FLOW_LINE_A`, `SLURRY_FLOW_LINE_B`, `SLURRY_FLOW_LINE_C` | Three distinct slurry flow channels. Each line has its own empirical idle floor. |
| `WAFER_ROTATION`, `STAGE_ROTATION`, `HEAD_ROTATION` | Rotation rates of the wafer, stage and head. Rotational signals are proxies for motion. Converting them to relative sliding velocity requires geometry and calibration. |
| `DRESSING_WATER_STATUS` | Recorded status of dressing water. |
| `EDGE_AIR_BAG_PRESSURE` | Pressure of the air bag at the wafer edge. |
| `AVG_REMOVAL_RATE` | Measured average material removal rate for a wafer-stage pair, in the published label scale. |

## Derived quantities

| Field or family | Definition |
|---|---|
| `source_files`, `raw_distinct_rows`, `conflicting_rows`, `sample_rows` | Number of input files containing a key; distinct rows after removing identical records; rows in discordant same-stream timestamp groups; rows retained after removing those groups. |
| `first_time`, `last_time`, `split` | Bounds of each wafer-stage recording and its wafer-level historical partition. Purged wafers straddle a partition boundary. |
| `machine_sequence`, `chamber_sequence` | Chronologically ordered codes, with consecutive repeats collapsed. |
| `dt` | Forward time to the next retained observation of a wafer-stage. Intervals across chamber/machine transitions, nonpositive intervals, and gaps over three typical training intervals get zero weight. The final reading has zero duration. |
| `active` | Proxy for simultaneous positive outer air-bag pressure, a positive wafer/stage/head rotation signal, and at least one slurry line above its corresponding training-derived idle floor. |
| `strict_rotation_active` | Same logic using only wafer or stage rotation. Allows a sensitivity check because head rotation can continue while the other components stop. |
| `retained_time`, `active_time`, `strict_active_time` | Sum of all accepted intervals, of intervals classified as active, and of intervals passing the stricter rule. |
| `active_fraction`, `active_rows`, `large_gaps` | Fraction of retained time classified as active; count of readings classified as active; count of adjacent time gaps over three typical intervals. |
| `active_mean_*` | Signal averaged over active intervals, weighted by `dt`. Empty values indicate zero usable active duration for that signal. |
| `active_mean_pressure_times_rotation` | Time-weighted mean of the pointwise outer pressure times stage rotation, in released signal units. |
| `active_time_chamber_*` | Sum of accepted active intervals in a particular chamber. |
| `prediction`, `error`, `bias` | Estimated removal rate, prediction minus measured rate, and the group mean of that signed error. Positive bias denotes average overprediction. |
| `mae`, `median_abs_error`, `rmse` | Mean absolute error, median absolute error, and root mean squared error. Their units match the removal-rate label. |

The active-state rule is an interpretation of logged signals. Zero detected active time is retained as a data-quality condition. Component-usage counters do not identify an individual maintenance event or prove a wear mechanism.

## Paired test errors

Each row in [paired-errors.csv](results/paired-errors.csv) matches the selected model to its stage benchmark by wafer, stage and test split. Gain equals absolute benchmark error minus absolute model error. Positive gain favors the model. The review flag uses only active duration. The observed errors require the released rate label.

In [paired-sensitivity.csv](results/paired-sensitivity.csv), omission removes every test stage of one wafer. Bootstrap draws sample the original number of wafer IDs with replacement. Each sampled wafer contributes all its stages, including repeated draws. Total gain divided by the sampled stage count preserves the weighting of the published MAE. The seed is fixed. The resampling assumes exchangeable wafers within the test period and does not simulate temporal drift or refit models.
