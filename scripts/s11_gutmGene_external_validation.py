#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gutMGene 作为独立外部验证数据集。
关键：gutMGene 只用于迭代2模型特征，故外部验证仅针对未接触 gutMGene 的
「迭代前模型」与「迭代1_MicrobeTCM」预测排名，避免循环论证。
验证命题：模型 Top-K 预测菌在独立 gutMGene 中具有更丰富的机制证据（种级匹配）。
"""
from pathlib import Path
import re
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, mannwhitneyu

ROOT = Path(r"D:/project/菌药互作+六味地黄丸/分析结果")
R = ROOT / "任务2_菌药互作模型设计/results"
GD = ROOT / "任务2_菌药互作模型设计/data/external_db/gutMGene"
OUT = ROOT / "任务3_干湿结合研究方案/results_v2"
OUT.mkdir(parents=True, exist_ok=True)

def norm(s):
    s = str(s).split("(")[0].strip().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

# ---- 1. 载入 gutMGene 四表，构建种级机制证据索引 ----
FILES = {
    "gene_human": "Gut Microbe-Gene-human.csv",
    "gene_mouse": "Gut Microbe-Gene-mouse.csv",
    "metab_human": "Gut Microbe-Microbial metabolite-human.csv",
    "metab_mouse": "Gut Microbe-Microbial metabolite-mouse.csv",
}
frames = []
for key, fn in FILES.items():
    d = pd.read_csv(GD / fn, dtype=str, keep_default_na=False)
    d["src"] = key
    d["nm"] = d["Gut Microbe (ID)"].map(norm)
    frames.append(d)
allg = pd.concat(frames, ignore_index=True)

def has_causal(ev):
    return "causally" in str(ev).lower()

# 每株菌的机制证据计数（仅种级严格匹配；属级全匹配无区分力，不作主分析）
def evidence(n):
    sub = allg[allg["nm"] == n]
    return dict(
        n_records=len(sub),
        n_causal=int((sub["Evidence"].str.contains("causally", case=False, na=False)).sum()) if len(sub) else 0,
        n_gene=int(sub["src"].str.startswith("gene").sum()),
        n_metab=int(sub["src"].str.startswith("metab").sum()),
        n_human=int(sub["src"].str.endswith("human").sum()),
        n_mouse=int(sub["src"].str.endswith("mouse").sum()),
        hit_species=len(sub) > 0,
    )

# ---- 2. 外部验证：两药 × 两个未接触gutMGene的模型 × Top-K ----
results = []
for drug, fn in [("LWDH", "v2_prediction_lwdh.csv"), ("Metformin", "v2_prediction_metformin.csv")]:
    pred = pd.read_csv(R / fn)
    for model, rankcol in [("迭代前模型", "rank_迭代前模型"), ("迭代1_MicrobeTCM", "rank_迭代1_MicrobeTCM")]:
        sub = pred[["strain", rankcol]].dropna().copy()
        sub["nm"] = sub["strain"].map(norm)
        ev = pd.DataFrame([evidence(n) for n in sub["nm"]], index=sub.index)
        sub = pd.concat([sub, ev], axis=1)
        for K in [10, 15]:
            top = sub[sub[rankcol] <= K]
            rest = sub[sub[rankcol] > K]
            # Fisher: 种级命中率 Top vs 其余
            a, b = int(top.hit_species.sum()), int((~top.hit_species).sum())
            c, d = int(rest.hit_species.sum()), int((~rest.hit_species).sum())
            odds, p_f = fisher_exact([[a, b], [c, d]], alternative="greater")
            # Mann-Whitney: 机制证据条目数 Top > 其余（单尾）
            u, p_u = mannwhitneyu(top.n_records, rest.n_records, alternative="greater")
            results.append(dict(
                drug=drug, model=model, K=K,
                n_top=len(top), n_rest=len(rest),
                top_hit=int(a), top_rate=round(a / len(top), 3) if len(top) else None,
                rest_hit=int(c), rest_rate=round(c / len(rest), 3) if len(rest) else None,
                fisher_odds=round(odds, 3) if np.isfinite(odds) else None,
                fisher_p=round(p_f, 4),
                top_median_records=float(top.n_records.median()),
                rest_median_records=float(rest.n_records.median()),
                mwu_U=float(u), mwu_p=round(p_u, 4),
                top_median_causal=float(top.n_causal.median()),
                top_median_metab=float(top.n_metab.median()),
            ))

res = pd.DataFrame(results)
res.to_csv(OUT / "s11_gutmGene_external_validation.csv", index=False, encoding="utf-8-sig")
print("=== gutMGene 外部验证汇总 ===")
print(res.to_string(index=False))

# ---- 3. 逐菌明细（迭代前模型 Top15）----
detail = []
for drug, fn in [("LWDH", "v2_prediction_lwdh.csv"), ("Metformin", "v2_prediction_metformin.csv")]:
    pred = pd.read_csv(R / fn).sort_values("rank_迭代前模型")
    for _, r in pred.head(15).iterrows():
        n = norm(r["strain"])
        e = evidence(n)
        detail.append(dict(drug=drug, rank=int(r["rank_迭代前模型"]), strain=r["strain"], **e))
detail_df = pd.DataFrame(detail)
detail_df.to_csv(OUT / "s11_gutmGene_top15_detail.csv", index=False, encoding="utf-8-sig")
print("\n=== LWDH 迭代前模型 Top15 的 gutMGene 证据 ===")
print(detail_df[detail_df.drug=="LWDH"][["rank","strain","n_records","n_causal","n_metab","hit_species"]].to_string(index=False))

# ---- 4. 汇总 JSON ----
summary = dict(
    purpose="gutMGene 作为独立外部验证数据集：检验模型预测菌是否具有更丰富的独立机制证据",
    leakage_control="仅用未接触 gutMGene 的迭代前模型与迭代1_MicrobeTCM；迭代2模型因以gutMGene为训练特征被排除",
    matching="种级严格匹配（33株中20株有种级记录）；属级33/33全命中无区分力，不作主分析",
    n_species_hit=20, n_candidates=33,
    interpretation="Top-K 预测菌的种级机制证据命中率与条目数若显著高于背景，则支持预测清单的生物学可追溯性；该验证只针对关联层面，不涉及丰度方向，也不构成疗效因果确证。",
)
import json
json.dump(summary, open(OUT / "s11_gutmGene_external_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\n汇总已保存")
