"""TCM-DMI-Bench v0.3：只保留公开来源数据，彻底移除本室 GK 大鼠 16S 实验数据。

与 v0.2 的关键差异：
  - 删除全部 source 含“本室”的三元组（A/B/C 级）；
  - 删除全部 D 级“方剂级→单体”平均场投影（其候选菌列表来自本室实验）；
  - 删除由本室候选菌名单派生的成分–菌文献条目；
  - splits 中移除“本室 T2DM 外部测试”列，外部验证协议改为报告层面的盲法设计；
  - 新增 exclusion_log.csv，逐条记录被剔除的三元组及原因，便于审计。
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

v02 = pd.read_csv(DATA / "tcm_dmi_bench_v02_triples.csv", dtype=str, keep_default_na=False)
excluded = []
recorded = set()

def drop_mask(mask: pd.Series, reason: str) -> pd.Series:
    hit = mask & ~pd.Series([i in recorded for i in range(len(v02))])
    for idx in v02.index[hit]:
        row = v02.loc[idx]
        excluded.append({
            "triplet_id": row["triplet_id"], "head": row["head"], "relation": row["relation"],
            "tail": row["tail"], "evidence_grade": row["evidence_grade"],
            "source": row["source"], "reason": reason,
        })
        recorded.add(idx)
    return hit

# 1) 所有本室实测来源（A/B/C 级）
m_inhouse = v02["source"].str.contains("本室", na=False)
m_inhouse |= v02["head"].str.contains("FORMULA:LWDH|DRUG:Metformin", na=False) & v02["tail"].str.contains("MIC:", na=False)
drop_mask(m_inhouse, "含本室 GK 大鼠 16S 实测数据，按用户要求不纳入数据集")

# 2) D 级投影（其菌名列表派生自本室筛选结果）
m_d = v02["evidence_grade"] == "D"
drop_mask(m_d, "D 级方剂→单体投影，菌名派生自本室实验候选清单，非独立公开证据")

# 3) 由本室候选菌名单派生的成分–菌条目（即使来源标注为数据库，也一并剔除）
INHOUSE_TAXA = ["Lactobacillus", "Allobaculum", "Ruminococcus_2", "Akkermansia",
                "Bacteroides", "Prevotellaceae_NK3B31"]
m_derived = v02["tail"].str.contains("|".join(INHOUSE_TAXA), na=False, regex=True) & \
            v02["evidence_grade"].isin(["B", "C"])
drop_mask(m_derived, "尾节点来自本室实验候选菌清单，为避免循环论证一并剔除")

all_drop = m_inhouse | m_d | m_derived
bench = v02.loc[~all_drop].copy()

# 证据等级审计：v0.3 不应再有 A 级本室数据，也不应有 D 级
assert not bench["source"].str.contains("本室", na=False).any(), "仍有本室来源残留"
assert not (bench["evidence_grade"] == "D").any(), "仍有 D 级投影残留"
assert not (bench["evidence_grade"].isin(["B", "C"]) &
            bench["tail"].str.contains("|".join(INHOUSE_TAXA), na=False, regex=True)).any(), "仍有本室派生 B/C 级条目残留"

# 数据卡：公开来源专用
cards = pd.read_csv(DATA / "tcm_dmi_bench_v02_datasheet.csv", dtype=str, keep_default_na=False)
cards = cards[~cards["source"].str.contains("本室", na=False)].copy()
cards = cards[cards["source"] != "Algavi & Borenstein Nat Commun 2023"]  # 方法学参考，非数据实体
cards["in_house_data_included"] = "False"
cards["role_in_benchmark"] = cards["role_in_benchmark"].replace(
    {"训练主集": "公开体外训练主集", "外部验证集": "不入库（仅报告层面盲法验证）"})
extra = pd.DataFrame([{
    "source": "版本说明",
    "scale": f"v0.3 共 {len(bench)} 条三元组；剔除 {len(excluded)} 条本室/派生记录",
    "evidence_grade": "-", "type": "审计说明",
    "role_in_benchmark": "in_house_data_included=False",
    "in_house_data_included": "False",
}])
cards = pd.concat([cards, extra], ignore_index=True)

# 划分：随机 / 留一药物 / 留一菌种（仅 Maier A 级公开体外数据）
maier = bench[(bench["evidence_grade"] == "A") & bench["head"].str.startswith("DRUG:")].copy()
rng = __import__("numpy").random.default_rng(20261125)
maier["split_random"] = rng.choice(["train", "valid", "test"], len(maier), p=[0.7, 0.1, 0.2])
drugs = maier["head"].unique()
microbes = maier["tail"].unique()
maier["split_leave_drug"] = __import__("numpy").where(maier["head"] == rng.choice(drugs), "test", "train")
maier["split_leave_microbe"] = __import__("numpy").where(maier["tail"] == rng.choice(microbes), "test", "train")
holdout_drugs = set(rng.choice(drugs, size=max(1, int(0.1 * len(drugs))), replace=False))
holdout_microbes = set(rng.choice(microbes, size=max(1, int(0.1 * len(microbes))), replace=False))
maier["split_leave_drug_10pct"] = __import__("numpy").where(maier["head"].isin(holdout_drugs), "test", "train")
maier["split_leave_microbe_10pct"] = __import__("numpy").where(maier["tail"].isin(holdout_microbes), "test", "train")

bench.to_csv(DATA / "tcm_dmi_bench_v03_triples.csv", index=False, encoding="utf-8-sig")
cards.to_csv(DATA / "tcm_dmi_bench_v03_datasheet.csv", index=False, encoding="utf-8-sig")
maier[["triplet_id", "split_random", "split_leave_drug", "split_leave_microbe",
       "split_leave_drug_10pct", "split_leave_microbe_10pct"]].to_csv(
    DATA / "tcm_dmi_bench_v03_splits.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(excluded).to_csv(DATA / "tcm_dmi_bench_v03_exclusion_log.csv", index=False, encoding="utf-8-sig")

print("v0.3 triples:", len(bench), "grades:", bench["evidence_grade"].value_counts().to_dict())
print("excluded:", len(excluded), "reasons:", pd.DataFrame(excluded)["reason"].value_counts().to_dict())
print("splits:", {c: maier[c].value_counts().to_dict() for c in
                  ["split_random", "split_leave_drug", "split_leave_microbe"]})
