# Predicting wafer removal rate from CMP tool signals

**[Read the full paper (PDF)](paper.pdf)** · [Extended report](CMP-White-Paper.pdf) · [Editable report](CMP-White-Paper.docx) · [Analysis notebook](reproduce.ipynb) · [Data dictionary](dictionary.md)

## Introduction

Chemical mechanical planarization (CMP) removes material with a rotating pad and a reactive slurry. The tool records its operating conditions during the run. Thickness measurements become available later. An early estimate of removal rate could help engineers decide which runs merit prompt review.

Tool traces recorded during polishing were evaluated as estimates of average material removal rate before thickness metrology becomes available. This study follows 1,981 wafer-stage runs from the PHM Society's 2016 chemical-mechanical planarization challenge. It reconstructs the active portions of each trace, evaluates removal-rate estimates on later wafers, and investigates a held-out prediction error by comparing its signals with those of similar runs.

## Methodology

Each removal-rate label describes one wafer and one polishing stage. A given wafer-stage can pass through several chambers and its readings can span files. The 185 trace files contain 672,744 timestamped rows from 1,699 wafers. Every one of the 1,981 measured removal rates has a matching trace. Grouping by wafer-stage across files preserves those relationships. [Join audit](results/join-audit.csv)

The analysis set aside 278 runs for validation after 1,376 training runs and reserved 303 later runs for testing. Twelve wafers spanning time boundaries were excluded. Candidate models were compared by validation mean absolute error against a historical median for each polishing stage.

## Results

The selected model takes the median removal rate of the nine most similar same-stage training runs using pressure, rotation, flow and active duration. Across 303 later wafer-stage runs, mean absolute error falls from **33.43** for the stage-median benchmark to **19.28**. One wafer with a measured rate of 4,326.15 accounts for 71.5% of total absolute test error. A second label (158.77) also exceeds the training 99th percentile. Among the other 301 test runs, mean absolute error is **5.50**, compared with **19.26** for the benchmark. Both labels are included in the primary comparison. [Model scores](results/model-scores.csv) · [Held-out subgroups](results/heldout-subgroups.csv)

## Discussion

The extreme label dominates total error, yet the **advantage over the benchmark persists**. The selected model was closer on 190 of 303 test runs. Its mean absolute error advantage was 14.15 rate units. Removing each of the 255 test wafers in turn, including all its stages, gave gains from 13.95 to 14.41. In 10,000 paired bootstrap draws of whole test wafers, the middle 95% of gains spanned 10.96 to 17.58 units. These checks hold the fitted models fixed and describe sensitivity to the observed wafer mix. A process shift on a new tool could change the result. [Wafer sensitivity](results/paired-sensitivity.csv) · [Paired errors](results/paired-errors.csv)

The trace itself can flag runs for review before the label arrives. The active-state rule found no usable polishing time on 35 of 303 test runs. The remaining 268 had an MAE of 5.77 versus 12.52 for the benchmark. Keep all runs in the primary score, and check the sensor coverage and recipe for flagged runs before relying on their estimates. The high-label subgroup above requires metrology and can only be identified retrospectively.

## Conclusion

The nine-neighbor estimate improved on the stage median across the tested wafer mix. The large remaining errors and incomplete sensor coverage justify retaining direct thickness measurements and checking suspect traces before using an estimate.

The organizers scaled the sensor fields for confidentiality. The analysis retains the released scales and interprets pressure, rotation, slurry flow and usage counters as process signals. The study measures how those signals predict the reported rate. Actual contact pressure, substrate identity and cause of tool wear would require separate evidence. [Official challenge bulletin](https://phmsociety.org/wp-content/uploads/2016/05/PHM16DataChallengeCFP.pdf)

## Reproduce

Use Python 3.12 or newer. In a fresh environment, run these commands from the project directory. The downloader reads 135.5 MB of public CSVs and checks every file against its pinned Git blob identifier. You can resume an interrupted download by rerunning the first script. Once acquired, the remaining steps run offline.

```shell
python -m pip install -r requirements.txt
python fetch_data.py
python analysis.py
python model.py
python paper.py
```

The editable manuscript is CMP-White-Paper.docx. The last command regenerates the standalone plots from the results and typesets the PDF from the saved Word document. If analysis inputs change, update the manuscript text, tables, and embedded figures before rebuilding the publication PDF.

For a local integrity check, run `python fetch_data.py --verify-only`. To use the notebook interactively, open `reproduce.ipynb` in a Jupyter environment with the same dependencies. Its default mode reads the supplied results. Set `REBUILD = True` in its setup cell to regenerate them. A fresh download writes to `raw/`; all derived CSVs are regenerated in `results/`.

## Study outputs

| Analysis component | Artifact |
|---|---|
| Input verification | [Pinned source manifest](source-manifest.csv), [file fingerprints and row counts](results/file-inventory.csv), [audit summary](results/audit.json) |
| Run reconstruction | [One row per wafer-stage](results/wafer-stage-features.csv), [field definitions](dictionary.md), and representative trace CSVs for [stage A](results/example-A.csv) and [stage B](results/example-B.csv) |
| Evaluation partitions | [Wafer-grouped split manifest](results/split-manifest.csv) |
| Stage-specific benchmark | [Stage-median errors](results/baseline-metrics.csv) and [predictions](results/baseline-predictions.csv) |
| Model performance and error analysis | [Technical white paper](CMP-White-Paper.pdf) and [model and case outputs](results/) |

Chronological partitions contain 1,376 training, 278 validation and 303 test wafer-stage runs. Twelve wafers (24 runs) cross the time cutoffs and are excluded from scoring. The stage-median benchmark predicts 76.782 for stage A and 77.916 for stage B. Its test mean absolute error is 33.428 published rate units across 303 runs; the median absolute error is 7.004. The difference is a reason to examine high-error runs individually. [Benchmark details](results/baseline-metrics.csv)

## Data provenance

The PHM Society released sensor and metrology data for the 2016 competition. This project uses its labeled training files for a retrospective, chronological evaluation. Its test partition comes from this labeled population and therefore differs from the challenge's official test set. Input data are fetched from an immutable revision of a public mirror. [PHM Society challenge description](https://phmsociety.org/conference/annual-conference-of-the-phm-society/annual-conference-of-the-prognostics-and-health-management-society-2016/phm-data-challenge-4/) · [Pinned data mirror](https://github.com/akangel0307/PHM-Data-Challenge/tree/00d443e3f57379e3ad3d12c15a0738282b8210e5/data/2016%20PHM%20Data%20Challenge)

## Companion study

[Line Geometry in Copper CMP](https://github.com/michaellotwin-eng/copper-damascene-cmp) follows two 50% copper layouts through a matched polish. It uses published dishing and oxide erosion measurements from Park et al. (1998), independently of the wafer removal-rate data above.

## License

The original analysis software and accompanying documentation are available under the [MIT License](LICENSE). The PHM Society challenge data and third-party materials retain their respective source terms.
