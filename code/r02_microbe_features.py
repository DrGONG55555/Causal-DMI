"""复现 Algavi 2023 微生物侧特征：KEGG 通路 KO 计数（KO 在多通路间按份分配）。

数据来源：
- 论文 Supplementary Data 1 给出 148 个 KEGG 通路名称
- Maier 2018 S2 给出 40 菌株学名
- KEGG REST 提供参考基因组的 KO 列表与 pathway-KO 关系
说明：原论文使用 IMG GOLD 的菌株级 KO 注释；本复现使用 KEGG 参考基因组，
属于"可复现近似"，在报告中明确标注偏差。
"""
import json, re, time
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
SESSION = requests.Session()

def get(url, cache):
    p = DATA / cache
    if p.exists():
        return p.read_text(encoding="utf-8")
    for attempt in range(3):
        try:
            r = SESSION.get(url, timeout=90)
            if r.ok:
                p.write_text(r.text, encoding="utf-8")
                return r.text
        except Exception:
            time.sleep(1)
    raise RuntimeError("fetch failed " + url)

def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())

# 1) 论文 148 通路名
sd1 = pd.read_excel(BASE / "algavi_paper_data/41467_2023_39264_MOESM3_ESM.xlsx",
                    sheet_name="Supplementary Data 1", header=None)
sd1.columns = ["name", "type", "cat"]
paths = sd1.iloc[2:].dropna(subset=["name"])
paths = paths[paths["type"] == "Microbe"]["name"].astype(str).tolist()
print("paper pathways", len(paths))

# 2) KEGG pathway 名称表
raw = get("https://rest.kegg.jp/list/pathway", "kegg_pathway_list.txt")
pname = {}
for line in raw.strip().split("\n"):
    pid, nm = line.split("\t", 1)
    pname[pid] = nm
# 规范化名称匹配：优先 ko 前缀（数据集）而非 map 前缀（参考通路图）
by_norm = {}
for pid, nm in pname.items():
    by_norm.setdefault(norm(nm), pid)

ALIAS = {
    "Carbon_fixation_in_photosynthetic_organisms": "map00710",
    "Carbon_fixation_pathways_in_prokaryotes": "map00720",
    "Porphyrin_and_chlorophyll_metabolism": "map00860",
    "Glucosinolate_biosynthesis": "map00966",
    "Limonene_and_pinene_degradation": "map00903",
    "Biosynthesis_of_antibiotics": "map01130",
    "Synthesis_and_degradation_of_ketone_bodies": "map00072",
}
mapping = {}
unmatched = []
for p in paths:
    key = norm(p)
    if p in ALIAS and ALIAS[p] in pname:
        mapping[p] = ALIAS[p]
    elif key in by_norm:
        mapping[p] = by_norm[key]
    else:
        # 后缀模糊：HIF1A signaling pathway 等
        cand = [pid for nm, pid in by_norm.items() if key and (key in nm or nm in key)]
        if len(cand) == 1:
            mapping[p] = cand[0]
        else:
            unmatched.append(p)
print("matched", len(mapping), "unmatched", len(unmatched), unmatched[:20])

# 3) pathway -> KO 关系（只用匹配上的 ko 通路）
raw = get("https://rest.kegg.jp/link/ko/pathway", "kegg_pathway_ko.txt")
path_kos = {}
for line in raw.strip().split("\n"):
    a, b = line.split("\t")
    pid = a.replace("path:", "")
    if pid in mapping.values():
        path_kos.setdefault(pid, set()).add(b.replace("ko:", ""))

# KO 出现在多少个选定通路中（用于按份分配）
ko_count = {}
for pid, kset in path_kos.items():
    for ko in kset:
        ko_count[ko] = ko_count.get(ko, 0) + 1

# 4) 菌株 -> KEGG 参考基因组
s2 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_2.xlsx",
                   sheet_name="S2. Species selection", header=None)
species = [str(x).strip() for x in s2.iloc[3:, 6].tolist()]
species = [x for x in species if x and x != "nan"][:40]
s1 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
strain_cols = [c for c in s1.columns if "NT" in str(c)]

genome_map, ko_sets = {}, {}
for sp in species:
    q = " ".join(sp.split()[:2])
    txt = get("https://rest.kegg.jp/find/genome/" + requests.utils.quote(q),
              "kegg_find_" + re.sub(r"\W+", "_", q) + ".txt")
    lines = [l for l in txt.strip().split("\n") if l]
    tid = lines[0].split("\t")[0] if lines else None
    genome_map[sp] = tid
    if tid:
        ktxt = get(f"https://rest.kegg.jp/link/ko/{tid}", "kegg_ko_" + tid + ".txt")
        ko_sets[sp] = set(l.split("\t")[1].replace("ko:", "") for l in ktxt.strip().split("\n") if "\t" in l)
    else:
        ko_sets[sp] = set()
    time.sleep(0.1)

# 5) 计算每条菌的 148 维通路得分：KO 按出现通路数均分
feat = {}
for sp in species:
    ks = ko_sets[sp]
    vals = []
    for p in paths:
        pid = mapping.get(p)
        kos = path_kos.get(pid, set()) if pid else set()
        vals.append(sum(1.0 / ko_count[ko] for ko in kos & ks) if kos else 0.0)
    feat[sp] = vals

df = pd.DataFrame.from_dict(feat, orient="index", columns=paths)
df.index.name = "species"
df.to_csv(DATA / "microbe_kegg_pathway_features.csv", encoding="utf-8-sig")
json.dump({"pathway_mapping": mapping, "unmatched": unmatched,
           "genome_map": genome_map,
           "ko_counts": {sp: len(v) for sp, v in ko_sets.items()}},
          open(DATA / "microbe_feature_provenance.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved features", df.shape, "genomes found", sum(1 for v in genome_map.values() if v))
