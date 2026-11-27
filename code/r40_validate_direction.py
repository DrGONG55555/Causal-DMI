"""用任务1实验数据对语义对齐模型做预注册盲法验证。
预注册标准：
  主指标 = 8 个显著菌属（候选集 q<0.05）的方向一致率；
  方向一致定义 = 模型 P(up)>=0.5 且实验 log2FC>0，或 P(up)<0.5 且 log2FC<0；
  次要指标 = Spearman(P(up), log2FC)、Top-K 命中、AUC。
仅读取模型冻结后的预测，不调参、不回写。
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, binomtest

ROOT = Path(__file__).resolve().parents[1]
STAT = ROOT.parent / "任务1_菌群筛选" / "analysis_outputs"
RES = ROOT / "results"

cand = pd.read_csv(STAT / "paper_candidates_fdr18.csv")
cand["genus"] = cand["Taxon"].str.replace("g__", "", regex=False).str.strip("'")
sig = cand[cand.q_18_p_lwdh < 0.05].copy()

pred = pd.read_csv(RES / "v4_lwdh_direction_prediction.csv")
pred["name"] = pred["microbe_name"].astype(str).str.strip()

# 属名匹配映射：任务1 Taxon -> MicrobeTCM 名称（候选列表，按优先级）
MAP = {
    "Lactobacillus": ["Lactobacillus"],
    "Allobaculum": ["Allobaculum"],
    "Ruminococcus_2": ["Ruminococcus 2", "Ruminococcus2"],
    "Akkermansia": ["Akkermansia"],
    "Bacteroides": ["Bacteroides"],
    "Ruminiclostridium_9": ["RuminiClostridium 9", "Ruminiclostridium 9"],
    "Prevotellaceae_NK3B31_group": ["Prevotellaceae_NK3B31", "Prevotellaceae_NK3B31 group"],
    "Quinella": ["Quinella"],
}

def lookup(name):
    for cand_name in MAP.get(name, []):
        hit = pred[pred["name"].str.lower() == cand_name.lower()]
        if len(hit):
            return hit.iloc[0], cand_name
    return None, None

rows = []
for _, r in sig.iterrows():
    g = r["genus"]
    hit, used = lookup(g)
    exp_dir = "up" if r.log2FC_LWDH_Mod > 0 else "down"
    if hit is None:
        rows.append({"genus": g, "exp_log2fc": r.log2FC_LWDH_Mod, "exp_q": r.q_18_p_lwdh,
                     "exp_dir": exp_dir, "model_name": "无匹配", "p_up": np.nan,
                     "model_dir": "NA", "consistent": "不可检验", "pct_rank": np.nan})
        continue
    p_up = float(hit.p_up)
    model_dir = "up" if p_up >= 0.5 else "down"
    consistent = "一致" if model_dir == exp_dir else "不一致"
    pct = float((pred.p_up <= p_up).mean())
    rows.append({"genus": g, "exp_log2fc": r.log2FC_LWDH_Mod, "exp_q": r.q_18_p_lwdh,
                 "exp_dir": exp_dir, "model_name": used, "p_up": p_up,
                 "model_dir": model_dir, "consistent": consistent, "pct_rank": pct})

val = pd.DataFrame(rows)
val.to_csv(RES / "v4_task1_validation.csv", index=False, encoding="utf-8-sig")
print("=== 8 significant genera ===")
print(val.to_string(index=False))

testable = val[val["consistent"].isin(["一致", "不一致"])]
n_con = int((testable.consistent == "一致").sum())
n_tot = len(testable)
rho, pv = spearmanr(testable.p_up, testable.exp_log2fc)
binom = binomtest(n_con, n_tot, 0.5, alternative="greater").pvalue if n_tot else np.nan
print(f"\nconsistent {n_con}/{n_tot} ({n_con/n_tot:.0%}); Spearman rho={rho:.3f} p={pv:.3f}; binom p={binom:.3f}")

# 用全部可匹配属（含非显著）做扩展验证
allgen = pd.read_csv(STAT / "genus_LWDH_vs_Mod.csv")
allgen["genus"] = allgen["Taxon"].str.replace("g__", "", regex=False).str.strip("'")
extra = []
for _, r in allgen.iterrows():
    g = r["genus"]
    hit, used = lookup(g)
    if hit is None:
        continue
    extra.append({"genus": g, "exp_log2fc": r.log2FC, "exp_p": r.pvalue,
                  "p_up": float(hit.p_up), "exp_dir": "up" if r.log2FC > 0 else "down",
                  "model_dir": "up" if hit.p_up >= 0.5 else "down"})
ex = pd.DataFrame(extra)
ex["consistent"] = np.where(ex.exp_dir == ex.model_dir, 1, 0)
rho_all, pv_all = spearmanr(ex.p_up, ex.exp_log2fc)
print(f"\nextended matched genera: {len(ex)}; direction consistent {ex.consistent.mean():.1%}; "
      f"Spearman rho={rho_all:.3f} p={pv_all:.4g}")
ex.to_csv(RES / "v4_task1_validation_extended.csv", index=False, encoding="utf-8-sig")

summary = {
    "n_significant": int(len(val)), "n_testable": int(n_tot), "n_consistent": n_con,
    "consistency_rate": float(n_con / n_tot) if n_tot else None,
    "spearman_rho_sig": float(rho), "spearman_p_sig": float(pv),
    "binom_p": float(binom) if n_tot else None,
    "n_extended": int(len(ex)),
    "extended_consistency": float(ex.consistent.mean()),
    "spearman_rho_extended": float(rho_all), "spearman_p_extended": float(pv_all),
}
(RES / "v4_validation_summary.json").write_text(
    json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=1, ensure_ascii=False))
