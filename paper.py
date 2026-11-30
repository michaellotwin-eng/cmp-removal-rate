"""Build the white paper and standalone vector figures from the results directory."""
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
PAGE = (612, 792)
INK = "#17333C"
SUB = "#45606A"
RULE = "#C8D4D4"
TEAL = "#007A70"
GOLD = "#AD5B1F"
LIGHT = "#E0F0EC"
WHITE = "#FFFFFF"
FONT = "Helvetica"
BOLD = "Helvetica-Bold"
SERIF = "Times-Roman"
MARGIN = 46
CONTENT = 520
SOURCE = "https://phmsociety.org/wp-content/uploads/2016/05/PHM16DataChallengeCFP.pdf"
DATA = "https://github.com/akangel0307/PHM-Data-Challenge/tree/00d443e3f57379e3ad3d12c15a0738282b8210e5/data/2016%20PHM%20Data%20Challenge"
PRESTON = "https://www.nanofab.utah.edu/assets/svn/__svn__/equipment/public/cmp/strasbaugh-6ec/SOP/CMP%2BSOP%2Bin%2BPDF%2BFormat/CMP%2BSOP%2Bin%2BPDF%2BFormat.pdf"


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


def paragraph(c, x, top, width, words, size=11, leading=15, color=INK, font=SERIF):
    style = ParagraphStyle("body", fontName=font, fontSize=size, leading=leading, textColor=HexColor(color))
    p = Paragraph(words, style)
    _, h = p.wrap(width, 1000)
    p.drawOn(c, x, top-h)
    return top-h


def heading(c, y, text):
    label(c, MARGIN, y, text, 15, BOLD)
    return y-11


def header(c, n, section):
    label(c, MARGIN, 754, "MICHAEL LOTWIN", 8.3, BOLD, TEAL)
    label(c, 566, 754, section.upper(), 8.3, FONT, SUB, "right")
    line(c, MARGIN, 744, 566, 744, TEAL, 1)
    line(c, MARGIN, 46, 566, 46)
    label(c, MARGIN, 31, "CMP removal-rate estimation  /  PHM Society 2016 data", 8, FONT, SUB)
    label(c, 566, 31, f"{n}  /  4", 8, BOLD, SUB, "right")


def figure_file(name, height, drawer):
    pdf = Canvas(str(FIG / name), pagesize=(CONTENT, height), invariant=1)
    pdf.setTitle(name.replace("-", " ").removesuffix(".pdf"))
    drawer(pdf)
    pdf.showPage()
    pdf.save()


def in_page(c, top, height, draw):
    c.saveState()
    c.translate(MARGIN, top-height)
    draw(c)
    c.restoreState()
    return top-height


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


def validation_table(c, x, top, widths, headings, rows):
    positions=np.cumsum([x]+widths[:-1]).tolist()
    box(c,x,top-21,sum(widths),21,"#EBF1F1")
    for i,h in enumerate(headings):
        label(c,positions[i]+(5 if i==0 else widths[i]-5),top-14,h,8,BOLD,SUB,("left" if i==0 else "right"))
    y=top-21
    for row in rows:
        for i,item in enumerate(row):
            label(c,positions[i]+(5 if i==0 else widths[i]-5),y-14,str(item),9,
                  FONT if i else BOLD,INK,"left" if not i else "right")
        y-=21
        line(c,x,y,x+sum(widths),y)
    return y


def load_examples():
    return {s:pd.read_csv(OUT/f"example-{s}.csv").sort_values("elapsed") for s in "AB"}


def front(c,audit,selected,metrics):
    header(c,1,"Process engineering  /  November 2026")
    label(c,MARGIN,694,"Estimating wafer removal rate",31,"Times-Bold")
    label(c,MARGIN,657,"from CMP tool signals",31,"Times-Bold")
    label(c,MARGIN,626,"Michael Lotwin    |    Technical white paper    |    November 2026",10,FONT,SUB)
    base=metrics[metrics.model.eq("stage_median") & metrics.split.eq("test") & metrics.stage.eq("all")].iloc[0]
    best=metrics[metrics.model.eq(selected) & metrics.split.eq("test") & metrics.stage.eq("all")].iloc[0]
    direction="lower" if best.mae < base.mae else "higher"
    reduction=abs(100*(base.mae-best.mae)/base.mae)
    if base.mae==best.mae:
        result=f"The stage-median benchmark remained the preferred predictor and gave a mean absolute error of {best.mae:.2f}."
    else:
        result=(f"On the final {audit['usage_splits']['test']} wafer-stage runs, the selected model gave a mean absolute error of "
                f"{best.mae:.2f}, {reduction:.1f}% {direction} than the stage-median benchmark ({base.mae:.2f}).")
    y=paragraph(c,MARGIN,596,CONTENT,
      "How much can the tool tell us about a wafer before thickness metrology returns? "
      "I evaluated that question using the 2016 PHM Society chemical-mechanical planarization (CMP) "
      "data. Each target describes one wafer at one processing stage. I reconstructed the signals "
      "for that wafer, identified the intervals consistent with polishing, and compared predictions "
      f"against the removal rate calculated from thickness measurements. {result} All errors below "
      "are in the units of the published removal-rate column. [1, 2]",12.2,17)
    y=heading(c,y-28,"From the platen to the measurement")
    y=paragraph(c,MARGIN,y,CONTENT,
      "A carrier loads the wafer against a polishing pad as slurry is supplied to the contact. "
      "Preston's relation describes the removal rate as proportional to the product of contact "
      "pressure and relative sliding speed under fixed polishing conditions. A chamber pressure "
      "signal and a rotation channel give an empirical way to test this dependence. The pressure "
      "at the pad and the local sliding speed at a point on the wafer would require additional "
      "geometry and calibration. The source protects tool settings by scaling the sensor channels. [1, 3]")
    y=heading(c,y-26,"One target per wafer and stage")
    y=validation_table(c,MARGIN,y,[184,85,84,88,79],["Split","Wafers","Stage runs","Stage A","Stage B"],
                        split_rows())
    y=paragraph(c,MARGIN,y-10,CONTENT,
       f"All {audit['labels']:,} labels matched the sensor records. Their {audit['wafers']:,} unique wafers were "
       f"ordered by first timestamp. Both stages of each wafer stayed together. The {audit['splits']['purged']} "
       "wafers that extended across a time boundary were excluded from fitting and scoring.",10.5,14)
    if y<58:
        raise ValueError(f"First page exceeds content area: {y}")
    c.showPage()


def split_rows():
    ds=pd.read_csv(OUT/"split-manifest.csv")
    rows=[]
    for group,display in [("train","Training"),("validation","Validation"),("test","Final test"),("purged","Crossed a boundary")]:
        z=ds[ds.split==group]
        rows.append([display,f"{z.WAFER_ID.nunique():,}",f"{len(z):,}",str(z.STAGE.eq("A").sum()),str(z.STAGE.eq("B").sum())])
    return rows


def method_page(c,audit,examples):
    header(c,2,"Measurements and run reconstruction")
    label(c,MARGIN,704,"Which part of the trace represents polishing?",22,"Times-Bold")
    y=paragraph(c,MARGIN,682,CONTENT,
       f"The mirror contained {audit['rows']:,} sensor rows. I removed {audit['duplicate_rows']:,} exact "
       f"duplicates and set aside {audit['within_stream_conflicting_rows']:,} conflicting records with the "
       "same wafer, stage, machine, chamber and timestamp. I assembled chamber visits in time order "
       f"and joined traces across file boundaries for {audit['across_files']} wafer-stage records. "
       "This preserves the transition between chambers within a single labeled run.")
    y=in_page(c,y-10,380,lambda chart:stage_traces(chart,examples))
    y=paragraph(c,MARGIN,y-5,CONTENT,"<b>Figure 1.</b> Two training runs near the median sample count for their stage. "
         "The pressure, flow and rotation panels share their respective vertical scales across the two runs. "
         "Pressure, slurry flow and rotation use the published scaled readings. The green shading reflects "
         "all three slurry and rotation channels used by the rule.",9,12,SUB,FONT)
    y=heading(c,y-15,"Defining the active interval")
    y=paragraph(c,MARGIN,y,CONTENT,
      "I counted an interval as active when the main outer air-bag pressure was positive, a rotation channel was "
      "positive, and at least one slurry channel exceeded its training-set idle median. I weighted each "
      "retained reading by the observed time until the next reading in the same chamber and machine. "
      "Intervals longer than three typical sampling increments and intervals spanning chamber transitions "
      "contributed zero duration.")
    y=paragraph(c,MARGIN,y-7,CONTENT,
      f"The median active fraction was {audit['active_fraction_quartiles']['0.5']:.0%}. Requiring wafer or stage "
      f"rotation in place of any rotation reduced it to {audit['strict_median_fraction']:.0%}. "
      f"Active duration was zero for {audit['zero_active']} runs. These are unconfirmed polishing intervals "
      "under the rule. Their removal-rate labels still contribute to evaluation.",10.5,14)
    if y<50:
        raise ValueError(f"Method page exceeds content area: {y}")
    c.showPage()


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


def results_page(c,audit,selection,metrics,test):
    header(c,3,"Predictive performance")
    label(c,MARGIN,704,"How much do tool signals improve the estimate?",21.5,"Times-Bold")
    y=paragraph(c,MARGIN,683,CONTENT,
        "I compared a stage-specific training median, a robust regularized linear model, and the median "
        "removal rate among similar historical runs. I used training medians for missing predictors, "
        "clipped each predictor at its training 1st and 99th percentiles, and standardized it. "
        "The nonlinear model used Euclidean distance within each stage. Validation mean absolute error "
        "(MAE) selected nine neighbors from 9, 25 and 51. Reported labels, including extremes, were retained.")
    selection_names=[
        ("stage_median","Historical stage median"),
        ("ridge_context","Linear: stage, route, active coverage"),
        ("ridge_process","Linear: context + pressure and rotation"),
        ("local_process_9","9 neighbors: process signals"),
        ("local_flow_time_9","9 neighbors: + slurry and active time"),
        ("local_full_9","9 neighbors: + usage counters")]
    rows=[]
    for name,short in selection_names:
        sub=metrics[metrics.model.eq(name) & metrics.stage.eq("all")].set_index("split")
        rows.append([short,f"{sub.loc['validation','mae']:.2f}",f"{sub.loc['test','mae']:.2f}"])
    y=validation_table(c,MARGIN,y-11,[288,116,116],["Model and inputs","Validation MAE","Final test MAE"],rows)
    y=paragraph(c,MARGIN,y-9,CONTENT,
        "Adding flow and duration improved validation MAE from 6.15 to 5.79. The process-only neighbor "
        "model slightly outperformed it on the later test wafers (18.81 versus 19.28). Usage counters "
        "did not improve the nine-neighbor result on either split. This comparison supports the "
        "predictive value of the process signals but leaves the incremental value of slurry uncertain.",10.5,14)
    draw=lambda chart:prediction_figure(chart,test)
    figure_file("heldout-predictions.pdf",161,draw)
    y=in_page(c,y-11,161,draw)
    tail=test.loc[test.AVG_REMOVAL_RATE.idxmax()]
    share=100*abs(tail.error)/test.error.abs().sum()
    y=paragraph(c,MARGIN,y-7,CONTENT,
        f"<b>Figure 2.</b> Plotted ranges show 302 of the 303 runs. One Stage A wafer measured "
        f"{tail.AVG_REMOVAL_RATE:,.1f} and was estimated at {tail.prediction:.1f}. Its error of "
        f"{tail.error:,.1f} is outside both panels. It accounts for {share:.1f}% of the full test set's "
        "total absolute error.",9,12,SUB,FONT)
    y=paragraph(c,MARGIN,y-7,CONTENT,
        f"The median absolute test error was {test.error.abs().median():.2f}, while RMSE reached "
        f"{np.sqrt((test.error**2).mean()):.2f}. A few extreme results and a persistent tendency to "
        f"underestimate removal (mean signed error {test.error.mean():.2f}) are important if an "
        "engineer intends to use the model to flag wafers for review.",10.5,14)
    if y<49:
        raise ValueError(f"Results page exceeds content area: {y}")
    c.showPage()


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


def case_page(c,case,peer,traces):
    header(c,4,"Troubleshooting and interpretation")
    label(c,MARGIN,704,"Tracing a Stage B underprediction",22,"Times-Bold")
    y=paragraph(c,MARGIN,682,CONTENT,
      f"Wafer {case['WAFER_ID']} measured {case['AVG_REMOVAL_RATE']:.2f}, while its estimate was "
      f"{case['prediction']:.2f}. Its absolute error was close to the 95th percentile among test runs "
      f"with positive active time. I compared it with wafer {peer['WAFER_ID']}, the nearest in time "
      f"among lower-error peers from the same stage and chamber sequence (4, 5, 6). Its measured and "
      f"estimated rates were {peer['AVG_REMOVAL_RATE']:.2f} and {peer['prediction']:.2f}.")
    drawer=lambda chart:case_figure(chart,traces)
    figure_file("troubleshooting-traces.pdf",160,drawer)
    y=in_page(c,y-12,160,drawer)
    y=paragraph(c,MARGIN,y-9,CONTENT,"<b>Figure 3.</b> Pressure and rotation share the same time origin within "
        "each wafer. Chamber-change and sampling gaps interrupt each line. The chamber-4 discrepancy precedes "
        "a chamber-6 rotation interval visible in both traces.",9,12,SUB,FONT)
    y=heading(c,y-24,"What I would check at the tool")
    y=paragraph(c,MARGIN,y,CONTENT,
      "The case wafer had no positive stage-rotation reading during chamber 4. The comparison wafer had "
      "57 positive readings between elapsed times 102.7 and 162.0. Both wafers then had 56 positive readings "
      "in chamber 6. Over the inferred active intervals, the case wafer averaged 30.23 for stage rotation "
      "and the comparison wafer averaged 59.52. Their mean outer pressures were much closer, 256.02 "
      "and 246.44. The lower recorded rotation on the case wafer coincided with a higher measured rate.")
    y=paragraph(c,MARGIN,y-8,CONTENT,
       "I would compare the chamber-4 recipe step and speed command with independent platen-speed feedback. "
       "A commanded zero would support a recipe difference. A nonzero command with normal independent speed "
       "would point toward the recorded channel. I would also verify the paired thickness measurements "
       "and polishing time for both wafers. This comparison identifies where to look; it cannot establish "
       "what caused the higher removal rate.".replace("where to look; it","where to look. It"),10.7,14.2)
    y=heading(c,y-22,"Scope and sources")
    y=paragraph(c,MARGIN,y,CONTENT,
       "The dataset covers one recorded machine and the authors provide limited material and recipe metadata. "
       "The results support testing a second estimate alongside thickness metrology on this tool. "
       "A material-specific GaAs or GaN process window would require calibrated settings and film identities.",
       10.4,13.4)
    for idx,(name,url) in enumerate([("PHM Society. 2016 PHM Data Challenge announcement and field definitions.",SOURCE),
                ("PHM Data Challenge. Public CSV mirror, revision 00d443e (training data).",DATA),
                ("University of Utah Nanofab. Chemical-mechanical polishing SOP, Section 7.1.",PRESTON)],1):
        y-=12
        label(c,MARGIN,y,f"[{idx}]  {name}",8.2,FONT,TEAL)
        c.linkURL(url,(MARGIN,y-2,566,y+9),relative=0)
    if y<50:
        raise ValueError(f"Case page exceeds content area: {y}")
    c.showPage()


def main():
    examples=load_examples()
    figure_file("active-polishing-traces.pdf",380,lambda c:stage_traces(c,examples))
    audit=json.loads((OUT/"audit.json").read_text())
    selection=json.loads((OUT/"model-selection.json").read_text())
    case=json.loads((OUT/"case.json").read_text())
    metrics=pd.read_csv(OUT/"model-scores.csv")
    predictions=pd.read_csv(OUT/"model-predictions.csv")
    tested=predictions[(predictions.split=="test") & (predictions.model==selection["selected"])]
    test=tested.merge(pd.read_csv(OUT/"split-manifest.csv")[["WAFER_ID","STAGE","first_time"]],
                      on=["WAFER_ID","STAGE"],validate="one_to_one")
    pdf=Canvas(str(ROOT/"CMP-White-Paper.pdf"),pagesize=PAGE,invariant=1)
    pdf.setTitle("Estimating wafer removal rate from CMP tool signals")
    pdf.setAuthor("Michael Lotwin")
    front(pdf,audit,selection["selected"],metrics)
    method_page(pdf,audit,examples)
    results_page(pdf,audit,selection,metrics,test)
    case_page(pdf,case["case"],case["peer"],pd.read_csv(OUT/"case-traces.csv"))
    pdf.save()


if __name__=="__main__":
    main()
