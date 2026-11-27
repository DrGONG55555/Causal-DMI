"""从 PubChem 批量获取 Maier 2018 筛选药物的 SMILES（复现 Algavi 2023 药物侧特征输入）。"""
import json, time, sys
from pathlib import Path
import pandas as pd
import requests
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
MAIER = BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx"
OUT = DATA / "maier_drug_smiles_pubchem.json"

s1 = pd.read_excel(MAIER, sheet_name="S3a. Adjusted p-values")
names = s1["chemical_name"].astype(str).tolist()
print("drugs in Maier S3a:", len(names), flush=True)

res = {}
if OUT.exists():
    res = json.loads(OUT.read_text(encoding="utf-8"))
    print("resume with", len(res), flush=True)

sess = requests.Session()
sess.headers.update({"User-Agent": "Mozilla/5.0 (LWDH-microbiome-repro; academic)"})

for i, n in enumerate(names):
    if n in res and res[n].get("smiles"):
        continue
    try:
        u = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{quote(n, safe='')}/property/ConnectivitySMILES,MolecularFormula,MolecularWeight/JSON"
        r = sess.get(u, timeout=25)
        if r.ok:
            p = r.json()["PropertyTable"]["Properties"][0]
            res[n] = {"cid": p.get("CID"), "smiles": p.get("ConnectivitySMILES"),
                      "formula": p.get("MolecularFormula"), "mw": p.get("MolecularWeight")}
        else:
            res[n] = {"cid": None, "smiles": None, "error": f"HTTP {r.status_code}"}
    except Exception as e:
        res[n] = {"cid": None, "smiles": None, "error": str(e)[:80]}
    if (i + 1) % 50 == 0:
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        got = sum(1 for v in res.values() if v.get("smiles"))
        print(f"{i+1}/{len(names)}  smiles={got}", flush=True)
    time.sleep(0.12)

OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
got = sum(1 for v in res.values() if v.get("smiles"))
print("DONE smiles", got, "/", len(names), flush=True)
