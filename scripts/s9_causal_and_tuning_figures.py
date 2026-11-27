#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""因果模型理论/结构图（含核心公式）+ 调参折线图。"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 10

ROOT = Path(r"D:/project/菌药互作+六味地黄丸/分析结果")
RES = ROOT / "任务2_菌药互作模型设计/results"
OUT = ROOT / "任务3_干湿结合研究方案/figures_v2"
OUT.mkdir(parents=True, exist_ok=True)

BLUE = "#2E5C8A"; ORANGE = "#D97736"; GREEN = "#2E8B6B"; GRAY = "#6B7280"
LIGHT = "#EAF1F8"; LIGHT2 = "#FDF0E6"; LIGHT3 = "#E8F5EF"

# ============ 图A：因果模型理论与结构图（含核心公式）============
fig, ax = plt.subplots(figsize=(12, 8.2))
ax.set_xlim(0, 12); ax.set_ylim(0, 8.2); ax.axis("off")

ax.text(6, 7.85, "Causal-DMI：因果增强菌药互作模型——理论与结构", ha="center", va="center",
        fontsize=16, fontweight="bold", color=BLUE)
ax.text(6, 7.5, "核心思想：从体外抑制关联打分 → 净效应因果权重 → 融合排序（因果模块为本研究核心创新）",
        ha="center", fontsize=10.5, color=GRAY)

def box(x, y, w, h, title, body, fc, ec, fs=9.5):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                       linewidth=1.6, edgecolor=ec, facecolor=fc)
    ax.add_patch(p)
    ax.text(x+w/2, y+h-0.22, title, ha="center", va="center", fontsize=fs+0.8, fontweight="bold", color=ec)
    ax.text(x+w/2, y+h/2-0.18, body, ha="center", va="center", fontsize=fs-0.5, color="#333333", linespacing=1.45)

def arrow(x1,y1,x2,y2,color=GRAY):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2), arrowstyle="-|>", mutation_scale=15,
                                 linewidth=1.6, color=color, connectionstyle="arc3,rad=0"))

# 上排：数据输入
box(0.3, 6.1, 3.4, 1.0, "输入 X（混杂/特征）",
    "药物 92 维 RDKit 描述符\n微生物 148 维 KEGG 通路", LIGHT, BLUE)
box(4.3, 6.1, 3.4, 1.0, "处理 T",
    "药物暴露 / 菌群通路活性\n（二值或连续处理）", LIGHT2, ORANGE)
box(8.3, 6.1, 3.4, 1.0, "结局 Y",
    "体外生长抑制标签\n（Maier 2018，4836 阳性）", LIGHT3, GREEN)

# 中排：DML-AIPW 核心
box(0.3, 3.9, 5.5, 1.5, "① 倾向得分 e(X) 与结果模型 m(X)",
    "5 折 cross-fitting：每折用其余 4 折训练\nm1(X)=E[Y|T=1,X]，m0(X)=E[Y|T=0,X]\ne(X)=P(T=1|X)  （救效模型）", LIGHT, BLUE, 9.2)
box(6.2, 3.9, 5.5, 1.5, "② Neyman 正交 AIPW / DR得分",
    "psi = m1(X) − m0(X)\n   + T[Y−m1(X)]/e(X) − (1−T)[Y−m0(X)]/[1−e(X)]\nATE = E[ψ]；一阶偏差为零，对模型误设稳健", LIGHT2, ORANGE, 9.2)
arrow(2.0, 6.1, 3.0, 5.4, BLUE); arrow(6.0, 6.1, 6.8, 5.4, ORANGE); arrow(10.0, 6.1, 9.6, 5.4, GREEN)
arrow(5.8, 4.65, 6.2, 4.65, GRAY)

# 下排：CATE 与融合
box(0.3, 1.6, 5.5, 1.5, "③ DR-learner 估计 CATE τ(X)",
    "τ(X)=E[Y(1)−Y(0)|X]\n  = E[m1(X)−m0(X)\n   + T(Y−m1)/e − (1−T)(Y−m0)/(1−e) | X]", LIGHT, BLUE, 9.2)
box(6.2, 1.6, 5.5, 1.5, "④ 融合与可证伪输出",
    "按 |ATE| 温和缩放菌群特征 → Causal-RF\nScore_ij = σ(p_ij) · norm(|ATE_ij|) · Conf(edge)\n输出：相关菌清单 + 净效应权重 + 敏感性分析", LIGHT3, GREEN, 9.2)
arrow(4.0, 3.9, 4.0, 3.1, BLUE); arrow(9.0, 3.9, 9.0, 3.1, ORANGE)
arrow(5.8, 2.35, 6.2, 2.35, GRAY)

# 底部说明
ax.text(6, 1.05, "稳健性：E-value（未测混杂敏感性） + 负对照（阴性结局） + 跨划分 Top-K 稳定性",
        ha="center", fontsize=9.5, color=GRAY)
ax.text(6, 0.55, "实测：因果校准使随机 ROC 0.9807→0.9815，增益为千分位量级——价值在净效应权重与可追溯性，非抬高 AUC",
        ha="center", fontsize=9.5, color=ORANGE)
ax.text(6, 0.18, "注：本模块以公开数据训练，本室 24 例 GK 大鼠 16S 数据未参与拟合，仅作冻结后盲法检验。",
        ha="center", fontsize=8.8, color=GRAY)

plt.tight_layout()
p1 = OUT / "g07_causal_theory_framework.png"
fig.savefig(p1, dpi=200, bbox_inches="tight", facecolor="white")
plt.close(fig)
print("SAVED", p1)

# ============ 图B：调参折线图 ============
g = pd.read_csv(RES / "v5_tuning_grid.csv")
g["max_depth"] = g["max_depth"].astype(object).fillna("None")

fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
for ax, param, title in zip(axes, ["n_estimators", "max_depth", "min_samples_leaf"],
                            ["树的数量 n_estimators", "最大深度 max_depth", "叶结点最小样本 min_samples_leaf"]):
    agg = g.groupby(param).agg(roc=("cv_roc_mean","mean"), pr=("cv_pr_mean","mean")).reset_index()
    x = agg[param].astype(str)
    xs = np.arange(len(x))
    ax.plot(xs, agg.roc, "o-", color=BLUE, linewidth=2, markersize=7, label="CV ROC AUC")
    ax.plot(xs, agg.pr, "s--", color=ORANGE, linewidth=2, markersize=6, label="CV PR AUC")
    # 标注最优点
    bi = int(agg.roc.idxmax())
    ax.axvline(bi, color=GREEN, linestyle=":", linewidth=1.5, alpha=0.8)
    ax.annotate("最优", (bi, agg.roc.iloc[bi]), textcoords="offset points", xytext=(4,8), color=GREEN, fontsize=9)
    ax.set_xticks(xs); ax.set_xticklabels(x)
    ax.set_title(title, fontsize=11, color=BLUE, fontweight="bold")
    ax.set_ylim(0.895, 0.985)
    ax.grid(alpha=0.3, linestyle="--")
    ax.set_ylabel("CV 均值" if param=="n_estimators" else "")
    if param=="n_estimators": ax.legend(fontsize=8, loc="lower right")

fig.suptitle("超参数网格搜索：核心参数的训练内部 5 折 CV 性能（9 组）", fontsize=13, fontweight="bold", color=BLUE, y=1.02)
fig.text(0.5, -0.02, "最优配置：n_estimators=400，max_depth=None（不限制），min_samples_leaf=1，max_features=sqrt；CV ROC=0.9791 / PR=0.9126。独立测试增益为千分位量级。",
         ha="center", fontsize=9, color=GRAY)
plt.tight_layout()
p2 = OUT / "g08_tuning_curves.png"
fig.savefig(p2, dpi=200, bbox_inches="tight", facecolor="white")
plt.close(fig)
print("SAVED", p2)
