"""基准集 v1.1：把 MicrobeTCM 全量公开导出纳入 B 级证据层。

监督主集仍为 Maier 2018 体外筛选；MicrobeTCM 关联只作数据库先验，不作监督标签。
本脚本不读取本室 GK 大鼠 16S 数据，也不按本室候选菌名单做筛选。
"""
import pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OLD = DATA / "bench_v1"
OUT = DATA / "bench_v11"
CLEAN = DATA / "external_db" / "microbetcm_clean"
OUT.mkdir(parents=True, exist_ok=True)

bench = pd.read_csv(OLD / "dmi_bench_v1_triples.csv", dtype=str, keep_default_na=False)
cards = pd.read_csv(OLD / "dmi_bench_v1_datasheet.csv", dtype=str, keep_default_na=False)
pairs = pd.read_csv(CLEAN / "microbetcm_drug_microbe_pairs.csv", dtype=str, keep_default_na=False)
pairs["n_validated"] = pairs["n_validated"].astype(int)
pairs["n_forecast"] = pairs["n_forecast"].astype(int)

# 只纳入有公开实验/文献证据的 pair；forecast-only 不进证据层
pv = pairs[pairs["n_validated"] > 0].copy()
prefix = {"formula": "FORMULA", "herb": "HERB", "ingredient": "ING"}
relmap = {"up": "enriches", "down": "depletes", "unknown": "associated_with"}

add = pd.DataFrame({
    "head": [f"{prefix[t]}:{n}" for t, n in zip(pv["drug_type"], pv["drug_name"])],
    "relation": [relmap.get(d, "associated_with") for d in pv["abundance_direction"]],
    "tail": ["MIC:" + str(m).replace(" ", "_") for m in pv["microbe_name"]],
    "direction": "database_evidence",
    "evidence_grade": "B",
    "value": "", "p_value": "",
    "source": "MicrobeTCM validated static JSON (public)",
    "disease": "", "label": 1,
    "note": ["taxon_rank=%s;n_validated=%d;n_forecast=%d;pmid_in_full_table" %
             (r, nv, nf) for r, nv, nf in zip(pv["taxon_rank"], pv["n_validated"], pv["n_forecast"])],
})
add.insert(0, "triplet_id", [f"V11_M{i:06d}" for i in range(len(add))])
bench = pd.concat([bench, add], ignore_index=True)
bench["triplet_id"] = [f"V11_{i:07d}" for i in range(len(bench))]
bench.to_csv(OUT / "dmi_bench_v11_triples.csv", index=False, encoding="utf-8-sig")

# 数据卡：更新 MicrobeTCM 行，保留其他数据库的真实获取限制
mt_mask = cards["source"].str.contains("MicrobeTCM", na=False)
cards.loc[mt_mask, "scale"] = ("官方 171 病/725 菌/1468 方/1032 药材/15780 成分；"
                               "本次静态 JSON 全量导出：56887 验证行 + 56121 预测行")
cards.loc[mt_mask, "access_note"] = ("已通过 browse 页前端静态 JSON 全量获取；"
                                     "调试接口 /api/index/download 仍为 404，改用 static/AllData.json 等")
cards.loc[mt_mask, "role_in_benchmark"] = ("B 级药物-微生物关联先验；不作监督标签；"
                                           "本室数据 0 条")
mtcard = pd.DataFrame([[
    "MicrobeTCM parsed clean tables",
    "drug 2786 / microbe 825 / association 1141509 / unique pair 379753",
    "B", "公开数据库解析", "药物、微生物、关联三张规范表",
    "是", "data/external_db/microbetcm_clean/；含 validated 与 forecast 分层",
]], columns=cards.columns)
cards = pd.concat([cards, mtcard], ignore_index=True)
cards.to_csv(OUT / "dmi_bench_v11_datasheet.csv", index=False, encoding="utf-8-sig")
(OUT / "dmi_bench_v11_splits.csv").write_text(
    (OLD / "dmi_bench_v1_splits.csv").read_text(encoding="utf-8-sig"), encoding="utf-8-sig")

summary = pd.DataFrame([
    ["old bench v1 rows", len(pd.read_csv(OLD / "dmi_bench_v1_triples.csv", dtype=str))],
    ["MicrobeTCM validated pairs added", len(add)],
    ["forecast-only pairs excluded", int((pairs["n_validated"] == 0).sum())],
    ["bench v11 rows", len(bench)],
    ["bench v11 B rows", int((bench["evidence_grade"] == "B").sum())],
    ["in-house source rows", int(bench["source"].str.contains("本室", na=False).sum())],
], columns=["item", "value"])
summary.to_csv(OUT / "microbetcm_integration_summary.csv", index=False, encoding="utf-8-sig")

assert not bench["source"].str.contains("本室", na=False).any()
print("bench v11", len(bench), "B", (bench.evidence_grade == "B").sum(),
      "added MicrobeTCM", len(add), "forecast-only excluded", (pairs["n_validated"] == 0).sum())
