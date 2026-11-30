"""Regenerate the three manuscript figures from the published analysis results."""
from pathlib import Path
from manuscript_pdf import publication_pdf
import json
import math
import numpy as np
import pandas as pd
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
INK = "#17333C"
SUB = "#45606A"
RULE = "#C8D4D4"
TEAL = "#007A70"
GOLD = "#AD5B1F"
LIGHT = "#E0F0EC"
FONT = "Helvetica"
BOLD = "Helvetica-Bold"
CONTENT = 520


def label(c, x, y, s, size=9, font=FONT, color=INK, align="left"):
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    draw = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
    draw(x, y, str(s))


def line(c, x1, y1, x2, y2, color=RULE, width=0.6):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x1, y1, x2, y2)


def box(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, y, w, h, stroke=0, fill=1)


def figure_file(name, height, drawer):
    pdf = Canvas(str(FIG / name), pagesize=(CONTENT, height), invariant=1)
    pdf.setTitle(name.replace("-", " ").removesuffix(".pdf"))
    drawer(pdf)
    pdf.showPage()
    pdf.save()


def trace_panel(c, data, left, bottom, width, height, channel, max_value, color, upper_time,
                show_active=True):
    """Time on the horizontal axis; source-scaled signal on the vertical axis."""
    to_x = lambda t: left + width * float(t) / upper_time
    to_y = lambda v: bottom + height * float(v) / max_value
    if show_active:
        for t, dt, active in zip(data.elapsed, data.dt, data.active):
            if active and dt > 0:
                box(c, to_x(t), bottom, width*dt/upper_time, height, LIGHT)
    for y in [bottom, bottom+height]:
        line(c, left, y, left+width, y, width=0.4)
    for v in [0, max_value]:
        label(c, left-5, to_y(v)-2.6, f"{v:.0f}", 7.2, FONT, SUB, "right")
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(1.05)
    path = c.beginPath()
    last = None
    for row in data.itertuples(index=False):
        v = getattr(row,channel)
        if not np.isfinite(v):
            last = None
            continue
        x, y = to_x(row.elapsed), to_y(v)
        if last is None or row.elapsed-last[0]>3.01 or row.CHAMBER != last[1]:
            path.moveTo(x,y)
        else:
            path.lineTo(x,y)
        last = row.elapsed,row.CHAMBER
    c.drawPath(path)


def nice_max(m):
    if m<=0:
        return 1
    unit=10**math.floor(math.log10(m))
    return math.ceil(m/unit)*unit


def stage_traces(c, examples):
    left, width = 60, 447
    signals=[("MAIN_OUTER_AIR_BAG_PRESSURE","Outer pressure",TEAL),
             ("SLURRY_FLOW_LINE_C","Slurry line C",GOLD),
             ("STAGE_ROTATION","Stage rotation",SUB)]
    upper_time = math.ceil(max(a.elapsed.max() for a in examples.values())/50)*50
    max_vals = {key:nice_max(max(d[key].max() for d in examples.values())) for key,_,_ in signals}
    for group_no,(stage,g) in enumerate(examples.items()):
        top=361-group_no*185
        label(c,0,top,f"Stage {stage}",12,BOLD)
        label(c,56,top,f"Wafer {int(g.WAFER_ID.iloc[0])}",9,FONT,SUB)
        for i,(col,title,color) in enumerate(signals):
            y=top-39-i*38
            label(c,left,y+25,title,7.6,BOLD,color)
            trace_panel(c,g,left,y,width,21,col,max_vals[col],color,upper_time)
        y=top-115
        for t in range(0,int(upper_time)+1,100):
            label(c,left+width*t/upper_time,y-11,t,7.3,FONT,SUB,"center")
        label(c,left+width/2,y-26,"Elapsed time from first recorded sample (timestamp units)",8,FONT,SUB,"center")
    box(c, 0, 9, 11, 8, LIGHT)
    label(c,16,9,"Inferred active polishing interval",8.3,FONT,SUB)


def load_examples():
    return {s:pd.read_csv(OUT/f"example-{s}.csv").sort_values("elapsed") for s in "AB"}


def prediction_figure(c,test):
    ordered = test.sort_values("first_time",kind="stable").reset_index(drop=True)
    x0,y0=33,32
    w,h=183,100
    low,high=50,165
    tx=lambda v:x0+w*(v-low)/(high-low)
    ty=lambda v:y0+h*(v-low)/(high-low)
    label(c,0,149,"Measured versus estimated",9.5,BOLD)
    for tick in (60,100,140,160):
        line(c,tx(tick),y0,tx(tick),y0+h,width=.3)
        line(c,x0,ty(tick),x0+w,ty(tick),width=.3)
        label(c,tx(tick),y0-10,tick,7,FONT,SUB,"center")
        label(c,x0-4,ty(tick)-2,tick,7,FONT,SUB,"right")
    line(c,tx(low),ty(low),tx(high),ty(high),"#8B9B9A")
    line(c,x0,y0,x0+w,y0)
    line(c,x0,y0,x0,y0+h)
    label(c,tx(108),11,"Measured removal rate",8,FONT,SUB,"center")
    label(c,x0,136,"Estimated removal rate",7.5,FONT,SUB)
    right=291
    xx=lambda idx:right+202*idx/(len(ordered)-1)
    yy=lambda v:y0+h*(v+80)/160
    label(c,262,149,"Error over the holdout period",9.5,BOLD)
    label(c,right,136,"Estimated minus measured",7.5,FONT,SUB)
    for tick in (-80,-40,0,40,80):
        line(c,right,yy(tick),xx(len(ordered)-1),yy(tick),width=1 if tick==0 else .35)
        label(c,right-4,yy(tick)-2,tick,7,FONT,SUB,"right")
    for i in (1,100,200,len(ordered)):
        label(c,xx(i-1),y0-10,i,7,FONT,SUB,"center")
    label(c,right+101,11,"Chronological run number",8,FONT,SUB,"center")
    for i,r in ordered.iterrows():
        color=TEAL if r.STAGE=="A" else GOLD
        c.setFillColor(HexColor(color))
        if low<=r.AVG_REMOVAL_RATE<=high and low<=r.prediction<=high:
            c.circle(tx(r.AVG_REMOVAL_RATE),ty(r.prediction),1.35,stroke=0,fill=1)
        if -80<=r.error<=80:
            c.circle(xx(i),yy(r.error),1.35,stroke=0,fill=1)
    label(c,2,0,"Stage A",8,BOLD,TEAL)
    label(c,46,0,"Stage B",8,BOLD,GOLD)


def case_figure(c,traces):
    signals=[("STAGE_ROTATION","Stage rotation",94),("MAIN_OUTER_AIR_BAG_PRESSURE","Outer pressure",40)]
    for col,title,y in signals:
        label(c,60,y+38,title,8.2,BOLD)
        for role in ["peer","case"]:
            g=traces[traces.role==role]
            trace_panel(c,g,60,y,447,30,col,nice_max(traces[col].max()),
                        TEAL if role=="case" else GOLD,400,False)
    for tick in [0,100,200,300,400]:
        label(c,60+447*tick/400,29,tick,7.5,FONT,SUB,"center")
    label(c,284,16,"Elapsed time from first recorded sample (timestamp units)",8,FONT,SUB,"center")
    label(c,0,0,"Case wafer",8,BOLD,TEAL)
    label(c,68,0,"Comparison wafer",8,BOLD,GOLD)
    label(c,60+447*.27,146,"Chamber 4: positive rotation only on comparison wafer",7.5,FONT,GOLD)
    line(c,60+447*.32,141,60+447*.32,128,GOLD)


def main():
    examples = load_examples()
    selected = json.loads((OUT / "model-selection.json").read_text())["selected"]
    predictions = pd.read_csv(OUT / "model-predictions.csv")
    test = predictions[(predictions.split == "test") & (predictions.model == selected)]
    times = pd.read_csv(OUT / "split-manifest.csv")[["WAFER_ID", "STAGE", "first_time"]]
    test = test.merge(times, on=["WAFER_ID", "STAGE"], validate="one_to_one")
    traces = pd.read_csv(OUT / "case-traces.csv")
    figure_file("active-polishing-traces.pdf", 380, lambda c: stage_traces(c, examples))
    figure_file("heldout-predictions.pdf", 161, lambda c: prediction_figure(c, test))
    figure_file("troubleshooting-traces.pdf", 160, lambda c: case_figure(c, traces))
    publication_pdf(ROOT / "CMP-White-Paper.docx", ROOT / "CMP-White-Paper.pdf")


if __name__ == "__main__":
    main()
