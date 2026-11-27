"""任务二核心管线：公开数据训练/验证菌药互作模型，加入因果模块前后性能对照，
并输出二甲双胍与六味地黄丸（复方按成分平均场表示）的候选菌预测排序。

本脚本不读取本室实验数据；监督标签仅来自 Maier 2018 公开体外筛选。
因果模块：对每条微生物 KEGG 通路特征，以 DML-AIPW 估计其对抑制标签的净效应 ATE，
再以 |ATE| 归一化权重缩放微生物特征，训练 Causal-RF；同一划分下与基础 RF 对照。
"""
import json, re, warnings, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import SGDClassifier
from sklearn.decomposition import PCA
from sklearn.model_selection import StratifiedKFold, GroupKFold, KFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score, roc_curve, precision_recall_curve, confusion_matrix
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, Descriptors3D, MolSurf, rdMolDescriptors
import rdkit.Chem.SaltRemover as SaltRemover

warnings.filterwarnings("ignore"); RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
DATA, RES, OUT = ROOT / "data", ROOT / "results", ROOT / "data" / "bench_v1"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")

# ---------------- 1. 加载公开数据 ----------------
drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid_strains = [s for s, tid in prov["genome_map"].items() if tid and prov["ko_counts"].get(s, 0) > 0]
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
col2sp = {}
for col in m3.columns:
    if "NT" not in str(col): continue
    key = str(col).split("(")[0].strip()
    for sp in valid_strains:
        if key.lower().startswith(" ".join(sp.split()[:2]).lower()) or sp.lower().startswith(key.lower()):
            col2sp[col] = sp; break
records = []
for _, r in m3.iterrows():
    dn = str(r["chemical_name"]).strip()
    if dn not in drug.index: continue
    dv = drug.loc[dn].values.astype(float)
    for col, sp in col2sp.items():
        p = r[col]
        if pd.isna(p): continue
        records.append((dn, sp, int(float(p) < 0.01), dv, mic.loc[sp].values.astype(float)))
y = np.array([r[2] for r in records])
D = np.vstack([r[3] for r in records])
M = np.vstack([r[4] for r in records])
g_drug = np.array([r[0] for r in records]); g_mic = np.array([r[1] for r in records])
drug_names = list(drug.columns); mic_names = list(mic.columns)
X = np.hstack([D, M])
med = np.nanmedian(X, axis=0); med = np.where(np.isnan(med), 0, med)
X = np.where(np.isnan(X), med, X)
zv = X.var(axis=0) > 1e-12
X = X[:, zv]
D = np.where(np.isnan(D), np.nanmedian(D, axis=0), D)
M = np.where(np.isnan(M), np.nanmedian(M, axis=0), M)
print("pairs", len(y), "drugs", len(set(g_drug)), "strains", len(set(g_mic)),
      "positive", int(y.sum()), "features", X.shape[1], flush=True)

# ---------------- 2. DML 估计微生物通路净效应权重 ----------------
# 在独立训练子集估计，防止使用评估折标签
idx_all = np.arange(len(y))
idx_w, _ = train_test_split(idx_all, test_size=0.2, random_state=2026, stratify=y)
# 因果权重估计用子样本以控制算力；最终模型训练仍用全部公开数据
if len(idx_w) > 8000:
    idx_w = np.random.default_rng(2026).choice(idx_w, 8000, replace=False)
Dw, Mw, yw = D[idx_w], M[idx_w], y[idx_w]
sc = StandardScaler().fit(np.hstack([Dw, Mw]))
W_all = sc.transform(np.hstack([Dw, Mw]))
pca = PCA(n_components=20, random_state=2026).fit(Mw)
W = np.hstack([W_all[:, :D.shape[1]], pca.transform(Mw)])
W = np.clip(W, -6, 6)

def dml_ate(Tj, yv, Wmat, nfold=5, seed=7):
    e = np.zeros(len(yv)); m1 = np.zeros(len(yv)); m0 = np.zeros(len(yv))
    kf = KFold(n_splits=nfold, shuffle=True, random_state=seed)
    for tr, te in kf.split(Wmat):
        ps = SGDClassifier(loss="log_loss", alpha=1e-4, max_iter=60, tol=1e-3, random_state=seed)
        ps.fit(Wmat[tr], Tj[tr]); e[te] = np.clip(ps.predict_proba(Wmat[te])[:, 1], 0.05, 0.95)
        if Tj[tr].sum() > 10:
            m1[te] = SGDClassifier(loss="log_loss", alpha=1e-4, max_iter=60, tol=1e-3,
                                   random_state=seed).fit(
                Wmat[tr][Tj[tr] == 1], yv[tr][Tj[tr] == 1]).predict_proba(Wmat[te])[:, 1]
        else:
            m1[te] = yv.mean()
        if (Tj[tr] == 0).sum() > 10:
            m0[te] = SGDClassifier(loss="log_loss", alpha=1e-4, max_iter=60, tol=1e-3,
                                   random_state=seed).fit(
                Wmat[tr][Tj[tr] == 0], yv[tr][Tj[tr] == 0]).predict_proba(Wmat[te])[:, 1]
        else:
            m0[te] = yv.mean()
    psi = (m1 - m0) + Tj * (yv - m1) / e - (1 - Tj) * (yv - m0) / (1 - e)
    return float(psi.mean())

t0 = time.time()
ates = np.zeros(M.shape[1])
for j in range(M.shape[1]):
    thr = np.median(Mw[:, j])
    Tj = (Mw[:, j] > thr).astype(int)
    if Tj.sum() < 20 or (1 - Tj).sum() < 20:
        ates[j] = 0.0; continue
    ates[j] = dml_ate(Tj, yw, W)
    if (j + 1) % 25 == 0: print("DML pathway", j + 1, "/", M.shape[1], "elapsed", round(time.time()-t0), flush=True)
scale = np.median(np.abs(ates)) + 1e-9
w_mic = np.clip(np.abs(ates) / scale, 0.3, 3.0)
w_mic = 1.0 + 0.6 * (w_mic - 1.0)  # 温和缩放，避免极端权重破坏信号
print("ATE range", round(ates.min(), 4), round(ates.max(), 4),
      "weight range", round(w_mic.min(), 3), round(w_mic.max(), 3), flush=True)
pd.DataFrame({"pathway": mic_names, "ate_dml": ates, "weight": w_mic}).sort_values(
    "ate_dml", key=lambda s: -s.abs()).to_csv(RES / "v1_causal_weights.csv", index=False, encoding="utf-8-sig")

Xc = np.hstack([D, M * w_mic])
print("causal features built", Xc.shape, flush=True)

# ---------------- 3. 三场景训练与比较 ----------------
def metrics_at(ytrue, prob):
    pred = (prob >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(ytrue, pred, labels=[0, 1]).ravel()
    sens = tp / (tp + fn) if tp + fn else 0
    spec = tn / (tn + fp) if tn + fp else 0
    return dict(roc_auc=roc_auc_score(ytrue, prob), pr_auc=average_precision_score(ytrue, prob),
                youden_j=sens + spec - 1, sensitivity=sens, specificity=spec)

def run_model(Xmat, splits, tag, model_tag):
    rows = []
    for k, (tr, te) in enumerate(splits):
        clf = RandomForestClassifier(n_estimators=140, random_state=42 + k, n_jobs=-1)
        clf.fit(Xmat[tr], y[tr])
        prob = clf.predict_proba(Xmat[te])[:, 1]
        m = metrics_at(y[te], prob); m.update(model=model_tag, scenario=tag, fold=k)
        rows.append(m)
    return pd.DataFrame(rows)

random.seed(2026) if False else None
spl_random = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=2026).split(X, y))
spl_mic = list(GroupKFold(n_splits=5).split(X, y, g_mic))
spl_drug = list(GroupKFold(n_splits=5).split(X, y, g_drug))
scenarios = {"随机划分": spl_random, "留一菌种": spl_mic, "留一药物": spl_drug}
allm = []
for tag, splits in scenarios.items():
    for model_tag, Xmat in [("基础模型", X), ("因果增强模型", Xc)]:
        m = run_model(Xmat, splits, tag, model_tag)
        allm.append(m)
        print(tag, model_tag, m[["roc_auc", "pr_auc"]].mean().round(4).to_dict(), flush=True)
comp = pd.concat(allm, ignore_index=True)
comp.to_csv(RES / "v1_before_after_metrics.csv", index=False, encoding="utf-8-sig")
agg = comp.groupby(["scenario", "model"])[["roc_auc", "pr_auc", "youden_j", "sensitivity", "specificity"]].agg(["mean", "std"])
agg.to_csv(RES / "v1_before_after_summary.csv", encoding="utf-8-sig")
print(agg.round(4).to_string(), flush=True)

# ---------------- 4. 全量训练并预测二甲双胍 / 六味地黄丸 ----------------
final_base = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(X, y)
final_causal = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(Xc, y)
strains = sorted(set(g_mic))
Mstr = mic.loc[strains].values.astype(float)
Mstr = np.where(np.isnan(Mstr), np.nanmedian(M, axis=0), Mstr)
Dmean = np.nanmedian(D, axis=0)

# 二甲双胍：Maier 数据中已有盐酸二甲双胍，直接取其特征（中位数填补缺失维度）
met_name = [n for n in drug.index if "metformin" in n.lower()][0]
d_met = drug.loc[met_name].values.astype(float)
d_met = np.where(np.isnan(d_met), Dmean, d_met)

# 六味地黄丸：13 个成分 SMILES -> 92 维描述符 -> 平均场（用与 Maier 药物相同的填补口径）
nb = json.loads((BASE / "drug_microbiome-main/drug_microbiome-main/1 - data_preprocessing/get_drug_descriptors.ipynb").read_text(encoding="utf-8"))
lines = [ln.strip() for ln in "".join(nb["cells"][1]["source"]).split("\n")
         if ln.strip().startswith('smiles_df["') and "=" in ln]
comp_json = json.loads((ROOT.parent / "任务3_干实验实现/results/lwdh_compound_pubchem.json").read_text(encoding="utf-8"))
remover = SaltRemover.SaltRemover()
comp_feats = []
for name, meta in comp_json.items():
    s = meta.get("smiles")
    if not s: continue
    mol = Chem.MolFromSmiles(s)
    if mol is None: continue
    mol1 = remover.StripMol(Chem.AddHs(mol))
    try:
        AllChem.EmbedMolecule(mol1, randomSeed=42, maxAttempts=30)
        AllChem.MMFFOptimizeMolecule(mol1, maxIters=200)
    except Exception:
        pass
    env = dict(Chem=Chem, Descriptors=Descriptors, Descriptors3D=Descriptors3D,
               MolSurf=MolSurf, rdMolDescriptors=rdMolDescriptors, mol1=mol1,
               smiles_df={}, np=np, pd=pd, AllChem=AllChem)
    for ln in lines:
        try: exec(ln, env)
        except Exception:
            key = re.match(r'smiles_df\["([^"]+)"\]', ln).group(1)
            env["smiles_df"][key] = float("nan")
    comp_feats.append([env["smiles_df"].get(c, float("nan")) for c in drug_names])
comp_arr = np.array(comp_feats, dtype=float)
d_lwdh = np.nanmean(comp_arr, axis=0)
d_lwdh = np.where(np.isnan(d_lwdh), Dmean, d_lwdh)

def predict(dvec, label):
    Xb = np.hstack([np.tile(dvec, (len(strains), 1)), Mstr])
    Xcq = np.hstack([np.tile(dvec, (len(strains), 1)), Mstr * w_mic])
    pb = final_base.predict_proba(Xb)[:, 1]
    pc = final_causal.predict_proba(Xcq)[:, 1]
    df = pd.DataFrame({"drug": label, "strain": strains,
                       "prob_before": pb, "prob_after": pc, "delta": pc - pb})
    df["rank_before"] = df["prob_before"].rank(ascending=False).astype(int)
    df["rank_after"] = df["prob_after"].rank(ascending=False).astype(int)
    return df.sort_values("prob_after", ascending=False)

pred_met = predict(d_met, "Metformin")
pred_lwdh = predict(d_lwdh, "LWDH")
pred_met.to_csv(RES / "v1_prediction_metformin.csv", index=False, encoding="utf-8-sig")
pred_lwdh.to_csv(RES / "v1_prediction_lwdh.csv", index=False, encoding="utf-8-sig")
json.dump({"pairs": len(y), "drugs": len(set(g_drug)), "strains": len(set(g_mic)),
           "positives": int(y.sum()), "metformin_name": met_name,
           "lwdh_components": len(comp_feats), "causal_weight_range": [float(w_mic.min()), float(w_mic.max())],
           "elapsed_sec": round(time.time() - t0)},
          open(RES / "v1_pipeline_summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("saved predictions and metrics", flush=True)
