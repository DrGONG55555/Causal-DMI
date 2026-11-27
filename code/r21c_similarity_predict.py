"""补充预测：以药物结构相似性 + 模型影响概率，给出两药“相关联菌群”直观清单。

相似度：Morgan 指纹 Tanimoto（LWDH 用 13 成分平均相似度）。
score(strain) = Σ_i sim_i × P_model(drug_i, strain) / Σ_i sim_i，i 为最相似的 30 个 Maier 药物。
分别用基础模型 / 因果增强模型计算，得到加入因果模块前后的关联菌排序。
"""
import json, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdMolDescriptors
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
rec = [(str(r["chemical_name"]).strip(), sp, int(float(r[col]) < 0.01))
       for _, r in m3.iterrows() if str(r["chemical_name"]).strip() in drug.index
       for col, sp in col2sp.items() if not pd.isna(r[col])]
y = np.array([r[2] for r in rec]); gv = np.array([r[0] for r in rec]); gm = np.array([r[1] for r in rec])
drug_names = list(drug.columns); mic_names = list(mic.columns)
D = np.where(np.isnan(drug.loc[gv].values.astype(float)), np.nanmedian(drug.values.astype(float), axis=0),
             drug.loc[gv].values.astype(float))
M = np.where(np.isnan(mic.loc[gm].values.astype(float)), np.nanmedian(mic.values.astype(float), axis=0),
             mic.loc[gm].values.astype(float))
Xfull = np.hstack([D, M]); zv = Xfull.var(axis=0) > 1e-12; X = Xfull[:, zv]
wt = pd.read_csv(RES / "v1_causal_weights.csv").set_index("pathway")
w_mic = wt.loc[mic_names, "weight"].values.astype(float)
Xc = np.hstack([D, M * w_mic])[:, zv]
fb = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(X, y)
fc = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1).fit(Xc, y)

smi = json.loads((DATA / "maier_drug_smiles_pubchem.json").read_text(encoding="utf-8"))
def fp(s):
    if not isinstance(s, str) or not s: return None
    m = Chem.MolFromSmiles(s)
    if m is None: return None
    return rdMolDescriptors.GetMorganFingerprintAsBitVect(m, 2, nBits=2048)
fps = {n: fp(v.get("smiles", "")) for n, v in smi.items()}
names = [n for n in drug.index if fps.get(n) is not None]

def sims_to(fplist):
    out = {}
    for n in names:
        vals = [DataStructs.TanimotoSimilarity(f, fps[n]) for f in fplist if f is not None]
        out[n] = float(np.mean(vals)) if vals else 0.0
    return out

met_name = [n for n in drug.index if "metformin" in n.lower()][0]
comp = json.loads((ROOT.parent / "任务3_干实验实现/results/lwdh_compound_pubchem.json").read_text(encoding="utf-8"))
targets = {
    "Metformin": sims_to([fp(smi[met_name]["smiles"])]),
    "LWDH": sims_to([fp(v["smiles"]) for v in comp.values() if v.get("smiles")]),
}
strains = sorted(set(gm))
Mstr = np.where(np.isnan(mic.loc[strains].values.astype(float)), np.nanmedian(M, axis=0),
                mic.loc[strains].values.astype(float))
Dmed = np.nanmedian(D, axis=0)

allrows = []
for label, simdict in targets.items():
    top = sorted(simdict.items(), key=lambda kv: -kv[1])[:30]
    top_names = [n for n, _ in top]; top_sim = np.array([s for _, s in top])
    dv = np.array([np.where(np.isnan(drug.loc[n].values.astype(float)), Dmed,
                            drug.loc[n].values.astype(float)) for n in top_names])
    Xb = np.hstack([np.repeat(dv, len(strains), axis=0), np.tile(Mstr, (len(top), 1))])[:, zv]
    Xcq = np.hstack([np.repeat(dv, len(strains), axis=0), np.tile(Mstr * w_mic, (len(top), 1))])[:, zv]
    pb = fb.predict_proba(Xb)[:, 1].reshape(len(top), len(strains))
    pc = fc.predict_proba(Xcq)[:, 1].reshape(len(top), len(strains))
    sb = (top_sim[:, None] * pb).sum(axis=0) / (top_sim.sum() + 1e-9)
    sc = (top_sim[:, None] * pc).sum(axis=0) / (top_sim.sum() + 1e-9)
    df = pd.DataFrame({"drug": label, "strain": strains, "score_before": sb, "score_after": sc})
    df["rank_before"] = df["score_before"].rank(ascending=False).astype(int)
    df["rank_after"] = df["score_after"].rank(ascending=False).astype(int)
    allrows.append(df)
    print(label, "top similar", [(n, round(s, 3)) for n, s in top[:5]], flush=True)
    print("  top strains after", df.nlargest(5, "score_after")[["strain", "score_after"]].to_string(index=False), flush=True)
out = pd.concat(allrows, ignore_index=True)
out.to_csv(RES / "v1_similarity_associated_microbes.csv", index=False, encoding="utf-8-sig")
print("saved", len(out), flush=True)
