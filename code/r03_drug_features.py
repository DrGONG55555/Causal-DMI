"""复现 Algavi 2023 / get_drug_descriptors.ipynb：按原 notebook 的每一行调用计算 RDKit 描述符。

严格复现点：
- Chem.MolFromSmiles → Chem.AddHs → SaltRemover.StripMol
- AllChem.EmbedMolecule + MMFFOptimizeMolecule（3D 描述符需要构象）
- 逐行执行 notebook 中 smiles_df[...] = ... 的赋值语句
- 仅保留 Supplementary Data 1 列出的 92 个药物特征
"""
import json, warnings, re
from pathlib import Path
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, Descriptors3D, MolSurf, rdMolDescriptors
import rdkit.Chem.SaltRemover as SaltRemover

RDLogger.DisableLog("rdApp.*")
warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
NB = BASE / "drug_microbiome-main/drug_microbiome-main/1 - data_preprocessing/get_drug_descriptors.ipynb"

# 提取 notebook 中描述符赋值语句，原样执行
nb = json.loads(NB.read_text(encoding="utf-8"))
src = "".join(nb["cells"][1]["source"])
lines = [ln.strip() for ln in src.split("\n")
         if ln.strip().startswith('smiles_df["') and "=" in ln]
print("descriptor statements from notebook:", len(lines))

# 特征名直接从论文 Supplementary Data 1 读取
sd1 = pd.read_excel(BASE / "algavi_paper_data/41467_2023_39264_MOESM3_ESM.xlsx",
                    sheet_name="Supplementary Data 1", header=None)
sd1.columns = ["name", "type", "cat"]
sd1 = sd1.iloc[2:].dropna(subset=["name"])
paper92 = sd1[sd1["type"] == "Drug"]["name"].astype(str).tolist()
(DATA / "paper_drug_features.txt").write_text("\n".join(paper92), encoding="utf-8")

smi = json.loads((DATA / "maier_drug_smiles_pubchem.json").read_text(encoding="utf-8"))

remover = SaltRemover.SaltRemover()
rows, failed = {}, []
for i, (name, meta) in enumerate(smi.items()):
    s = meta.get("smiles")
    if not s:
        failed.append((name, "no SMILES"))
        continue
    try:
        mol = Chem.MolFromSmiles(s)
        if mol is None:
            failed.append((name, "invalid SMILES")); continue
        mol1 = Chem.AddHs(mol)
        mol1 = remover.StripMol(mol1)
        try:
            AllChem.EmbedMolecule(mol1, randomSeed=42, maxAttempts=30)
            AllChem.MMFFOptimizeMolecule(mol1, maxIters=200)
        except Exception:
            pass
        env = dict(Chem=Chem, Descriptors=Descriptors, Descriptors3D=Descriptors3D,
                   MolSurf=MolSurf, rdMolDescriptors=rdMolDescriptors,
                   mol1=mol1, smiles_df={}, np=__import__("numpy"),
                   pd=pd, AllChem=AllChem)
        for ln in lines:
            try:
                exec(ln, env)
            except Exception:
                # 版本差异/构象缺失：该描述符置 NaN，后续以中位数填补
                key = re.match(r'smiles_df\["([^"]+)"\]', ln).group(1)
                env["smiles_df"][key] = float("nan")
        rows[name] = env["smiles_df"]
    except Exception as e:
        failed.append((name, str(e)[:80]))
    if (i + 1) % 100 == 0:
        print(f"{i+1}/{len(smi)} done", flush=True)

df = pd.DataFrame.from_dict(rows, orient="index")
df.index.name = "chemical_name"
# 只保留论文 92 特征（列名可能带别名差异，缺失则 NaN）
for c in paper92:
    if c not in df.columns:
        df[c] = float("nan")
df = df[paper92]
df.to_csv(DATA / "drug_rdkit_descriptors_92.csv", encoding="utf-8-sig")
json.dump({"n_smiles": sum(1 for v in smi.values() if v.get("smiles")),
           "n_described": len(df), "failed": failed[:50],
           "n_nan_cells": int(df.isna().sum().sum())},
          open(DATA / "drug_feature_provenance.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved", df.shape, "nan cells", int(df.isna().sum().sum()), "failed", len(failed))
