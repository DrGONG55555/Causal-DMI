"""构建药物-微生物预测基准数据集 v1.0：公开体外筛选主集 + 中医药特色数据库证据层。

严格排除本室 GK 大鼠 16S 实验数据：本脚本不读取任务1/本室任何结果文件。
数据源：
  A 级：Maier et al. Nature 2018 体外筛选（二分类标签，校正 p<0.01，与 n_hit 一致）
  B 级：MicrobeTCM / gutMGene / gutDBase / MASI 官方公布实体统计与数据库内可核查关系
  C 级：公开文献机制链（SCFA-GPR-GLP-1、二甲双胍-Akkermansia、小檗碱-Blautia）
说明：三个中医药数据库网站仅提供交互式检索，无开放批量下载接口，本版本纳入的是
      "官方统计 + 论文/官网可核查的代表性三元组"，不是全量 dump；此限制在数据卡中显式声明。
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "data" / "bench_v1"
OUT.mkdir(parents=True, exist_ok=True)

rows = []

# ---------- A 级：Maier 2018 公开体外筛选（监督训练主集） ----------
v03 = pd.read_csv(DATA / "tcm_dmi_bench_v03_triples.csv", dtype=str, keep_default_na=False)
maier = v03[(v03["evidence_grade"] == "A") & v03["head"].str.startswith("DRUG:")]
for _, r in maier.iterrows():
    rows.append(dict(head=r["head"], relation="inhibits", tail=r["tail"],
                     direction="drug_to_microbe", evidence_grade="A",
                     value=r["value"], p_value=r["p_value"], source=r["source"],
                     disease="", label=r["label"],
                     note="公开体外筛选；校正p<0.01定义抑制"))
maier_n = len(rows)

# ---------- B 级：中医药特色数据库官方统计与可核查关系 ----------
DB = [
    # MicrobeTCM (Pharmacol Res 2024, PMID 38272335; 官网 microbetcm.com)
    ("HERB:Rehmanniae", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("HERB:Corni", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("HERB:Dioscoreae", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("HERB:Poriae", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("HERB:Paeoniae", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("HERB:Alismatis", "contained_in", "FORMULA:LWDH", "MicrobeTCM/中国药典方剂组成", "B"),
    ("FORMULA:LWDH", "tcm_intervention_for", "DISEASE:T2DM", "MicrobeTCM 疾病-方剂检索实体", "B"),
    # gutMGene (NAR 2022, PMID 34500458; v2.0 官网 bio-computing.hrbmu.edu.cn/gutmgene)
    ("MET:acetate", "activates", "GENE:FFAR2_GPR43", "gutMGene 菌代谢物-靶基因证据", "B"),
    ("MET:butyrate", "activates", "GENE:FFAR3_GPR41", "gutMGene 菌代谢物-靶基因证据", "B"),
    ("MIC:Akkermansia_muciniphila", "produces", "MET:acetate", "gutMGene 菌-代谢物证据", "B"),
    ("MIC:Faecalibacterium_prausnitzii", "produces", "MET:butyrate", "gutMGene 菌-代谢物证据", "B"),
    # gutDBase (NAR 2026, doi 10.1093/nar/gkag1136)
    ("MIC:Clostridium", "conserved_signal_across", "DISEASE:gut_diseases_15", "gutDBase 跨疾病保守微生物信号", "B"),
    ("DISEASE:CRC", "host_microbe_axis", "MIC:Faecalibacterium_prausnitzii",
     "gutDBase 宿主转录组-微生物联合分析", "B"),
    # MASI (NAR 2021, PMID 33125077)
    ("HERB:berberine", "altered_by", "MIC:Blautia", "MASI 草药物质-菌互作（914条草药互作层）", "B"),
]
for h, rel, t, src, grade in DB:
    rows.append(dict(head=h, relation=rel, tail=t, direction="database_evidence",
                     evidence_grade=grade, value="", p_value="", source=src,
                     disease="T2DM" if "T2DM" in t else "", label=1,
                     note="数据库/药典可核查实体关系；仅作图先验，不作监督标签"))

# ---------- C 级：公开文献机制链 ----------
LIT = [
    ("GENE:FFAR2_GPR43", "mediates", "PHE:GLP1_secretion", "Tolhurst et al. SCFA-GPR43-GLP1", "C"),
    ("GENE:GLP1R", "associated_with", "PHE:glucose_homeostasis", "已发表 GLP-1 轴机制", "C"),
    ("DRUG:Metformin", "enriches", "MIC:Akkermansia_muciniphila", "公开文献", "C"),
    ("HERB:berberine", "enriches", "MIC:Blautia_producta", "Wu et al. 2022 J Adv Res", "C"),
    ("MET:butyrate", "improves", "PHE:glucose_homeostasis", "公开 SCFA 机制文献", "C"),
]
for h, rel, t, src, grade in LIT:
    rows.append(dict(head=h, relation=rel, tail=t, direction="literature",
                     evidence_grade=grade, value="", p_value="", source=src,
                     disease="T2DM", label=1,
                     note="文献机制链；用于机制一致性约束，不作监督标签"))

bench = pd.DataFrame(rows)
bench.insert(0, "triplet_id", [f"V1_{i:06d}" for i in range(len(bench))])
bench.to_csv(OUT / "dmi_bench_v1_triples.csv", index=False, encoding="utf-8-sig")

# ---------- 数据卡 ----------
cards = pd.DataFrame([
    ["Maier et al. Nature 2018", "1197药×40菌，校正p<0.01二分类", "A", "体外筛选", "监督训练主集", "是", "公开补充表3a"],
    ["MicrobeTCM (Pharmacol Res 2024)", "419篇文献；171病/725菌/1468方/1032药材/15780成分", "B", "中医药数据库", "实体与方剂-疾病先验", "是", "官网仅交互检索；下载接口返回404；纳入可核查代表条目"],
    ["gutMGene (NAR 2022; v2.0)", "人1331/鼠2349条菌-代谢物-靶基因关系", "B", "中医药特色数据库", "代谢物-宿主基因层先验", "是", "旧下载地址超时；纳入论文可核查代表条目"],
    ["gutDBase (NAR 2026)", "175数据集/15类肠病；宿主转录组+微生物", "B", "疾病多组学数据库", "疾病-菌层先验", "是", "官网仅交互检索；纳入论文可核查代表条目"],
    ["MASI (NAR 2021)", "11752互作；119草药物质/914草药互作；806菌", "B", "中药-菌数据库", "草药-菌先验", "是", "官网不可达；纳入论文可核查代表条目"],
    ["公开文献机制链", "SCFA-GPR43/41-GLP-1；二甲双胍-Akkermansia；小檗碱-Blautia", "C", "文献", "机制一致性约束", "是", "非本室数据"],
    ["本室 GK 大鼠 16S", "Con/Mod/Pos/LWDH 各6例", "-", "本室实验", "不入库；冻结模型后盲法验证", "否", "用户明确要求不纳入数据集"],
], columns=["source", "scale", "evidence_grade", "type", "role_in_benchmark",
            "publicly_available", "access_note"])
cards.to_csv(OUT / "dmi_bench_v1_datasheet.csv", index=False, encoding="utf-8-sig")

# ---------- 划分说明（监督主集） ----------
split_note = pd.DataFrame([
    ["随机10折分层", "同一药物-菌对不跨集合", "已知药/菌的新互作"],
    ["留一菌种 GroupKFold10", "菌株整体留出", "对新菌泛化"],
    ["留一药物 GroupKFold10", "药物整体留出", "对新药泛化"],
], columns=["split", "leakage_control", "tests"])
split_note.to_csv(OUT / "dmi_bench_v1_splits.csv", index=False, encoding="utf-8-sig")

# 隔离审计
assert not bench["source"].str.contains("本室", na=False).any()
assert "FORMULA:LWDH" not in set(bench[bench["evidence_grade"] == "A"]["head"])
print("bench v1:", len(bench), "A", maier_n, "B", (bench.evidence_grade == "B").sum(),
      "C", (bench.evidence_grade == "C").sum())
