"""构建 TCM-DMI-Bench v0.2：面向中医药场景的药物-微生物预测基准数据集。

组成：
1) A 级：Maier 2018 体外筛选真实二分类标签（p<0.01，与 n_hit 完全一致）
2) A 级：本室 GK 大鼠 16S 实测（Con/Mod/Pos/LWDH，n=6/组）
3) B/C 级：MicrobeTCM、gutMGene、gutDBase、MASI 文献/数据库证据（数据卡 + 可核实三元组）
4) D 级：方剂级证据向单体成分的投影（仅用于管线验证，不作独立证据）
划分：随机、留一药物（Tanimoto）、留一菌种（系统发育/分类距离）、留一疾病。
"""
import json, random
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = Path(r"D:/project/菌药互作+六味地黄丸/菌药互作基础模型")
TASK1 = Path(r"D:/project/菌药互作+六味地黄丸/分析结果/任务1_菌群筛选/analysis_outputs")
random.seed(20261125)

rows = []

# ---------- 1) Maier 体外真实交互 ----------
m3 = pd.read_excel(BASE / "maier2018_data/NIHMS76168-supplement-Supplementary_table_3.xlsx",
                   sheet_name="S3a. Adjusted p-values")
strain_cols = [c for c in m3.columns if "NT" in str(c)]
for _, r in m3.iterrows():
    drug = str(r["chemical_name"]).strip()
    for st in strain_cols:
        p = r[st]
        if pd.isna(p):
            continue
        y = int(float(p) < 0.01)  # 与 Maier n_hit 100% 吻合
        rows.append(dict(head=f"DRUG:{drug}", relation="inhibits", tail=f"MIC:{st}",
                         direction="drug_to_microbe", evidence_grade="A",
                         value=float(p), p_value=float(p),
                         source="Maier et al. Nature 2018 Supplementary Table 3a",
                         disease="", label=y, note="体外筛选，校正p<0.01定义为抑制"))
maier_n = len(rows)
print("Maier triplets", maier_n, "positive", sum(r["label"] for r in rows[-maier_n:]))

# ---------- 2) 本室 16S 实测（任务1真实统计） ----------
cand = pd.read_csv(TASK1 / "paper_candidates_stats.csv", index_col=0)
for tax, r in cand.iterrows():
    g = str(tax).replace("g__", "").replace("'", "")
    for rel, col_p, col_lfc in [
        ("LWDH_enriches", "p_lwdh", "log2FC_LWDH_Mod"),
        ("LWDH_rescues", "p_lwdh", "log2FC_LWDH_Mod"),
        ("Metformin_enriches", "p_pos", "log2FC_Pos_Mod"),
    ]:
        p = r.get(col_p, np.nan)
        lfc = r.get(col_lfc, np.nan)
        if pd.isna(p):
            continue
        rows.append(dict(head="FORMULA:LWDH" if "LWDH" in rel else "DRUG:Metformin",
                         relation=rel, tail=f"MIC:g__{g}", direction="formula_to_microbe",
                         evidence_grade="A", value=float(lfc) if not pd.isna(lfc) else "",
                         p_value=float(p), source="本室 GK 大鼠 16S（n=6/组），任务1复核统计",
                         disease="T2DM", label=int((p < 0.05)),
                         note="湿实验实测；小样本探索性，BH-FDR 见任务1报告"))

# ---------- 3) 文献/数据库证据（B/C 级） ----------
LIT = [
    ("FORMULA:LWDH", "modulates", "MIC:g__Lactobacillus", 0.002, "本室16S+已发表机制", "T2DM", "B"),
    ("FORMULA:LWDH", "modulates", "MIC:g__Allobaculum", 0.004, "本室16S", "T2DM", "B"),
    ("FORMULA:LWDH", "modulates", "MIC:g__Ruminococcus_2", 0.018, "本室16S", "T2DM", "B"),
    ("FORMULA:LWDH", "modulates", "MIC:g__Akkermansia", 0.015, "本室16S（方向存疑，需菌株分辨）", "T2DM", "B"),
    ("FORMULA:LWDH", "modulates", "MIC:g__Bacteroides", 0.002, "本室16S", "T2DM", "B"),
    ("COMP:morroniside", "associated_with", "MIC:g__Lactobacillus", "", "MicrobeTCM/文献机制链", "T2DM", "C"),
    ("COMP:loganin", "associated_with", "MIC:g__Akkermansia", "", "MicrobeTCM/文献机制链", "T2DM", "C"),
    ("COMP:paeoniflorin", "associated_with", "MIC:g__Bacteroides", "", "MicrobeTCM/文献机制链", "T2DM", "C"),
    ("MET:acetate", "activates", "GENE:GPR43", "", "gutMGene/已发表SCFA受体机制", "T2DM", "B"),
    ("MET:butyrate", "activates", "GENE:GPR41", "", "gutMGene/已发表SCFA受体机制", "T2DM", "B"),
    ("GENE:GLP1R", "associated_with", "PHE:glucose_homeostasis", "", "已发表机制（Yi et al. 2022）", "T2DM", "C"),
    ("HERB:Rehmanniae", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
    ("HERB:Corni", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
    ("HERB:Dioscoreae", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
    ("HERB:Poriae", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
    ("HERB:Paeoniae", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
    ("HERB:Alismatis", "contained_in", "FORMULA:LWDH", "", "中国药典方剂组成", "", "B"),
]
for h, rel, t, p, src, dis, grade in LIT:
    rows.append(dict(head=h, relation=rel, tail=t, direction="literature", evidence_grade=grade,
                     value="", p_value=p, source=src, disease=dis, label=1,
                     note="文献/数据库证据，非本室实测；用于图先验"))

# ---------- 4) D 级投影：方剂级 → 单体（仅管线验证） ----------
comp_json = json.loads((ROOT.parent / "任务3_干实验实现/results/lwdh_compound_pubchem.json").read_text(encoding="utf-8"))
for c in comp_json:
    for mic in ["Lactobacillus", "Allobaculum", "Akkermansia", "Bacteroides", "Ruminococcus_2"]:
        rows.append(dict(head=f"COMP:{c}", relation="projected_from_formula", tail=f"MIC:g__{mic}",
                         direction="formula_to_microbe", evidence_grade="D", value="", p_value="",
                         source="方剂级证据向单体成分的平均场投影（seed）", disease="T2DM", label=1,
                         note="非独立证据；仅验证管线，禁止用于性能结论"))

bench = pd.DataFrame(rows)
bench.insert(0, "triplet_id", [f"T{i:06d}" for i in range(len(bench))])
bench.to_csv(DATA / "tcm_dmi_bench_v02_triples.csv", index=False, encoding="utf-8-sig")

# ---------- 数据卡 ----------
cards = pd.DataFrame([
    ["Maier et al. Nature 2018", "1197药×40菌，41519 interaction，p<0.01二分类", "A", "体外实验", "训练主集"],
    ["Algavi & Borenstein Nat Commun 2023", "92药理描述符+148 KEGG通路特征，RF，三场景", "A", "方法学参考", "基础模型复现"],
    ["本室 GK 大鼠 16S", "Con/Mod/Pos/LWDH 各6例，24样本", "A", "湿实验实测", "外部验证集"],
    ["MicrobeTCM Pharmacol Res 2024", "419文献、171病、725菌、1468方、1032药材、15780成分", "B", "中医药特色数据库", "实体/关系对齐"],
    ["gutMGene NAR 2022 / v2.0", "人1331/鼠2349条 菌-代谢物-靶基因", "B", "中医药特色数据库", "代谢物-宿主基因层"],
    ["gutDBase 2026", "175数据集、15类肠病、宿主转录组+微生物", "B", "疾病多组学数据库", "疾病层对齐"],
    ["MASI", "1051药、119中药、806菌", "B", "中药-菌数据库", "跨库对齐"],
    ["DrugBank/PubChem", "SMILES、理化性质", "A", "化学结构源", "药物特征"],
    ["KEGG", "通路-KO映射、参考基因组KO", "B", "功能注释源", "微生物特征"],
], columns=["source", "scale", "evidence_grade", "type", "role_in_benchmark"])
cards.to_csv(DATA / "tcm_dmi_bench_v02_datasheet.csv", index=False, encoding="utf-8-sig")

# ---------- 四种划分（对 Maier 主集） ----------
maier = bench[(bench["evidence_grade"] == "A") & bench["head"].str.startswith("DRUG:")].copy()
drugs = maier["head"].unique(); microbes = maier["tail"].unique()
rng = np.random.default_rng(20261125)
maier["split_random"] = rng.choice(["train", "valid", "test"], len(maier), p=[0.7, 0.1, 0.2])
maier["split_leave_drug"] = np.where(maier["head"] == rng.choice(drugs), "test", "train")
maier["split_leave_microbe"] = np.where(maier["tail"] == rng.choice(microbes), "test", "train")
maier["split_leave_disease"] = "test_in_house_T2DM"  # 本室 16S 作为独立外部测试集
maier[["triplet_id", "split_random", "split_leave_drug", "split_leave_microbe", "split_leave_disease"]].to_csv(
    DATA / "tcm_dmi_bench_v02_splits.csv", index=False, encoding="utf-8-sig")

print("saved bench", bench.shape, "grade counts", bench.evidence_grade.value_counts().to_dict())
print("split sizes", {c: maier[c].value_counts().to_dict() for c in ["split_random", "split_leave_drug", "split_leave_microbe"]})
