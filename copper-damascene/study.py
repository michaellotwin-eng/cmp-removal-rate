"""Rebuild the matched comparison offline, or re-extract it from Park et al."""
import argparse
import csv
import hashlib
import math
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdf
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
SOURCE = "https://boning.mit.edu/wp-content/uploads/2022/11/Pattern-and-Process-Dependencies-in-Copper-Damascene-Chemical-Mechanical-Polishing-Processes.pdf"
SHA256 = "4fbdd94f24e4f7c1cacdc4d13513d314ac0ac809de4585d29236cddbce8c981a"
# PDFium page-5 object indices, verified visually on the right panels.
# First frame edge, first diagonal of each Process S cross, left x tick.
PANELS = {
    "Cu dishing": (5, 292, (521, 551), 1, "Tencor P10"),
    "Oxide erosion": (6, 764, (911, 941), 10, "Tencor UV1250"),
}
MATCH = dict(source="Park et al. VMIC 1998", pdf_page=5, panel="right",
             experiment=2, process="S", marker="x", steps=1, consumables="S2",
             down_force_psi=3, orbital_rpm=285, back_pressure_psi=2.85,
             target_overpolish_pct=0, polish_time_s="not reported", dies_per_site=9,
             mask="2b vertical lines", cu_fraction=0.5, x_axis="Pitch",
             x_unit="um", x_scale="log10", x_max_um=1000, y_scale="linear",
             y_min=0, y_max=1, y_unit="dimensionless fraction of plot maximum",
             source_url=SOURCE)


def require(test, message):
    if not test:
        raise ValueError(message)


def extract(path):
    """Read only the four selected crosses. Coordinates are PDF points, origin lower left."""
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SHA256, "Unexpected PDF revision")
    with pdf.PdfDocument(data) as doc:
        page = doc[4]
        objects = list(page.get_objects())

        def geometry(i):
            l, b, r, t = objects[i].get_bounds()
            return tuple(round(v, 4) for v in ((l+r)/2, (b+t)/2, r-l, t-b))

        for name, (fig, start, indices, xmin, tool) in PANELS.items():
            bottom, top, left, right = [geometry(start+i) for i in range(4)]
            for pitch, i in zip((20, 1000), indices):
                x, y, w, h = geometry(i)
                require(geometry(i+1) == (x, y, w, h) and 5 < w < 5.5 and 4 < h < 5,
                        "Expected two matching diagonal strokes")
                # The previous Process M stars also have horizontal and vertical strokes.
                # At the right edge of Fig. 6 the two series almost coincide.
                row = dict(outcome=name, figure=fig, pitch_um=pitch,
                           cu_width_um=pitch/2, oxide_space_um=pitch/2,
                           metrology=tool, x_min_um=xmin, y_axis="Normalized " + name.split()[1].title(),
                           cross_index=i, x_pt=x, y_pt=y, left_pt=left[0], right_pt=right[0],
                           bottom_pt=bottom[1], top_pt=top[1], w_pt=w, h_pt=h,
                           frame_w_pt=left[2], frame_h_pt=bottom[3], **MATCH)
                yield {**row, **calibrate(row)}


def calibrate(row):
    v = lambda key: float(row[key])
    dx = v("right_pt") - v("left_pt")
    dy = v("top_pt") - v("bottom_pt")
    decades = math.log10(v("x_max_um") / v("x_min_um"))
    pitch = v("x_min_um") * 10 ** ((v("x_pt") - v("left_pt")) * decades / dx)
    y = (v("y_pt") - v("bottom_pt")) / dy
    # A visual reading allowance, deliberately larger than vector rounding.
    x_factor = 10 ** ((v("w_pt")/2 + v("frame_w_pt")) * decades / dx)
    u = math.ceil(100 * (v("h_pt")/2 + v("frame_h_pt")) / dy) / 100
    return dict(x_read_um=round(pitch, 3), x_factor=round(x_factor, 4),
                normalized=round(y, 6), read_bound=u)


def compare(rows, *, verbose=True):
    require(len(rows) == 4, "Expected two pairs")
    result = {}
    for name, (fig, _, indices, xmin, tool) in PANELS.items():
        pair = sorted((r for r in rows if r["outcome"] == name), key=lambda r: float(r["pitch_um"]))
        require(len(pair) == 2, "Missing pair")
        for row, p, index in zip(pair, (20, 1000), indices):
            expected = dict(figure=fig, pitch_um=p, cross_index=index, metrology=tool,
                            x_min_um=xmin, cu_width_um=p/2, oxide_space_um=p/2, **MATCH)
            require(all(str(row[k]) == str(v) for k, v in expected.items()), "Unmatched layout or process")
            c = calibrate(row)
            require(all(float(row[k]) == v for k, v in c.items()), "Calibration mismatch")
            require(abs(c["x_read_um"]/p - 1) < 0.002 and 0 <= c["normalized"] <= 1,
                    "Check the axes or cross selection")
        a, b = [float(r["normalized"]) for r in pair]
        u, v = [float(r["read_bound"]) for r in pair]
        delta, bound = b-a, u+v
        gap = max(0, abs(delta) - bound)
        if verbose:
            print(f"{name}: {a:.4f} -> {b:.4f}, change {delta:+.4f}, bound +/-{bound:.2f}, "
                  f"resolved={gap > 0}, minimum worst error for equal predictions {gap/2:.4f}")
        result[name] = (a, b, u, v, delta, bound)
    return result



INK, GRAY, RULE = "#152F42", "#415C6C", "#D6E0E3"
CU, OX = "#AC4719", "#006B70"


def label(c, x, y, s, size=10, color=INK, bold=False, align="left"):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align](x, y, s)


def line(c, x, y, X, Y, color=RULE, width=0.6):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x, y, X, Y)


def chart(c, result):
    """Draw each outcome on its own normalized scale."""
    for j, (name, (a, b, u, v, delta, bound)) in enumerate(result.items()):
        y = 193 - 107*j
        color = [CU, OX][j]
        label(c, 0, y, ["Copper dishing", "Oxide erosion"][j], 13, color, True)
        label(c, 528, y, f"Change  {delta:+.2f}  ±  {bound:.2f}", 11, color, True, "right")
        for tick in range(5):
            x = 130 + 87*tick
            line(c, x, y-56, x, y-12)
            label(c, x, y-70, f"{tick/4:g}", 8.5, GRAY, align="center")
        for i, (pitch, value, err) in enumerate([(20, a, u), (1000, b, v)]):
            row = y-23-23*i
            label(c, 0, row-3.5, f"{pitch:,} µm pitch", 10)
            line(c, 130, row, 478, row)
            x = 130+348*value
            # Truncate the drawn interval at the published 0 and 1 limits.
            lo, hi = 130+348*max(0, value-err), 130+348*min(1, value+err)
            line(c, lo, row, hi, row, color, 1.4)
            for end in (lo, hi):
                line(c, end, row-4, end, row+4, color, 1.4)
            c.setFillColor(HexColor(color))
            c.circle(x, row, 3.4, fill=1, stroke=0)
            label(c, 528, row-3.5, f"{value:.2f}", 11, color, True, "right")
    line(c, 0, 104, 528, 104)


def make_figure(result):
    buf = BytesIO()
    c = Canvas(buf, pagesize=(600, 344), invariant=1)
    c.translate(36, 71)
    label(c, 0, 245, "At 50% copper, the two defects move in opposite directions", 17, INK, True)
    label(c, 0, 225, "Single-step process S     /     Equal line and space widths     /     Change = 1,000 µm minus 20 µm", 10, GRAY)
    chart(c, result)
    label(c, 0, -8, "Each axis is a fraction of its own plot maximum. Compare pitches within each panel.", 10, INK, True)
    label(c, 0, -24, "Whiskers show reading bounds (±0.02), clipped at the axis limits. They exclude process variation.", 9.5, GRAY)
    label(c, 0, -45, "Park et al.   /   VMIC 1998   /   Figures 5 and 6, right panels   /   Nine-die site averages", 9, GRAY)
    c.save()
    with pdf.PdfDocument(buf.getvalue()) as doc:
        doc[0].render(scale=3).to_pil().save(ROOT / "matched-pitches.png")


def make_memo(result):
    c = Canvas(str(ROOT / "memo.pdf"), pagesize=(612, 792), invariant=1)
    c.setTitle("When equal copper density gives unequal CMP outcomes")
    c.setAuthor("Copper damascene CMP study")
    label(c, 42, 750, "PROCESS ENGINEERING     /     COPPER DAMASCENE CMP", 9, OX, True)
    label(c, 570, 750, "EVIDENCE MEMO     01 / 01", 9, GRAY, True, "right")
    line(c, 42, 738, 570, 738, OX, 1.1)
    label(c, 42, 706, "Equal copper density can hide a trade-off", 23, INK, True)

    def paragraph(y, s, size=10.6, leading=14):
        for ln in simpleSplit(s, "Helvetica", size, 528):
            label(c, 42, y, ln, size)
            y -= leading
        return y

    paragraph(682, "At 50% copper, the wider pattern showed deeper copper recesses and less oxide loss. A rule that sees only copper fraction gives both layouts the same prediction for each defect. It misses both changes.", 11.5, 15)
    paragraph(631, "The two arrays have 10/10 and 500/500 µm copper lines/oxide spaces. Both were polished with process S in experiment 2, a single step using S2 consumables, 3 psi down force, 2.85 psi back pressure and 285 rpm orbital speed. The target was just clear (0% overpolish). Local clearing time could still differ.")
    c.saveState()
    c.translate(42, 376)
    chart(c, result)
    c.restoreState()
    paragraph(370, "Changes subtract the 20 µm value from the 1,000 µm value. Each scale uses its own plot maximum. Whiskers show ±0.02 reading bounds, clipped to the axis. These are nine-die means without reported dispersion.", 9.5, 12)

    lower = [math.floor(100*(abs(d)-b)/2)/100 for *_, d, b in result.values()]
    y = 325
    for title, body in [
        ("What the plots establish",
         f"Even allowing for reading error, any common prediction must miss at least one layout by at least {lower[0]:.2f} for dishing and {lower[1]:.2f} for erosion on their respective scales. The plots cannot establish statistical significance or a loss in nanometers. Pitch, line width and oxide spacing all grew 50-fold. Their individual effects cannot be separated."),
        ("When to use density alone",
         "Use copper fraction for screening only within a qualified range of widths, gaps, neighborhood patterns and polish conditions. Verify that errors on unseen pitches fit separate dishing and erosion budgets. For a change in line scale, measure both outcomes. One density sweep at one pitch cannot validate transfer across pitches."),
        ("Smallest follow-up",
         "Place the two line patterns in equal-size fields with identical surroundings. Swap their positions across dies. Repeat on independent wafers. Measure central-line recess and oxide loss in nm. Compare paired differences by wafer against a separate tolerance for each defect.")
    ]:
        label(c, 42, y, title, 12.5, OX, True)
        y = paragraph(y-17, body) - 13
    require(y >= 47, f"Memo overflow: {y}")
    line(c, 42, 60, 570, 60)
    label(c, 42, 44, "T. Park et al.  /  Pattern and Process Dependencies in Copper Damascene Chemical Mechanical Polishing Processes", 8.8, GRAY)
    label(c, 42, 31, "VMIC 1998   /   Table 1b, sections II-III and Figures 5-6 (right panels)   /   Open MIT source PDF", 8.8, OX, True)
    c.linkURL(SOURCE, (42, 27, 570, 55), relative=0)
    c.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Rebuild the CSV using the original MIT PDF")
    args = parser.parse_args()
    path = ROOT / "digitized.csv"
    if args.source:
        rows = list(extract(args.source))
        compare(rows, verbose=False)
        with path.open("w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with path.open(encoding="utf-8", newline="") as f:
        result = compare(list(csv.DictReader(f)))
    make_figure(result)
    make_memo(result)


if __name__ == "__main__":
    main()
