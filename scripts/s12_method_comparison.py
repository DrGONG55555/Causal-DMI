#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2.4 方法比较：近3年代表性药物-微生物关联模型。
分两层：(A) 同任务同特征可比（Algavi 2023 原文 vs 本研究复现/因果增强）；
(B) 近3年代表性范式（GCNATMDA 2024 / VAE-GANMDA 2025 / DHCLHAM 2025），
任务为随机负样本的二元关联预测，与本研究体外生长抑制不同，明确标注不可直接比AUC。
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:/project/菌药互作+六味地黄丸/分析结果")
OUT = ROOT / "任务3_干湿结合研究方案/results_v2"
FIG = ROOT / "任务3_干湿结合研究方案/figures_v2"
OUT.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

# ===== A. 同任务可比：体外生长抑制 + RDKit92 + KEGG148 + 三场景 =====
# 原文数值来自 Algavi & Borenstein 2023 Nat Commun 14:3614 正文（PMC10276880）
# 本研究数值来自 reproduction_metrics_flat.csv（复现）与因果增强报告
comp_a = pd.DataFrame([
    dict(source="Algavi 2023 原文(RF)", scenario="新互作", roc=0.972, pr=0.907, comparable="同任务同特征"),
    dict(source="Algavi 2023 原文(RF)", scenario="留菌", roc=0.966, pr=0.880, comparable="同任务同特征"),
    dict(source="Algavi 2023 原文(RF)", scenario="留药", roc=0.913, pr=0.739, comparable="同任务同特征"),
    dict(source="本研究基础RF", scenario="新互作", roc=0.9807, pr=0.9213, comparable="同任务同特征"),
    dict(source="本研究基础RF", scenario="留菌", roc=0.9749, pr=0.8869, comparable="同任务同特征"),
    dict(source="本研究基础RF", scenario="留药", roc=0.9177, pr=0.7126, comparable="同任务同特征"),
    dict(source="本研究因果增强(Causal-DMI)", scenario="新互作", roc=0.9815, pr=0.9218, comparable="同任务同特征"),
    dict(source="本研究因果增强(Causal-DMI)", scenario="留菌", roc=0.9742, pr=0.8887, comparable="同任务同特征"),
    dict(source="本研究因果增强(Causal-DMI)", scenario="留药", roc=0.9141, pr=0.7110, comparable="同任务同特征"),
])
comp_a.to_csv(OUT / "s12_method_comparison_same_task.csv", index=False, encoding="utf-8-sig")
print("=== A 同任务可比 ===")
print(comp_a.to_string(index=False))

# ===== B. 近3年代表性范式 =====
# 数值均来自各自论文摘要/正文；任务标注为"二元关联（随机负样本）"，与本研究的体外抑制不同
comp_b = pd.DataFrame([
    dict(model="Algavi & Borenstein 2023", venue="Nat Commun 14:3614", task="体外生长抑制(实验标签)",
         data="1197药×40菌", protocol="三场景CV", roc="0.972 / 0.966 / 0.913", pr="0.907 / 0.880 / 0.739",
         comparable="是：同任务同特征", note="RF+RDKit92+KEGG148；本研究基础RF复现基线"),
    dict(model="GCNATMDA 2024", venue="Sci Rep 14:22327", task="二元关联(随机负样本)",
         data="MDAD/aBioFilm/DrugVirus", protocol="5折CV×5次", roc="0.9659 (MDAD)", pr="0.9301 (MDAD)",
         comparable="否：任务与负样本不同", note="GCN+GAT；论文未报告留药/留菌场景"),
    dict(model="VAE-GANMDA 2025", venue="Artif Intell Med 103198", task="二元关联(随机负样本)",
         data="公开MDA基准", protocol="未明确三场景", roc="0.9724", pr="0.9635",
         comparable="否：任务与负样本不同", note="VAE+GAN+k-means++负采样；AUC高部分源于随机负样本更易分"),
    dict(model="DHCLHAM 2025", venue="Front Microbiol 16:1657431", task="二元关联(随机负样本)",
         data="aBioFilm等", protocol="未明确三场景", roc="0.9861 (aBioFilm)", pr="0.9833 (aBioFilm)",
         comparable="否：任务与负样本不同", note="双超图对比学习；未报告体外抑制实验标签验证"),
    dict(model="本研究 Causal-DMI", venue="本稿", task="体外生长抑制(实验标签)",
         data="1182药×33菌(4836阳性)", protocol="三场景CV+因果", roc="0.9815 / 0.9742 / 0.9141", pr="0.9218 / 0.8887 / 0.7110",
         comparable="是：同任务同特征", note="额外提供AIPW净效应权重+DR-learner CATE+跨场景可追溯性"),
])
comp_b.to_csv(OUT / "s12_method_comparison_recent_models.csv", index=False, encoding="utf-8-sig")
print("\n=== B 近3年代表性模型 ===")
print(comp_b[["model","task","roc","comparable"]].to_string(index=False))

# ===== 图：同任务可比的性能对比（分组柱状）=====
fig, ax = plt.subplots(figsize=(10, 5.2))
scen = ["新互作", "留菌", "留药"]
x = range(3); w = 0.26
colors = {"Algavi 2023 原文(RF)": "#9CA3AF", "本研究基础RF": "#2E5C8A", "本研究因果增强(Causal-DMI)": "#D97736"}
for i, (src, grp) in enumerate(comp_a.groupby("source", sort=False)):
    vals = [grp[grp.scenario==s].roc.values[0] for s in scen]
    ax.bar([j + (i-1)*w for j in x], vals, w, label=src, color=colors.get(src, "#888"))
    for j, v in enumerate(vals):
        ax.text(j + (i-1)*w, v+0.002, f"{v:.3f}", ha="center", va="bottom", fontsize=7.5)
ax.set_xticks(list(x)); ax.set_xticklabels(scen)
ax.set_ylim(0.68, 1.0); ax.set_ylabel("ROC AUC")
ax.set_title("同任务可比：体外生长抑制预测（原文 / 本研究复现 / 因果增强）", fontsize=12, color="#2E5C8A", fontweight="bold")
ax.legend(fontsize=8.5, loc="lower right"); ax.grid(axis="y", alpha=0.3)
ax.text(0.5, -0.16, "注：仅 Algavi 2023 与本研究采用相同体外抑制实验标签和 RDKit92+KEGG148 特征；千分位量级差异不作显著性主张。",
        transform=ax.transAxes, ha="center", fontsize=8, color="#6B7280")
plt.tight_layout()
p = FIG / "g10_method_comparison.png"
fig.savefig(p, dpi=200, bbox_inches="tight", facecolor="white")
plt.close(fig)
print("SAVED", p)
