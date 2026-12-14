"""Train process baselines and investigate a held-out CMP prediction error."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"
df=pd.read_csv(OUT/"wafer-stage-features.csv")
train=df.split.eq("train").to_numpy()
valid=df.split.eq("validation").to_numpy()
test=df.split.eq("test").to_numpy()
target="AVG_REMOVAL_RATE"
y=df[target].to_numpy()
for field in ("stage_b","no_active","path_123"):
    df[field]=0.0
df["stage_b"]=df.STAGE.eq("B").astype(float)
df["no_active"]=df.active_time.eq(0).astype(float)
df["path_123"]=df.chamber_sequence.eq("1>2>3").astype(float)
prefix="active_mean_"
context=["stage_b","path_123","no_active"]
process=context+[prefix+c for c in ("main_outer_air_bag_pressure","center_air_bag_pressure","wafer_rotation","stage_rotation","pressure_times_rotation")]
slurry=process+["active_time","active_fraction"]+[prefix+"slurry_flow_line_"+c for c in "abc"]
full=slurry+[prefix+"usage_of_"+c for c in ("dresser","backing_film","polishing_table")]
sets={"context":context,"process":process,"flow_time":slurry,"full":full}

def design(columns):
    """Training medians, winsorization and scales are shared with later wafers."""
    src=df[columns].copy()
    src=src.fillna(src.loc[train].median()).fillna(0.0)
    lo,hi=src.loc[train].quantile(.01),src.loc[train].quantile(.99)
    src=src.clip(lo,hi,axis=1)
    return ((src-src.loc[train].mean())/src.loc[train].std(ddof=0).replace(0,1)).to_numpy()

def robust_ridge(x):
    """Ridge with Huber weights suppresses leverage from extreme training labels."""
    mat=np.column_stack([np.ones(len(x)),x])
    a,b=mat[train],y[train]
    penalty=np.diag([0]+[5.0]*x.shape[1])
    coef=np.zeros(mat.shape[1])
    coef[0]=np.median(b)
    for _ in range(80):
        residual=b-a@coef
        scale=max(1.4826*np.median(abs(residual-np.median(residual))),1e-6)
        w=np.minimum(1.0,1.345*scale/np.maximum(abs(residual),1e-12))
        update=np.linalg.solve((a.T*w)@a+penalty,(a.T*w)@b)
        if np.max(abs(update-coef))<1e-7:
            coef=update
            break
        coef=update
    return mat@coef

def local_median(x,k):
    """Median outcome for the k nearest same-stage training records."""
    forecasts=np.full(len(x),np.nan)
    for st in ("A","B"):
        fit_idx=np.flatnonzero(train & df.STAGE.eq(st).to_numpy())
        for i in np.flatnonzero(df.STAGE.eq(st)):
            pool=fit_idx[fit_idx!=i]
            dist=((x[pool]-x[i])**2).sum(axis=1)
            near=pool[np.argsort(dist,kind="stable")[:k]]
            forecasts[i]=np.median(y[near])
    return forecasts

scores=[]
predictions=[]
def evaluate(name,values):
    result=df[["WAFER_ID","STAGE","split",target]].copy()
    result["prediction"]=values
    result["error"]=values-y
    result["model"]=name
    predictions.append(result)
    for split,sub in result[result.split!="purged"].groupby("split"):
        for stage,part in [("all",sub),*list(sub.groupby("STAGE"))]:
            e=part.error
            scores.append(dict(model=name,split=split,stage=stage,n=len(e),mae=e.abs().mean(),
                               median_abs_error=e.abs().median(),rmse=np.sqrt((e**2).mean()),bias=e.mean()))

evaluate("stage_median",df.STAGE.map(df.loc[train].groupby("STAGE")[target].median()).to_numpy())
for name,columns in sets.items():
    x=design(columns)
    evaluate("ridge_"+name,robust_ridge(x))
    if name in ("process","flow_time","full"):
        for k in (9,25,51):
            evaluate(f"local_{name}_{k}",local_median(x,k))

metrics=pd.DataFrame(scores)
score=metrics.query("split=='validation' and stage=='all'").sort_values(["mae","model"])
winner=score.iloc[0].model
metrics.to_csv(OUT/"model-scores.csv",index=False)
allpred=pd.concat(predictions,ignore_index=True)
allpred.to_csv(OUT/"model-predictions.csv",index=False)
win=allpred[allpred.model==winner].reset_index(drop=True)
bench=allpred[allpred.model=="stage_median"].reset_index(drop=True)
df["prediction"]=win.prediction
df["error"]=win.error
df["abs_error"]=win.error.abs()
edge=float(np.quantile(y[train],.99))
usage_col=prefix+"usage_of_dresser"
q1,q2=df.loc[train,usage_col].quantile([1/3,2/3])
df["usage_band"]=np.select([df[usage_col].isna(),df[usage_col]<=q1,df[usage_col]<=q2],
                          ["missing","lower","middle"],default="upper")
df["period"]=np.where(df.first_time<=df.loc[test,"first_time"].median(),"early half","late half")
df["active_coverage"]=np.where(df.no_active.eq(1),"zero detected","positive")
df["label_band"]=np.where(df[target]>edge,"above training P99","at/below training P99")
group_results=[]
for field in ("STAGE","chamber_sequence","usage_band","period","label_band","active_coverage"):
    for name,z in df[test].groupby(field):
        group_results.append(dict(field=field,group=name,n=len(z),mae=z.abs_error.mean(),bias=z.error.mean(),
                                  baseline_mae=bench.loc[z.index,"error"].abs().mean()))
pd.DataFrame(group_results).to_csv(OUT/"heldout-subgroups.csv",index=False)

def paired_check(candidate, reference, features):
    """Resample entire wafers while weighting each scored stage equally in the MAE."""
    keys = ["WAFER_ID", "STAGE", "split"]
    paired = candidate.loc[candidate.split.eq("test"), keys + ["error"]].merge(
        reference[keys + ["error"]], on=keys, validate="one_to_one",
        how="left", suffixes=("_model", "_baseline")
    ).merge(features[keys + ["active_time"]], on=keys, how="left", validate="one_to_one")
    if paired.isna().any().any():
        raise ValueError("Unmatched predictions or missing test coverage")
    paired["gain"] = paired.error_baseline.abs() - paired.error_model.abs()
    paired["status"] = np.where(paired.active_time.gt(0), "active detected", "review trace")
    paired.to_csv(OUT / "paired-errors.csv", index=False, float_format="%.8f")
    by_wafer = paired.groupby("WAFER_ID").gain.agg(["sum", "size"])
    if len(by_wafer) < 2:
        raise ValueError("Wafer sensitivity requires multiple test wafers")
    total = paired.gain.sum()
    omitted = (total - by_wafer["sum"]) / (len(paired) - by_wafer["size"])
    rng = np.random.default_rng(2016)
    sums = by_wafer["sum"].to_numpy()
    sizes = by_wafer["size"].to_numpy()
    samples = rng.integers(len(sums), size=(10000, len(sums)))
    gains = sums[samples].sum(axis=1) / sizes[samples].sum(axis=1)
    low, high = np.quantile(gains, [.025, .975])
    report = {
        "runs": len(paired), "wafers": len(by_wafer),
        "model_wins": int((paired.gain > 0).sum()), "ties": int((paired.gain == 0).sum()),
        "mae_gain": paired.gain.mean(), "omit_one_wafer_min_gain": omitted.min(),
        "omit_one_wafer_max_gain": omitted.max(), "bootstrap_p025": low,
        "bootstrap_p975": high, "draws": len(gains), "seed": 2016,
    }
    pd.DataFrame([report]).to_csv(OUT / "paired-sensitivity.csv", index=False, float_format="%.6f")


paired_check(win, bench, df)

# Percentile-selected case avoids letting one extreme label determine the investigation.
held=df.loc[test & df.active_time.gt(0)].copy()
threshold=held.abs_error.quantile(.95)
held["distance_to_q95"]=(held.abs_error-threshold).abs()
for i,case in held.sort_values("distance_to_q95",kind="stable").iterrows():
    peers=held[(held.STAGE==case.STAGE)&(held.chamber_sequence==case.chamber_sequence)&(held.WAFER_ID!=case.WAFER_ID)]
    if len(peers)>=3:
        break
typical=peers[peers.abs_error<=peers.abs_error.median()].copy()
typical["gap"]=(typical.first_time-case.first_time).abs()
peer=typical.sort_values("gap").iloc[0]
keys=["WAFER_ID","STAGE","chamber_sequence",target,"prediction","error","active_time","active_fraction",
      *[x for x in full if x.startswith(prefix)]]
info={role:{k:(row[k].item() if isinstance(row[k],np.generic) else row[k]) for k in keys}
      for role,row in [("case",case),("peer",peer)]}
info.update(q95=float(threshold),match_pool=int(len(peers)))
(OUT/"case.json").write_text(json.dumps(info,indent=2),encoding="utf8")
trace=[]
for f in sorted((ROOT/"raw").glob("*[0-9].csv")):
    block=pd.read_csv(f)
    for role,z in [("case",case),("peer",peer)]:
        hit=block[(block.WAFER_ID==z.WAFER_ID)&(block.STAGE==z.STAGE)].copy()
        if len(hit):
            hit["role"]=role
            trace.append(hit)
t=pd.concat(trace,ignore_index=True).drop_duplicates()
t=t[~t.duplicated(["role","TIMESTAMP","MACHINE_ID","CHAMBER"],keep=False)].sort_values(["role","TIMESTAMP"]).copy()
t["elapsed"]=t.TIMESTAMP-t.groupby("role").TIMESTAMP.transform("min")
a=json.loads((OUT/"audit.json").read_text())
floors=pd.Series(a["thresholds"])
t["active"]=(t.MAIN_OUTER_AIR_BAG_PRESSURE.gt(0)&t[floors.index].gt(floors,axis=1).any(axis=1)&t[["WAFER_ROTATION","STAGE_ROTATION","HEAD_ROTATION"]].gt(0).any(axis=1))
t.to_csv(OUT/"case-traces.csv",index=False)
summary=dict(selected=winner,selection="minimum chronological validation MAE, ties alphabetical",
             predictors=sets,knn_k=[9,25,51],training_p99=edge,usage_tertiles=[float(q1),float(q2)],
             validation_mae=float(score.iloc[0].mae))
(OUT/"model-selection.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
print(winner)
print(metrics.query("stage=='all' and split!='train'").pivot(index="model",columns="split",values="mae").to_string())
print(pd.DataFrame(group_results).to_string(index=False))
print(json.dumps(info,indent=2))
