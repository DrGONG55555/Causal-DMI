"""补跑两药菌群预测：复用 r21 已估计的因果权重，重新训练全量模型并预测二甲双胍与 LWDH。"""
import json, re, warnings, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, Descriptors3D, MolSurf, rdMolDescriptors
import rdkit.Chem.SaltRemover as SaltRemover

warnings.filterwarnings("ignore"); RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
DATA, RES = ROOT / "data", ROOT / "results"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")

drug = pd.read_csv(DATA / "drug_rdkit_descriptors_92.csv", index_col=0)
mic = pd.read_csv(DATA / "microbe_kegg_pathway_features.csv", index_col=0)
prov = json.loads((DATA / "microbe_feature_provenance.json").read_text(encoding="utf-8"))
valid = [s for s, tid in prov["genome_map"].items() if tid and prov["ko_counts"].get(s, 0) > 0]
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
col2sp = {}
for col in m3.columns:
    if "NT" not in str(col): continue
    key = str(col).split("(")[0].strip()
    for sp in valid:
        if key.lower().startswith(" ".join(sp.split()[:2]).lower()) or sp.lower().startswith(key.lower()):
            col2sp[col] = sp; break
rec = []
for _, r in m3.iterrows():
    dn = str(r["chemical_name"]).strip()
    if dn not in drug.index: continue
    for col, sp in col2sp.items():
        p = r[col]
        if pd.isna(p): continue
        rec.append((dn, sp, int(float(p) < 0.01)))
y = np.array([r[2] for r in rec])
gv = np.array([r[0] for r in rec]); gm = np.array([r[1] for r in rec])
drug_names = list(drug.columns); mic_names = list(mic.columns)
D = drug.loc[gv].values.astype(float); M = mic.loc[gm].values.astype(float)
D = np.where(np.isnan(D), np.nanmedian(D, axis=0), D)
M = np.where(np.isnan(M), np.nanmedian(M, axis=0), M)
Xfull = np.hstack([D, M])
med = np.nanmedian(Xfull, axis=0); Xfull = np.where(np.isnan(Xfull), med, Xfull)
zv = Xfull.var(axis=0) > 1e-12
X = Xfull[:, zv]

wt = pd.read_csv(RES / "v1_causal_weights.csv").set_index("pathway")
w_mic = wt.loc[mic_names, "weight"].values.astype(float)
Xcfull = np.hstack([D, M * w_mic]); Xc = Xcfull[:, zv]
print("train shapes", X.shape, Xc.shape, flush=True)

t0 = time.time()
final_base = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(X, y)
final_causal = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(Xc, y)
print("trained", round(time.time()-t0), "s", flush=True)

strains = sorted(set(gm))
Mstr = mic.loc[strains].values.astype(float)
Mstr = np.where(np.isnan(Mstr), np.nanmedian(M, axis=0), Mstr)
Dmean = np.nanmedian(D, axis=0)

# 二甲双胍（Maier 药物中已有盐酸二甲双胍）
met_name = [n for n in drug.index if "metformin" in n.lower()][0]
d_met = np.where(np.isnan(drug.loc[met_name].values.astype(float)), Dmean,
                 drug.loc[met_name].values.astype(float))

# LWDH：13 成分描述符平均场
nb = json.loads((BASE / "drug_microbiome-main/drug_microbiome-main/1 - data_preprocessing/get_drug_descriptors.ipynb").read_text(encoding="utf-8"))
lines = [ln.strip() for ln in "".join(nb["cells"][1]["source"]).split("\n")
         if ln.strip().startswith('smiles_df["') and "=" in ln]
comp_json = json.loads((ROOT.parent / "任务3_干实验实现/results/lwdh_compound_pubchem.json").read_text(encoding="utf-8"))
remover = SaltRemover.SaltRemover(); feats = []
for name, meta in comp_json.items():
    s = meta.get("smiles")
    if not s: continue
    mol = Chem.MolFromSmiles(s)
    if mol is None: continue
    mol1 = remover.StripMol(Chem.AddHs(mol))
    try:
        AllChem.EmbedMolecule(mol1, randomSeed=42, maxAttempts=30)
        AllChem.MMFFOptimizeMolecule(mol1, maxIters=200)
    except Exception: pass
    env = dict(Chem=Chem, Descriptors=Descriptors, Descriptors3D=Descriptors3D,
               MolSurf=MolSurf, rdMolDescriptors=rdMolDescriptors, mol1=mol1,
               smiles_df={}, np=np, pd=pd, AllChem=AllChem)
    for ln in lines:
        try: exec(ln, env)
        except Exception:
            key = re.match(r'smiles_df\["([^"]+)"\]', ln).group(1)
            env["smiles_df"][key] = float("nan")
    feats.append([env["smiles_df"].get(c, float("nan")) for c in drug_names])
comp_arr = np.array(feats, dtype=float)
d_lwdh = np.nanmean(comp_arr, axis=0)
d_lwdh = np.where(np.isnan(d_lwdh), Dmean, d_lwdh)


def predict(dvec, label):
    Xb_full = np.hstack([np.tile(dvec, (len(strains), 1)), Mstr])
    Xc_full = np.hstack([np.tile(dvec, (len(strains), 1)), Mstr * w_mic])
    pb = final_base.predict_proba(Xb_full[:, zv])[:, 1]
    pc = final_causal.predict_proba(Xc_full[:, zv])[:, 1]
    df = pd.DataFrame({"drug": label, "strain": strains, "prob_before": pb,
                       "prob_after": pc, "delta": pc - pb})
    df["rank_before"] = df["prob_before"].rank(ascending=False).astype(int)
    df["rank_after"] = df["prob_after"].rank(ascending=False).astype(int)
    return df.sort_values("prob_after", ascending=False)

pm = predict(d_met, "Metformin"); pl = predict(d_lwdh, "LWDH")
pm.to_csv(RES / "v1_prediction_metformin.csv", index=False, encoding="utf-8-sig")
pl.to_csv(RES / "v1_prediction_lwdh.csv", index=False, encoding="utf-8-sig")
p = RES / "v1_pipeline_summary.json"
s = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
s.update({"pairs": len(y), "drugs": len(set(gv)), "strains": len(set(gm)),
          "positives": int(y.sum()), "metformin_name": met_name, "lwdh_components": len(feats),
          "prediction_note": "两药预测复用 r21 的 DML 权重；全量 RF 300 trees"})
p.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
print("saved predictions", len(pm), len(pl), flush=True)
print("met top5", pm.head(5)[["strain", "prob_after"]].to_string(index=False), flush=True)
print("lwdh top5", pl.head(5)[["strain", "prob_after"]].to_string(index=False), flush=True)
