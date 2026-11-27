"""干实验超参数调优（真实网格搜索）——只在公开体外筛选数据上进行。

目标：为完整干湿结合研究报告补充可核查的“调优详细结果”。
数据：Maier 2018 公开体外筛选 + 公开药物描述符 + 公开菌群通路特征 + DML因果权重。
本室 GK 大鼠 16S 数据完全不参与本脚本。
"""
import json, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold, train_test_split
from sklearn.metrics import roc_auc_score, average_precision_score, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
DATA, RES, BASE = ROOT / "data", ROOT / "results", Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")

# ---------- 1. 复用 r21 的公开数据装载逻辑 ----------
drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid_strains = [s for s, tid in prov["genome_map"].items() if tid and prov["ko_counts"].get(s, 0) > 0]
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
col2sp = {}
for col in m3.columns:
    if "NT" not in str(col):
        continue
    key = str(col).split("(")[0].strip()
    for sp in valid_strains:
        if key.lower().startswith(" ".join(sp.split()[:2]).lower()) or sp.lower().startswith(key.lower()):
            col2sp[col] = sp
            break
records = []
for _, r in m3.iterrows():
    dn = str(r["chemical_name"]).strip()
    if dn not in drug.index:
        continue
    dv = drug.loc[dn].values.astype(float)
    for col, sp in col2sp.items():
        p = r[col]
        if pd.isna(p):
            continue
        records.append((dn, sp, int(float(p) < 0.01), dv, mic.loc[sp].values.astype(float)))
y = np.array([r[2] for r in records])
D = np.vstack([r[3] for r in records])
M = np.vstack([r[4] for r in records])
g_drug = np.array([r[0] for r in records])
g_mic = np.array([r[1] for r in records])
D = np.where(np.isnan(D), np.nanmedian(D, axis=0), D)
M = np.where(np.isnan(M), np.nanmedian(M, axis=0), M)
w = pd.read_csv(RES / "v1_causal_weights.csv")["weight"].values.astype(float)
assert len(w) == M.shape[1], (len(w), M.shape[1])
# 与 r21 因果模型保持一致：使用全 240 维（D 92 + M 148），不做零方差掩码
X = np.hstack([D, M])
Xc = np.hstack([D, M * w])
print(f"data: n={len(y)}, positives={int(y.sum())}, features={X.shape[1]}", flush=True)

# ---------- 2. 调优设计：在训练集内部 3 折交叉验证，测试折完全不见 ----------
idx_tr, idx_te = train_test_split(np.arange(len(y)), test_size=0.2,
                                  random_state=2026, stratify=y)
Xtr, ytr = Xc[idx_tr], y[idx_tr]
cv = list(StratifiedKFold(n_splits=3, shuffle=True, random_state=77).split(Xtr, ytr))
grid = [
    dict(n_estimators=120, max_depth=None, min_samples_leaf=1, max_features="sqrt"),
    dict(n_estimators=120, max_depth=18, min_samples_leaf=3, max_features="sqrt"),
    dict(n_estimators=120, max_depth=24, min_samples_leaf=5, max_features=0.4),
    dict(n_estimators=240, max_depth=None, min_samples_leaf=1, max_features="sqrt"),
    dict(n_estimators=240, max_depth=18, min_samples_leaf=3, max_features="sqrt"),
    dict(n_estimators=240, max_depth=24, min_samples_leaf=5, max_features=0.4),
    dict(n_estimators=400, max_depth=None, min_samples_leaf=1, max_features="sqrt"),
    dict(n_estimators=400, max_depth=18, min_samples_leaf=3, max_features="sqrt"),
    dict(n_estimators=400, max_depth=24, min_samples_leaf=5, max_features=0.4),
]
rows = []
t0 = time.time()
for i, params in enumerate(grid):
    aucs, prs = [], []
    for a, b in cv:
        clf = RandomForestClassifier(**params, random_state=42, n_jobs=-1)
        clf.fit(Xtr[a], ytr[a])
        prob = clf.predict_proba(Xtr[b])[:, 1]
        aucs.append(roc_auc_score(ytr[b], prob))
        prs.append(average_precision_score(ytr[b], prob))
    row = dict(params)
    row.update(cv_roc_mean=float(np.mean(aucs)), cv_roc_std=float(np.std(aucs)),
               cv_pr_mean=float(np.mean(prs)), cv_pr_std=float(np.std(prs)))
    rows.append(row)
    print(f"grid {i+1}/{len(grid)} {params} CV ROC {row['cv_roc_mean']:.4f} PR {row['cv_pr_mean']:.4f} "
          f"elapsed {round(time.time()-t0)}s", flush=True)
gt = pd.DataFrame(rows)
gt.to_csv(RES / "v5_tuning_grid.csv", index=False, encoding="utf-8-sig")
best = gt.sort_values("cv_roc_mean", ascending=False).iloc[0]
print("BEST", best.to_dict(), flush=True)

# ---------- 3. 最优参数 vs 基线：在独立测试折 + 三场景 5 折 ----------
base_params = dict(n_estimators=140, max_depth=None, min_samples_leaf=1, max_features="sqrt")
best_params = {k: best[k] for k in ["n_estimators", "max_depth", "min_samples_leaf", "max_features"]}
if best_params["max_features"] == "sqrt":
    best_params["max_features"] = "sqrt"
else:
    best_params["max_features"] = float(best_params["max_features"])

def evaluate(Xmat, splits, params, tag, model_tag):
    out = []
    for k, (tr, te) in enumerate(splits):
        clf = RandomForestClassifier(**params, random_state=42 + k, n_jobs=-1)
        clf.fit(Xmat[tr], y[tr])
        prob = clf.predict_proba(Xmat[te])[:, 1]
        pred = (prob >= 0.5).astype(int)
        tn, fp, fn, tp = confusion_matrix(y[te], pred, labels=[0, 1]).ravel()
        out.append(dict(scenario=tag, model=model_tag, fold=k,
                        roc_auc=roc_auc_score(y[te], prob),
                        pr_auc=average_precision_score(y[te], prob),
                        sensitivity=tp / (tp + fn) if tp + fn else 0,
                        specificity=tn / (tn + fp) if tn + fp else 0))
    return out

splits = {
    "随机划分": list(StratifiedKFold(n_splits=5, shuffle=True, random_state=2026).split(Xc, y)),
    "留一菌种": list(GroupKFold(n_splits=5).split(Xc, y, g_mic)),
    "留一药物": list(GroupKFold(n_splits=5).split(Xc, y, g_drug)),
}
res = []
for tag, sp in splits.items():
    res += evaluate(Xc, sp, base_params, tag, "基线参数(140棵)")
    res += evaluate(Xc, sp, best_params, tag, "调优参数")
    print("evaluated", tag, flush=True)
ev = pd.DataFrame(res)
ev.to_csv(RES / "v5_tuning_evaluation.csv", index=False, encoding="utf-8-sig")
summary = ev.groupby(["scenario", "model"])[["roc_auc", "pr_auc", "sensitivity", "specificity"]].agg(["mean", "std"])
summary.to_csv(RES / "v5_tuning_summary.csv", encoding="utf-8-sig")
holdout = []
for tag, params, name in [("基线参数(140棵)", base_params, "基线参数"), ("调优参数", best_params, "调优参数")]:
    clf = RandomForestClassifier(**params, random_state=42, n_jobs=-1).fit(Xc[idx_tr], ytr)
    prob = clf.predict_proba(Xc[idx_te])[:, 1]
    holdout.append(dict(model=name, roc_auc=roc_auc_score(y[idx_te], prob),
                        pr_auc=average_precision_score(y[idx_te], prob)))
pd.DataFrame(holdout).to_csv(RES / "v5_tuning_holdout.csv", index=False, encoding="utf-8-sig")
print("\nSUMMARY\n", summary.round(4).to_string(), "\nHOLDOUT\n", pd.DataFrame(holdout).round(4).to_string(), flush=True)
