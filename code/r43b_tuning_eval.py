"""承接 r43_tuning.py 的网格搜索结果，只跑基线与最优参数的独立测试评估。"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold, train_test_split
from sklearn.metrics import roc_auc_score, average_precision_score, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
DATA, RES, BASE = ROOT / "data", ROOT / "results", Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid = [s for s, t in prov["genome_map"].items() if t and prov["ko_counts"].get(s, 0) > 0]
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx", sheet_name="S3a. Adjusted p-values")
c2s = {}
for col in m3.columns:
    if "NT" not in str(col): continue
    key = str(col).split("(")[0].strip()
    for sp in valid:
        if key.lower().startswith(" ".join(sp.split()[:2]).lower()) or sp.lower().startswith(key.lower()):
            c2s[col] = sp; break
rec = []
for _, r in m3.iterrows():
    dn = str(r["chemical_name"]).strip()
    if dn not in drug.index: continue
    dv = drug.loc[dn].values.astype(float)
    for col, sp in c2s.items():
        p = r[col]
        if pd.isna(p): continue
        rec.append((dn, sp, int(float(p) < 0.01), dv, mic.loc[sp].values.astype(float)))
y = np.array([x[2] for x in rec]); D = np.vstack([x[3] for x in rec]); M = np.vstack([x[4] for x in rec])
g_drug = np.array([x[0] for x in rec]); g_mic = np.array([x[1] for x in rec])
D = np.where(np.isnan(D), np.nanmedian(D, axis=0), D); M = np.where(np.isnan(M), np.nanmedian(M, axis=0), M)
w = pd.read_csv(RES / "v1_causal_weights.csv")["weight"].values.astype(float)
Xc = np.hstack([D, M * w])
gt = pd.read_csv(RES / "v5_tuning_grid.csv")
best = gt.sort_values("cv_roc_mean", ascending=False).iloc[0]
base_params = dict(n_estimators=140, max_depth=None, min_samples_leaf=1, max_features="sqrt")
best_params = dict(n_estimators=int(best.n_estimators),
                   max_depth=None if pd.isna(best.max_depth) else int(best.max_depth),
                   min_samples_leaf=int(best.min_samples_leaf),
                   max_features="sqrt" if str(best.max_features) == "sqrt" else float(best.max_features))
print("BEST PARAMS", best_params, flush=True)

def evaluate(splits, params, tag, model_tag):
    out = []
    for k, (tr, te) in enumerate(splits):
        clf = RandomForestClassifier(**params, random_state=42 + k, n_jobs=-1).fit(Xc[tr], y[tr])
        prob = clf.predict_proba(Xc[te])[:, 1]
        pred = (prob >= 0.5).astype(int)
        tn, fp, fn, tp = confusion_matrix(y[te], pred, labels=[0, 1]).ravel()
        out.append(dict(scenario=tag, model=model_tag, fold=k,
                        roc_auc=roc_auc_score(y[te], prob), pr_auc=average_precision_score(y[te], prob),
                        sensitivity=tp / (tp + fn) if tp + fn else 0,
                        specificity=tn / (tn + fp) if tn + fp else 0))
    return out

splits = {"随机划分": list(StratifiedKFold(n_splits=5, shuffle=True, random_state=2026).split(Xc, y)),
          "留一菌种": list(GroupKFold(n_splits=5).split(Xc, y, g_mic)),
          "留一药物": list(GroupKFold(n_splits=5).split(Xc, y, g_drug))}
res = []
for tag, sp in splits.items():
    res += evaluate(sp, base_params, tag, "基线参数(140棵)")
    res += evaluate(sp, best_params, tag, "调优参数")
    print("evaluated", tag, flush=True)
ev = pd.DataFrame(res); ev.to_csv(RES / "v5_tuning_evaluation.csv", index=False, encoding="utf-8-sig")
summary = ev.groupby(["scenario", "model"])[["roc_auc", "pr_auc", "sensitivity", "specificity"]].agg(["mean", "std"])
summary.to_csv(RES / "v5_tuning_summary.csv", encoding="utf-8-sig")

idx_tr, idx_te = train_test_split(np.arange(len(y)), test_size=0.2, random_state=2026, stratify=y)
ho = []
for params, name in [(base_params, "基线参数"), (best_params, "调优参数")]:
    clf = RandomForestClassifier(**params, random_state=42, n_jobs=-1).fit(Xc[idx_tr], y[idx_tr])
    prob = clf.predict_proba(Xc[idx_te])[:, 1]
    ho.append(dict(model=name, roc_auc=roc_auc_score(y[idx_te], prob), pr_auc=average_precision_score(y[idx_te], prob)))
pd.DataFrame(ho).to_csv(RES / "v5_tuning_holdout.csv", index=False, encoding="utf-8-sig")
# 参数摘要
pd.DataFrame([dict(param="最优n_estimators", value=best_params["n_estimators"]),
              dict(param="最优max_depth", value=str(best_params["max_depth"])),
              dict(param="最优min_samples_leaf", value=best_params["min_samples_leaf"]),
              dict(param="最优max_features", value=str(best_params["max_features"])),
              dict(param="CV_ROC均值", value=float(best.cv_roc_mean)),
              dict(param="CV_PR均值", value=float(best.cv_pr_mean))]).to_csv(RES / "v5_best_params.csv", index=False, encoding="utf-8-sig")
print("\nSUMMARY\n", summary.round(4).to_string(), "\nHOLDOUT\n", pd.DataFrame(ho).round(4).to_string(), flush=True)
