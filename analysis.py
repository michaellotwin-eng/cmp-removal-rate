"""Rebuild the CMP training-data audit, run features and historical benchmark."""
from pathlib import Path
import hashlib
import itertools
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
raw = ROOT / "raw"
manifest = pd.read_csv(ROOT / "source-manifest.csv")
keys = ["WAFER_ID", "STAGE"]
labels = pd.read_csv(raw / "CMP-training-removalrate.csv")
assert not labels.duplicated(keys).any() and labels.notna().all().all()
tables, inventory = [], []
channels = None
for f in manifest.itertuples(index=False):
    data = (raw / f.file).read_bytes()
    git_sha = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    assert len(data) == f.size and git_sha == f.sha, f.file
    row = dict(file=f.file, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), git_blob=git_sha)
    if "removalrate" in f.file:
        row.update(kind="labels", rows=len(labels), keys=len(labels), missing_cells=int(labels.isna().sum().sum()))
    else:
        part = pd.read_csv(raw / f.file)
        if channels is None:
            channels = list(part)
        assert list(part) == channels
        rev = part.groupby(keys + ["MACHINE_ID","CHAMBER"]).TIMESTAMP.diff().lt(0)
        row.update(kind="trace", rows=len(part), keys=len(part[keys].drop_duplicates()),
                   missing_cells=int(part.isna().sum().sum()), min_time=part.TIMESTAMP.min(),
                   max_time=part.TIMESTAMP.max(), backwards_within_stream=int(rev.sum()))
        part["file"] = f.file
        tables.append(part)
    inventory.append(row)
inv=pd.DataFrame(inventory)
inv.to_csv(OUT / "file-inventory.csv", index=False)
d = pd.concat(tables, ignore_index=True)
del tables
original_n = len(d)
d.isna().sum().rename("missing_rows").to_csv(OUT / "missing-by-field.csv")
assert d[keys + ["TIMESTAMP","MACHINE_ID","CHAMBER"]].notna().all().all()
files_per=d.groupby(keys).file.nunique().rename("source_files")
duplicate_n=int(d.duplicated(channels).sum())
d=d.drop_duplicates(channels).copy()
stream=keys+["MACHINE_ID","CHAMBER"]
same_time=stream+["TIMESTAMP"]
keytime=keys+["TIMESTAMP"]
conflicts=d.duplicated(same_time,keep=False)
time_dup=int(d.duplicated(keytime).sum())
conflict_n=int(conflicts.sum())
# Exclude unresolved simultaneous readings from features. Keep complete raw files.
coverage=d.groupby(keys).agg(raw_distinct_rows=("file","size"), first_time=("TIMESTAMP","min"), last_time=("TIMESTAMP","max"))
coverage=coverage.join(files_per)
coverage["conflicting_rows"]=d.assign(flag=conflicts.astype(int)).groupby(keys).flag.sum()
audit=coverage.reset_index().merge(labels,on=keys,how="outer",indicator="coverage",validate="one_to_one")
audit.to_csv(OUT/"join-audit.csv",index=False)
d=d.loc[~conflicts].sort_values(keys+["TIMESTAMP","MACHINE_ID","CHAMBER"],kind="stable").copy()
# Time split is fixed before operating thresholds are chosen.
eligible=audit.query("coverage == 'both'").copy()
periods=eligible.groupby("WAFER_ID").agg(start=("first_time","min"),end=("last_time","max")).sort_values(["start","end"])
starts=periods.start.sort_values().to_numpy()
t1=starts[int(.70*len(starts))]
t2=starts[int(.85*len(starts))]
periods["split"]=np.select([periods.end<t1,(periods.start>=t1)&(periods.end<t2),periods.start>=t2],
                          ["train","validation","test"],default="purged")
eligible=eligible.merge(periods[["split"]],on="WAFER_ID",validate="many_to_one")
eligible[keys+["first_time","last_time","split"]].to_csv(OUT/"split-manifest.csv",index=False)
assert eligible.groupby("WAFER_ID").split.nunique().max()==1
for s1,s2 in [("train","validation"),("validation","test")]:
    assert eligible.loc[eligible.split==s1,"last_time"].max()<eligible.loc[eligible.split==s2,"first_time"].min()
d=d.merge(eligible[keys+["split"]],on=keys,how="left",validate="many_to_one")
train=d["split"].eq("train")
pressure="MAIN_OUTER_AIR_BAG_PRESSURE"
slurry=["SLURRY_FLOW_LINE_"+ch for ch in "ABC"]
# Estimate each slurry channel's idle floor from zero-load training rows.
idle=train & d[pressure].eq(0) & d["WAFER_ROTATION"].eq(0) & d["STAGE_ROTATION"].eq(0)
floors=d.loc[idle,slurry].median()
assert floors.notna().all()
flow=d[slurry].gt(floors,axis="columns").any(axis=1)
moving=d[["WAFER_ROTATION","STAGE_ROTATION","HEAD_ROTATION"]].gt(0).any(axis=1)
loaded=d[pressure].gt(0)
d["active"]=flow & loaded & moving
d["strict_rotation_active"]=flow & loaded & d[["WAFER_ROTATION","STAGE_ROTATION"]].gt(0).any(axis=1)
d["pressure_times_rotation"]=d[pressure]*d["STAGE_ROTATION"]
# Allocate observed intervals from each reading up to the next within the same run.
# Drop breaks in sampling and chamber/machine transitions from duration and averages.
by=d.groupby(keys,sort=False)
delta=by.TIMESTAMP.shift(-1)-d.TIMESTAMP
same=(by.CHAMBER.shift(-1)==d.CHAMBER)&(by.MACHINE_ID.shift(-1)==d.MACHINE_ID)
cadence=float(delta[train & same & delta.gt(0)].median())
dt=delta.where(same & delta.gt(0) & delta.le(3*cadence),0)
d["dt"]=dt
d["active_dt"]=dt*d.active
d["strict_dt"]=dt*d.strict_rotation_active
d["long_gap"]=(delta>3*cadence)
def sequence(g):
    return ">".join(k for k,_ in itertools.groupby(g.astype(int).astype(str)))
features=by.agg(sample_rows=("TIMESTAMP","size"),machine_sequence=("MACHINE_ID",sequence),
                chamber_sequence=("CHAMBER",sequence), retained_time=("dt","sum"),
                active_time=("active_dt","sum"), strict_active_time=("strict_dt","sum"),
                active_rows=("active","sum"), large_gaps=("long_gap","sum"))
features["active_fraction"]=features.active_time/features.retained_time.replace(0,np.nan)
signals=[pressure,"CENTER_AIR_BAG_PRESSURE","RETAINER_RING_PRESSURE","WAFER_ROTATION","STAGE_ROTATION",
         "HEAD_ROTATION",*slurry,"USAGE_OF_DRESSER","USAGE_OF_BACKING_FILM","USAGE_OF_POLISHING_TABLE","pressure_times_rotation"]
for col in signals:
    val=d[col].notna()
    numerator=d.assign(w=(d[col]*d.active_dt)).groupby(keys).w.sum()
    denominator=d.assign(w=d.active_dt*val).groupby(keys).w.sum()
    features["active_mean_"+col.lower()]=numerator/denominator.replace(0,np.nan)
counts=pd.crosstab([d[k] for k in keys],d.CHAMBER,values=d.active_dt,aggfunc="sum").fillna(0)
counts.columns=["active_time_chamber_"+str(int(c)) for c in counts]
features=features.join(counts)
dataset=eligible.merge(features.reset_index(),on=keys,how="left",validate="one_to_one")
assert dataset.sample_rows.notna().all()
dataset=dataset.drop(columns="coverage")
dataset.to_csv(OUT/"wafer-stage-features.csv",index=False)
y="AVG_REMOVAL_RATE"
med=dataset.query("split=='train'").groupby("STAGE")[y].median()
pred=dataset[keys+[y,"split"]].copy()
pred["prediction"]=pred.STAGE.map(med)
pred["error"]=pred.prediction-pred[y]
pred.to_csv(OUT/"baseline-predictions.csv",index=False)
def metrics(z):
    e=z.error
    return dict(n=len(z), mae=e.abs().mean(), median_abs_error=e.abs().median(), rmse=np.sqrt((e*e).mean()), bias=e.mean())
scores=[]
for split,part in pred[pred.split!="purged"].groupby("split"):
    for stage,z in [("all",part),*list(part.groupby("STAGE"))]:
        scores.append(dict(split=split,stage=stage,**metrics(z)))
pd.DataFrame(scores).to_csv(OUT/"baseline-metrics.csv",index=False)
sensors=inv.query("kind=='trace'").copy()
clocks=d.groupby("MACHINE_ID").TIMESTAMP.agg(["min","max","count"])
clocks.to_csv(OUT/"machine-clocks.csv")
# Trace examples are selected without looking at labels, from training only.
for stage,z in dataset.query("split=='train' and active_time>0").groupby("STAGE"):
    choice=(z.sample_rows-z.sample_rows.median()).abs().sort_values(kind="stable").index[0]
    wafer=z.loc[choice,"WAFER_ID"]
    example=d[(d.WAFER_ID==wafer)&(d.STAGE==stage)].copy()
    example["elapsed"]=example.TIMESTAMP-example.TIMESTAMP.min()
    example.to_csv(OUT/f"example-{stage}.csv",index=False)
stats=dict(rows=original_n, dedup_rows=original_n-duplicate_n,duplicate_rows=duplicate_n,
           within_stream_conflicting_rows=conflict_n, same_key_timestamp_excess=time_dup,
           null_cells=int(inv.missing_cells.sum()), stage_counts=dataset.STAGE.value_counts().to_dict(),
           raw_stage_keys=len(coverage),labels=len(labels),matched=len(dataset), join=audit.coverage.value_counts().to_dict(),
           wafers=int(dataset.WAFER_ID.nunique()),across_files=int((files_per>1).sum()),
           splits=periods.split.value_counts().to_dict(), usage_splits=dataset.split.value_counts().to_dict(),
           typical_interval=cadence, thresholds=floors.to_dict(), idle_training_samples=int(idle.sum()),
           zero_active=int(dataset.active_time.eq(0).sum()),active_fraction_quartiles=dataset.active_fraction.quantile([.25,.5,.75]).to_dict(),
           strict_median_fraction=float((dataset.strict_active_time/dataset.retained_time.replace(0,np.nan)).median()),
           train_medians=med.to_dict(),cuts=[float(t1),float(t2)],file_start_reversals=int(sensors.min_time.diff().lt(0).sum()),
           file_range_overlaps=int(sensors.min_time.lt(sensors.max_time.cummax().shift()).sum()),
           within_stream_backwards=int(sensors.backwards_within_stream.sum()),largest_labels=dataset.nlargest(4,y)[keys+[y,"split"]].to_dict("records"))
(OUT/"audit.json").write_text(json.dumps(stats,indent=2,default=lambda v:v.item()),encoding="utf8")
print(json.dumps(stats,default=lambda v:v.item()))
print(pd.DataFrame(scores).to_string(index=False))
