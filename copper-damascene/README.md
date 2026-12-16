# Can equal copper density predict equal CMP topography?

**No for this matched pair.** Under the same single-step polish, widening a 50% copper line array from 20 to 1,000 µm pitch increased copper dishing and reduced oxide erosion. Both differences are large enough to read clearly. The paper does not give a nanometer scale for these plots, so whether either difference would fail a fabrication specification remains open.

[One-page memo](memo.pdf) · [Four digitized points](digitized.csv) · [Python analysis](study.py) · [Source PDF, page 5](https://boning.mit.edu/wp-content/uploads/2022/11/Pattern-and-Process-Dependencies-in-Copper-Damascene-Chemical-Mechanical-Polishing-Processes.pdf#page=5)

![Separate normalized comparisons for copper dishing and oxide erosion at 20 and 1,000 micrometers pitch](matched-pitches.png)

## One matched test

T. Park et al., *Pattern and Process Dependencies in Copper Damascene Chemical Mechanical Polishing Processes*, VMIC, Santa Clara, June 1998. See Table 1b and §II for conditions and metrology, §III for normalization, and Figures 5 and 6 for the data.

I chose the widest pitch separation visible for **both** outcomes on the same process. The smaller pitches shown only for dishing would break the match. The single-step S series spans nearly the full erosion scale and reaches the dishing maximum at the coarse end. This is a deliberately high-contrast counterexample selected after inspecting the plots. It cannot estimate a typical effect across layouts.

| Mask 2b, vertical lines | Fine | Coarse |
|---|---:|---:|
| Nominal pitch | 20 µm | 1,000 µm |
| Copper width | 10 µm | 500 µm |
| Oxide space | 10 µm | 500 µm |
| Copper fraction | 0.50 | 0.50 |
| Fig. 5 right, normalized copper dishing | 0.19 | 1.00 |
| Fig. 6 right, normalized oxide erosion | 1.00 | 0.02 |

Both use experiment 2, process S (×), S2 consumables, 3 psi down force, 2.85 psi back pressure, 285 rpm orbital speed and a target of 0% overpolish. The authors do not specify the elapsed time or proprietary consumable details. A common clearing target does not ensure equal local time after clearing.

* **Dishing** measures how far the copper low point lies below the adjacent final oxide surface. The authors used a Tencor P10 profilometer.
* **Erosion** measures oxide thickness lost between deposition and the final surface. The authors used a Tencor UV1250 optical tool.

Each marker averages nine dies at a site. Each plot is normalized to its own observed maximum. A reading of 1.00 means the largest plotted response, **not** removal of the entire layer. Do not add the two responses or compare their absolute physical magnitudes.

## Reproduce

Run inside this folder with Python 3.12. The default run checks the CSV against the saved coordinates, prints the paired results and regenerates both the PNG and the one-page PDF offline after installation.

```sh
python -m pip install -r requirements.txt
python study.py
```

To repeat the digitization, save the [original MIT PDF](https://boning.mit.edu/wp-content/uploads/2022/11/Pattern-and-Process-Dependencies-in-Copper-Damascene-Chemical-Mechanical-Polishing-Processes.pdf) as `park.pdf` and run the command below. This rewrites the CSV and regenerates the outputs. The source file is fingerprinted because a different PDF export can reorder the vector objects.

```sh
python study.py --source park.pdf
```

### How to audit a point

The CSV records the source, panel, marker, mask, recipe, instrument, axes and bounds for each reading. All `_pt` coordinates are PDF points measured from the lower left. With the pinned PDFium binding, `cross_index` is the zero-based index of the first diagonal in the page's object list. Its next object supplies the second diagonal. The S crosses appear after the M stars, which also have vertical and horizontal strokes. This distinguishes the nearly superimposed marks at 1,000 µm in Figure 6. The script uses the center of both diagonal bounding boxes and checks their agreement.

* Read the frame centerlines from page 5, objects 292–295 (Fig. 5) and 764–767 (Fig. 6). The logarithmic x ranges are 1–1,000 and 10–1,000 µm respectively. Interpolate in log10 pitch between frame edges. The fine readings recover 20.009 and 19.992 µm. Use the corresponding nominal tick values for the geometry. For a visual x allowance divide or multiply `x_read_um` by `x_factor`, derived from half a marker width plus one frame stroke on the log axis. This describes reading precision, not fabrication tolerance.
* For each linear y axis, compute `normalized = (y_pt - bottom_pt) / (top_pt - bottom_pt)`. Extra digits in the CSV support recalculation. Use two decimals for interpretation.
* Allow half a marker height plus one frame stroke, divided by plot height. For dishing this is (2.34 + 0.40)/141.15 and for erosion (2.47 + 0.42)/149.18. Rounding each up to the next hundredth gives **±0.02**. These deliberately conservative visual allowances exclude process, measurement and sampling variation.
* Subtract fine from coarse within each panel. Add both endpoint allowances for a worst-case **±0.04** per difference. The observed changes are **+0.81** and **−0.98**. Even doubling the reading allowance leaves both signs unchanged. The figure clips whiskers at 0 and 1. The test retains the whole allowance.

## Why a paired test is enough here

Any density-only function must return the same value for these two layouts under fixed conditions. At least one absolute error must be at least half their separation. Even after subtracting both reading allowances, that lower bound is **0.38 for dishing** and **0.46 for erosion**, rounded down. This holds even for a nonlinear rule.

The pitch sweep varies geometry only at 50% copper. The separate density sweep varies fraction only at 250 µm pitch. Holding out the 250 µm group leaves no density variation for training. Holding out another pitch tests only one density. A curve fit along the 50% slice could describe interpolation, but it would not test whether adding geometry improves a density rule across densities. The published averages also lack wafer-level scatter. No model fit, significance test or random point split is used here.

For periodic lines, fraction = width / pitch and pitch = width + space. Width and space both increased 50-fold. Edge count per unit distance also changed, and site surroundings may differ. The data identify a **layout-scale difference** without isolating pitch as the cause.

## Smallest confirming structure

Use two adjacent 5 × 5 mm fields with identical outer dummy fill, orientation and stack. Place 250 periods of 10/10 µm line/space in one and five periods of 500/500 µm in the other. Center a copper line in each field. Swap field positions on alternating dies to balance location. Verify printed widths and gaps, keep the polish and endpoint fixed and record actual clear and stop times.

Measure central copper recess by profilometry and adjacent oxide loss by registered pre/post thickness measurements in nm. Pair fields by die, then average differences by independently polished wafer. Start with three wafers to estimate scatter and size further replication from that scatter. Set separate practical tolerances before measuring. An interval wholly outside a tolerance band indicates a consequential difference. An interval inside the band supports local equivalence. Overlap with a boundary is inconclusive.

These two fields answer the equal-density question. A future predictive test would need several densities repeated at each of at least three pitches, with one pitch withheld in full.
