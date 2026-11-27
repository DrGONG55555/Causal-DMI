"""并发补全剩余药物的 PubChem SMILES（复用 r01 的断点文件）。"""
import json, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd, requests
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
OUT = DATA / "maier_drug_smiles_pubchem.json"
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
names = m3["chemical_name"].astype(str).tolist()
res = json.loads(OUT.read_text(encoding="utf-8"))
todo = [n for n in names if n not in res or not res[n].get("smiles")]
print("todo", len(todo), flush=True)
lock = threading.Lock()

def fetch(n):
    try:
        u = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{quote(n, safe='')}/property/ConnectivitySMILES,MolecularFormula,MolecularWeight/JSON"
        r = requests.get(u, timeout=25, headers={"User-Agent": "Mozilla/5.0 academic"})
        if r.ok:
            p = r.json()["PropertyTable"]["Properties"][0]
            return n, {"cid": p.get("CID"), "smiles": p.get("ConnectivitySMILES"),
                       "formula": p.get("MolecularFormula"), "mw": p.get("MolecularWeight")}
        return n, {"cid": None, "smiles": None, "error": f"HTTP {r.status_code}"}
    except Exception as e:
        return n, {"cid": None, "smiles": None, "error": str(e)[:80]}

with ThreadPoolExecutor(max_workers=8) as ex:
    futs = [ex.submit(fetch, n) for n in todo]
    for i, f in enumerate(as_completed(futs), 1):
        n, v = f.result()
        with lock:
            res[n] = v
        if i % 50 == 0:
            OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
            print(i, "/", len(todo), flush=True)

OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("DONE total", len(res), "with smiles", sum(1 for v in res.values() if v.get("smiles")), flush=True)
