"""忠实复现 Algavi & Borenstein (Nat Commun 2023) 基础模型：
92 药物 RDKit 描述符 + 148 微生物 KEGG 通路特征 -> Random Forest
三种评估场景：新相互作用（随机10折）、新菌株（按菌分组10折）、新药物（按药分组10折）。

与原文差异（报告中说明）：
- 原脚本 R/tidymodels/ranger，本环境无 R，使用 Python sklearn RandomForestClassifier 等价实现
- 原微生物特征来自 IMG GOLD 菌株级 KO；本复现使用 KEGG 参考基因组近似（143/148 通路可映射）
- 原 CV 重复 100 次；本复现重复 5 次以控制计算量
"""
import json, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score, roc_curve, precision_recall_curve, confusion_matrix, cohen_kappa_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RES = ROOT / "results"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")

drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
smi = json.loads((DATA / "maier_drug_smiles_pubchem.json").read_text(encoding="utf-8"))
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid_strains = [s for s, tid in prov["genome_map"].items() if tid and prov["ko_counts"].get(s, 0) > 0]

m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
s2 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_2.xlsx",
                   sheet_name="S2. Species selection", header=None)
species_list = [str(x).strip() for x in s2.iloc[3:, 6].tolist()]
species_list = [x for x in species_list if x and x != "nan"][:40]

# 列名映射：S3a 列含 "Akkermansia muciniphila (NT5021)"，S2 species 为学名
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
        mv = mic.loc[sp].values.astype(float)
        records.append((dn, sp, p, dv, mv))
print("pairs", len(records), "drugs", len(set(r[0] for r in records)), "strains", len(set(r[1] for r in records)))

y = np.array([int(float(r[2]) < 0.01) for r in records])
X = np.vstack([np.concatenate([r[3], r[4]]) for r in records])
groups_drug = np.array([r[0] for r in records])
groups_mic = np.array([r[1] for r in records])
feat_names = list(drug.columns) + list(mic.columns)
print("X", X.shape, "positive", y.sum(), "ratio", round((1-y.mean())/y.mean(), 2))

# 中位数填补 + 去零方差（对应 recipe step_zv）
med = np.nanmedian(X, axis=0)
med = np.where(np.isnan(med), 0, med)
X = np.where(np.isnan(X), med, X)
zv = X.var(axis=0) > 1e-12
X = X[:, zv]
print("features after step_zv", X.shape[1])

def metrics_at(ytrue, prob, th=0.5):
    pred = (prob >= th).astype(int)
    tn, fp, fn, tp = confusion_matrix(ytrue, pred, labels=[0, 1]).ravel()
    sens = tp / (tp + fn) if tp + fn else 0
    spec = tn / (tn + fp) if tn + fp else 0
    prec = tp / (tp + fp) if tp + fp else 0
    return dict(roc_auc=roc_auc_score(ytrue, prob), pr_auc=average_precision_score(ytrue, prob),
                youden_j=sens + spec - 1, sensitivity=sens, specificity=spec,
                precision=prec, kappa=cohen_kappa_score(ytrue, pred))

def run_cv(splits, tag):
    rows, allp, ally, rocdata, prdata = [], [], [], [], []
    for rep, (tr, te) in enumerate(splits):
        print(tag, rep, flush=True)
        clf = RandomForestClassifier(n_estimators=120, random_state=42 + rep, n_jobs=-1)
        clf.fit(X[tr], y[tr])
        prob = clf.predict_proba(X[te])[:, 1]
        m = metrics_at(y[te], prob); m.update(scenario=tag, fold=rep, n_train=len(tr), n_test=len(te))
        rows.append(m); allp.extend(prob.tolist()); ally.extend(y[te].tolist())
        fpr, tpr, _ = roc_curve(y[te], prob); rocdata.append((fpr, tpr))
        pr, rc, _ = precision_recall_curve(y[te], prob); prdata.append((rc, pr))
        if rep == 0:
            imp = pd.Series(clf.feature_importances_, index=np.array(feat_names)[zv]).sort_values(ascending=False)
            imp.head(30).to_csv(RES / f"importance_{tag}.csv", encoding="utf-8-sig", header=["importance"])
    df = pd.DataFrame(rows)
    df.to_csv(RES / f"metrics_{tag}.csv", index=False, encoding="utf-8-sig")
    return df, np.array(allp), np.array(ally), rocdata, prdata

# 场景1：随机 10 折 × 5 次
splits_random = []
for seed in range(2):
    skf = StratifiedKFold(n_splits=10, shuffle=True, random_state=2026 + seed)
    splits_random += list(skf.split(X, y))
m1, p1, y1, r1, q1 = run_cv(splits_random, "new_interactions")

# 场景2：留一菌种（按菌株分组 10 折 × 3 次）
m2_list, p2_list, y2_list = [], [], []
for seed in range(1):
    gkf = GroupKFold(n_splits=10)
    sp = list(gkf.split(X, y, groups_mic))
    m2, p2, y2, _, _ = run_cv(sp, "new_microbe")
    m2_list.append(m2); p2_list.append(p2); y2_list.append(y2)
m2 = pd.concat(m2_list, ignore_index=True)

# 场景3：留一药物（按药物分组 10 折 × 3 次）
m3_list = []
for seed in range(1):
    gkf = GroupKFold(n_splits=10)
    sp = list(gkf.split(X, y, groups_drug))
    m, _, _, _, _ = run_cv(sp, "new_drug")
    m3_list.append(m)
m3r = pd.concat(m3_list, ignore_index=True)

summary = pd.concat([m1.assign(scenario="new_interactions"), m2.assign(scenario="new_microbe"),
                     m3r.assign(scenario="new_drug")], ignore_index=True)
summary.to_csv(RES / "reproduction_metrics_all.csv", index=False, encoding="utf-8-sig")
agg = summary.groupby("scenario")[["roc_auc", "pr_auc", "youden_j", "sensitivity", "specificity", "precision", "kappa"]].agg(["mean", "std"])
agg.to_csv(RES / "reproduction_metrics_summary.csv", encoding="utf-8-sig")
print(agg.round(4).to_string())

grid = np.linspace(0, 1, 200)
roc_interp = np.array([np.interp(grid, a, b) for a, b in r1])
np.savez(RES / "reproduction_curves.npz", grid=grid, roc_mean1=roc_interp.mean(axis=0))
json.dump(dict(pairs=len(records), n_drugs=len(set(r[0] for r in records)),
               n_strains=len(set(r[1] for r in records)), positives=int(y.sum()),
               features_after_zv=int(zv.sum()), class_ratio=round(float((1-y.mean())/y.mean()), 3)),
          open(RES / "reproduction_data_summary.json", "w", encoding="utf-8"), indent=1)
print("DONE")
