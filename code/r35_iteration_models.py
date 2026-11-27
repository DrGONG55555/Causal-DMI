"""两轮数据迭代模型：迭代1加入 MicrobeTCM 证据先验，迭代2再加入 gutMGene 机制特征。

监督标签仍仅来自 Maier 2018 公开体外筛选（生长抑制）；两份数据库的关联只做微生物侧
特征，不充当监督标签，不读入本室 GK 大鼠 16S 数据。迭代前模型 = 上一版 DML 因果校准 RF。
"""
import json
import re
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score, confusion_matrix
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, Descriptors3D, MolSurf, rdMolDescriptors
import rdkit.Chem.SaltRemover as SaltRemover

warnings.filterwarnings("ignore")
RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
DATA, RES = ROOT / "data", ROOT / "results"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
t0 = time.time()

# ==================== 1. 复现上一版数据矩阵 ====================
drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid = [s for s, tid in prov["genome_map"].items() if tid and prov["ko_counts"].get(s, 0) > 0]
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
col2sp = {}
for col in m3.columns:
    if "NT" not in str(col):
        continue
    key = str(col).split("(")[0].strip()
    for sp in valid:
        if key.lower().startswith(" ".join(sp.split()[:2]).lower()) or sp.lower().startswith(key.lower()):
            col2sp[col] = sp
            break
rec = []
for _, r in m3.iterrows():
    dn = str(r["chemical_name"]).strip()
    if dn not in drug.index:
        continue
    for col, sp in col2sp.items():
        p = r[col]
        if pd.isna(p):
            continue
        rec.append((dn, sp, int(float(p) < 0.01)))
y = np.array([r[2] for r in rec])
g_drug = np.array([r[0] for r in rec])
g_mic = np.array([r[1] for r in rec])
drug_names, mic_names = list(drug.columns), list(mic.columns)
D = np.where(np.isnan(drug.loc[g_drug].values.astype(float)),
             np.nanmedian(drug.values.astype(float), axis=0),
             drug.loc[g_drug].values.astype(float))
M = np.where(np.isnan(mic.loc[g_mic].values.astype(float)),
             np.nanmedian(mic.values.astype(float), axis=0),
             mic.loc[g_mic].values.astype(float))
Xfull = np.hstack([D, M])
Xfull = np.where(np.isnan(Xfull), np.nanmedian(Xfull, axis=0), Xfull)
zv = Xfull.var(axis=0) > 1e-12
wt = pd.read_csv(RES / "v1_causal_weights.csv").set_index("pathway")
w_mic = wt.loc[mic_names, "weight"].values.astype(float)
Xc = np.hstack([D, M * w_mic])[:, zv]  # 迭代前：上一版因果增强模型
print("base pairs", len(y), "strains", len(set(g_mic)), "features", Xc.shape[1], flush=True)

# ==================== 2. 迭代1：MicrobeTCM 微生物证据先验 ====================
def norm(s):
    s = str(s).strip().lower()
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(s.split())

def genus(s):
    parts = norm(s).split()
    return parts[0] if parts else ""

mt = pd.read_csv(DATA / "external_db/microbetcm_clean/microbetcm_drug_microbe_pairs.csv",
                 dtype=str, keep_default_na=False)
mt["n_validated"] = mt["n_validated"].astype(int)
mt["n_forecast"] = mt["n_forecast"].astype(int)
mt["_name"] = mt["microbe_name"].map(norm)
mt["_genus"] = mt["_name"].map(lambda s: s.split()[0] if s else "")
MT_COLS = ["mt_n_pairs_log", "mt_n_up_log", "mt_n_down_log", "mt_up_ratio",
           "mt_n_drugs_log", "mt_n_formula_log", "mt_n_herb_log", "mt_n_ingredient_log"]

def mt_aggregate(df):
    up = (df["abundance_direction"] == "up").astype(int)
    down = (df["abundance_direction"] == "down").astype(int)
    n = len(df)
    return [
        np.log1p(n), np.log1p(up.sum()), np.log1p(down.sum()),
        up.sum() / max(1, up.sum() + down.sum()),
        np.log1p(df["drug_name"].nunique()),
        np.log1p((df["drug_type"] == "formula").sum()),
        np.log1p((df["drug_type"] == "herb").sum()),
        np.log1p((df["drug_type"] == "ingredient").sum()),
    ]

mt_species = {k: mt_aggregate(v) for k, v in mt[mt["_name"] != ""].groupby("_name", sort=False)}
mt_genus = {k: mt_aggregate(v) for k, v in mt[mt["_genus"] != ""].groupby("_genus", sort=False)}

# ==================== 3. 迭代2：gutMGene 菌-代谢物-宿主基因机制特征 ====================
GD = DATA / "external_db" / "gutMGene"
gene_frames = [pd.read_csv(GD / "Gut Microbe-Gene-human.csv", dtype=str, keep_default_na=False),
               pd.read_csv(GD / "Gut Microbe-Gene-mouse.csv", dtype=str, keep_default_na=False)]
met_frames = [pd.read_csv(GD / "Gut Microbe-Microbial metabolite-human.csv", dtype=str, keep_default_na=False),
              pd.read_csv(GD / "Gut Microbe-Microbial metabolite-mouse.csv", dtype=str, keep_default_na=False)]
for df in gene_frames + met_frames:
    df["_name"] = df["Gut Microbe (ID)"].map(norm)
    df["_genus"] = df["_name"].map(lambda s: s.split()[0] if s else "")

GUT_COLS = ["gut_gene_human_log", "gut_gene_mouse_log", "gut_gene_causal_log",
            "gut_gene_correl_log", "gut_gene_activation_log", "gut_gene_inhibition_log",
            "gut_metab_human_log", "gut_metab_mouse_log", "gut_metab_causal_log",
            "gut_metab_correl_log", "gut_scfa_log", "gut_evidence_log"]

def gut_aggregate(name, gname):
    gs = [df[df["_name"] == name] for df in gene_frames] if name else []
    ms = [df[df["_name"] == name] for df in met_frames] if name else []
    if not any(len(x) for x in gs + ms):
        gs = [df[df["_genus"] == gname] for df in gene_frames]
        ms = [df[df["_genus"] == gname] for df in met_frames]
    gh, gm = gs
    mh, mm = ms
    gene_all = pd.concat(gs, ignore_index=True)
    met_all = pd.concat(ms, ignore_index=True)
    scfa = met_all["Metabolite (ID)"].str.contains(
        "butyrate|acetate|propionate|lactate|short chain", case=False, regex=True, na=False).sum()
    ev = 0
    for df in gene_frames + met_frames:
        sub = df[df["_name"] == name] if name else df[df["_genus"] == gname]
        ev += pd.to_numeric(sub["Evidence Number"], errors="coerce").fillna(0).sum()
    return [
        np.log1p(len(gh)), np.log1p(len(gm)),
        np.log1p((gene_all["Evidence"] == "causally").sum()),
        np.log1p((gene_all["Evidence"] == "correlatively").sum()),
        np.log1p((gene_all["Alteration"] == "activation").sum()),
        np.log1p((gene_all["Alteration"] == "inhibition").sum()),
        np.log1p(len(mh)), np.log1p(len(mm)),
        np.log1p((met_all["Evidence"] == "causally").sum()),
        np.log1p((met_all["Evidence"] == "correlatively").sum()),
        np.log1p(scfa), np.log1p(ev),
    ]

def build_features(strains, kind):
    rows = []
    for s in strains:
        name, gname = norm(s), genus(s)
        if kind == "mt":
            v = mt_species.get(name, mt_genus.get(gname, [0.0] * len(MT_COLS)))
        else:
            v = gut_aggregate(name, gname)
        rows.append(v)
    arr = np.array(rows, dtype=float)
    return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

mt_by_strain = build_features(sorted(set(g_mic)), "mt")
gut_by_strain = build_features(sorted(set(g_mic)), "gut")
strain_index = {s: i for i, s in enumerate(sorted(set(g_mic)))}
F_mt = mt_by_strain[[strain_index[s] for s in g_mic]]
F_gut = gut_by_strain[[strain_index[s] for s in g_mic]]
X1 = np.hstack([Xc, F_mt])
X2 = np.hstack([X1, F_gut])
print("iteration feature shapes", X1.shape, X2.shape,
      "mt matched", int((F_mt.sum(axis=1) > 0).sum()), "gut matched", int((F_gut.sum(axis=1) > 0).sum()), flush=True)

# ==================== 4. 三版模型同划分训练比较 ====================
def metrics(ytrue, prob):
    pred = (prob >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(ytrue, pred, labels=[0, 1]).ravel()
    sens = tp / (tp + fn) if tp + fn else 0
    spec = tn / (tn + fp) if tn + fp else 0
    return dict(roc_auc=roc_auc_score(ytrue, prob), pr_auc=average_precision_score(ytrue, prob),
                youden_j=sens + spec - 1, sensitivity=sens, specificity=spec)

splits = {
    "随机划分": list(StratifiedKFold(n_splits=5, shuffle=True, random_state=2026).split(Xc, y)),
    "留一菌种": list(GroupKFold(n_splits=5).split(Xc, y, g_mic)),
    "留一药物": list(GroupKFold(n_splits=5).split(Xc, y, g_drug)),
}
models = {"迭代前模型": Xc, "迭代1_MicrobeTCM": X1, "迭代2_加gutMGene": X2}
rows = []
for scen, spl in splits.items():
    for mname, Xm in models.items():
        for k, (tr, te) in enumerate(spl):
            clf = RandomForestClassifier(n_estimators=140, random_state=42 + k, n_jobs=-1)
            clf.fit(Xm[tr], y[tr])
            m = metrics(y[te], clf.predict_proba(Xm[te])[:, 1])
            m.update(scenario=scen, model=mname, fold=k)
            rows.append(m)
        print(scen, mname, pd.DataFrame([r for r in rows if r["scenario"] == scen and r["model"] == mname])[
            ["roc_auc", "pr_auc"]].mean().round(4).to_dict(), flush=True)
comp = pd.DataFrame(rows)
comp.to_csv(RES / "v2_iteration_metrics.csv", index=False, encoding="utf-8-sig")
comp.groupby(["scenario", "model"])[["roc_auc", "pr_auc", "youden_j"]].mean().round(4).to_csv(
    RES / "v2_iteration_summary.csv", encoding="utf-8-sig")
print("metrics saved", flush=True)

# ==================== 5. 全量训练并预测两药 ====================
finals = {}
for mname, Xm in models.items():
    finals[mname] = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(Xm, y)
strains = sorted(set(g_mic))
Mstr = np.where(np.isnan(mic.loc[strains].values.astype(float)),
                np.nanmedian(mic.values.astype(float), axis=0),
                mic.loc[strains].values.astype(float))
Dmean = np.nanmedian(D, axis=0)
met_name = [n for n in drug.index if "metformin" in n.lower()][0]
d_met = np.where(np.isnan(drug.loc[met_name].values.astype(float)), Dmean,
                 drug.loc[met_name].values.astype(float))

nb = json.loads((BASE / "drug_microbiome-main/drug_microbiome-main/1 - data_preprocessing/get_drug_descriptors.ipynb").read_text(encoding="utf-8"))
lines = [ln.strip() for ln in "".join(nb["cells"][1]["source"]).split("\n")
         if ln.strip().startswith('smiles_df["') and "=" in ln]
comp_json = json.loads((ROOT.parent / "任务3_干实验实现/results/lwdh_compound_pubchem.json").read_text(encoding="utf-8"))
remover = SaltRemover.SaltRemover(); feats = []
for name, meta in comp_json.items():
    s = meta.get("smiles")
    if not s:
        continue
    mol = Chem.MolFromSmiles(s)
    if mol is None:
        continue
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
        try:
            exec(ln, env)
        except Exception:
            key = re.match(r'smiles_df\["([^"]+)"\]', ln).group(1)
            env["smiles_df"][key] = float("nan")
    feats.append([env["smiles_df"].get(c, float("nan")) for c in drug_names])
d_lwdh = np.where(np.isnan(np.nanmean(np.array(feats, dtype=float), axis=0)), Dmean,
                  np.nanmean(np.array(feats, dtype=float), axis=0))
mt_strain = mt_by_strain[[strain_index[s] for s in strains]]
gut_strain = gut_by_strain[[strain_index[s] for s in strains]]

def predict(dvec, label):
    base = np.hstack([np.tile(dvec, (len(strains), 1)), Mstr * w_mic])[:, zv]
    x1 = np.hstack([base, mt_strain])
    x2 = np.hstack([x1, gut_strain])
    out = pd.DataFrame({"drug": label, "strain": strains})
    for mname, Xm in [("迭代前模型", base), ("迭代1_MicrobeTCM", x1), ("迭代2_加gutMGene", x2)]:
        p = finals[mname].predict_proba(Xm)[:, 1]
        out["prob_" + mname] = p
        out["rank_" + mname] = pd.Series(p).rank(ascending=False).astype(int)
    out["delta_iter2_minus_before"] = out["prob_迭代2_加gutMGene"] - out["prob_迭代前模型"]
    return out.sort_values("prob_迭代2_加gutMGene", ascending=False)

pm = predict(d_met, "Metformin")
pl = predict(d_lwdh, "LWDH")
pm.to_csv(RES / "v2_prediction_metformin.csv", index=False, encoding="utf-8-sig")
pl.to_csv(RES / "v2_prediction_lwdh.csv", index=False, encoding="utf-8-sig")

imp = finals["迭代2_加gutMGene"].feature_importances_
new_names = MT_COLS + GUT_COLS
pd.DataFrame({"feature": new_names, "importance": imp[-len(new_names):]}).sort_values(
    "importance", ascending=False).to_csv(RES / "v2_new_feature_importance.csv", index=False, encoding="utf-8-sig")
json.dump({"pairs": len(y), "strains": len(strains),
           "iter1_features": len(MT_COLS), "iter2_features": len(GUT_COLS),
           "metformin_name": met_name, "lwdh_components": len(feats),
           "elapsed_sec": round(time.time() - t0)},
          open(RES / "v2_pipeline_summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("saved predictions and importance; elapsed", round(time.time() - t0), "s", flush=True)
