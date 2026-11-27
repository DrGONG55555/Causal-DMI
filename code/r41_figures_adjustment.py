"""模型调整方案图：根因（语义错配）、两种验证路径的结果对比。"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
BLUE, GREEN, AMBER, RED, GRAY = "#2C7FB8", "#2E8B57", "#E08A1E", "#CB4B45", "#6B7A8C"

val = pd.read_csv(RES / "v4_task1_validation.csv")
assoc = pd.read_csv(RES / "v4_association_ranking_validation.csv")
met = pd.read_csv(RES / "v4_direction_metrics.csv")
summ = json.loads((RES / "v4_validation_summary.json").read_text(encoding="utf-8"))

# ---- 图1：调整前后模型结构 + 验证结果 ----
fig = plt.figure(figsize=(14, 8.2), dpi=200)
gs = fig.add_gridspec(2, 2, height_ratios=[1.05, 1], hspace=0.35, wspace=0.28)
ax = fig.add_subplot(gs[0, :]); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
ax.set_title("模型调整：从「体外生长抑制」到「体内丰度方向」——为什么必须改任务定义",
             fontsize=13.5, fontweight="bold", pad=10)

def box(x, y, w, h, text, fc, ec, fs=8.8, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5,rounding_size=1.2",
                                facecolor=fc, edgecolor=ec, lw=1.4))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal", color="#1F2D3D")

def arrow(x1, y1, x2, y2, color, style="-|>", lw=1.7, ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                 mutation_scale=15, color=color, lw=lw, linestyle=ls))

box(1, 52, 29, 34, "调整前\n标签 = Maier 2018 体外生长抑制\n输出 = 抑制概率\n语义：体外、单菌、抑制\n→ 与任务1「体内丰度变化」不同语域",
    "#FBE9E7", RED, fs=8.8)
box(35, 52, 29, 34, "调整后\n标签 = MicrobeTCM 体内方向 up/down\n输出 = P(丰度上升)\n语义：体内、给药后、丰度变化\n→ 与任务1 log2FC 同语域",
    "#E2EFDA", GREEN, fs=8.8, bold=True)
box(69, 52, 30, 34, "盲测设计\nLWDH 方剂层 179 条全部剔除\n六味药材层外推预测 LWDH\n5 折交叉拟合 SVD 隐向量\n任务1 数据全程不参与训练",
    "#DDEBF7", BLUE, fs=8.8)
arrow(30, 69, 35, 69, AMBER)
arrow(64, 69, 69, 69, AMBER)

box(1, 8, 47, 30, "验证路径 A（方向一致）：8 显著菌属中 7 个可匹配，仅 3 个方向一致（43%）\nSpearman rho=-0.36 (p=0.43)；根因：公开文献方向与任务1本身冲突\n例：Akkermansia 公开 24 条全 up，任务1 为回调 down；Bacteroides 公开 up/down 各半",
    "#FBE9E7", RED, fs=8.5)
box(52, 8, 47, 30, "验证路径 B（关联排序）：8 显著菌属中 6 个可匹配，4 个进入 Top15\nLactobacillus #1、Bacteroides #4、Akkermansia #6、Allobaculum #13\n→ 「是否相关」可验证；「变化方向」不可验证（公开知识与实验分歧）",
    "#E2EFDA", GREEN, fs=8.5, bold=True)

# ---- 图2：关联排序命中 ----
ax2 = fig.add_subplot(gs[1, 0])
d = assoc.dropna(subset=["assoc_rank"]).sort_values("assoc_rank")
colors = [GREEN if r <= 15 else AMBER for r in d.assoc_rank]
y = np.arange(len(d))
ax2.barh(y, d.assoc_rank, color=colors, alpha=0.85)
ax2.set_yticks(y); ax2.set_yticklabels(d.genus, fontsize=8.5)
ax2.invert_yaxis()
ax2.axvline(15, color=GREEN, ls="--", lw=1.3)
ax2.text(15.5, 0.4, "Top15", color=GREEN, fontsize=8.5)
for i, r in enumerate(d.assoc_rank):
    ax2.text(r + 4, i, f"#{int(r)}", va="center", fontsize=8)
ax2.set_xlabel("在六味药材 414 个关联菌中的排名（越小越相关）", fontsize=9)
ax2.set_title("B  关联排序：任务1 显著菌在公开知识中的位置", fontsize=11, fontweight="bold")
ax2.grid(axis="x", alpha=0.25, ls="--")
ax2.set_xlim(0, 200)

# ---- 图3：方向一致 vs 实验 log2FC ----
ax3 = fig.add_subplot(gs[1, 1])
v = val.dropna(subset=["p_up"])
x = v.exp_log2fc
c = [GREEN if s == "一致" else RED for s in v.consistent]
ax3.scatter(x, v.p_up, s=90, c=c, alpha=0.85, edgecolors="white", zorder=3)
OFF = {"Lactobacillus": (-18, 5), "Allobaculum": (5, 4), "Akkermansia": (6, -14),
       "Bacteroides": (6, 5), "Ruminococcus_2": (-78, -14), "Ruminiclostridium_9": (6, 4)}
for _, r in v.iterrows():
    off = OFF.get(r.genus, (5, 5))
    ax3.annotate(r.genus[:16], (r.exp_log2fc, r.p_up), xytext=off,
                 textcoords="offset points", fontsize=7.5)
ax3.axhline(0.5, color=GRAY, ls="--", lw=1)
ax3.axvline(0, color=GRAY, ls="--", lw=1)
ax3.set_xlabel("任务1 实验 log2FC（>0 富集）", fontsize=9)
ax3.set_ylabel("调整后模型 P(丰度上升)", fontsize=9)
ax3.set_title("A  方向一致性：仅 3/7 一致", fontsize=11, fontweight="bold")
ax3.grid(alpha=0.25, ls="--")
for s in ["top", "right"]:
    ax3.spines[s].set_visible(False)

fig.savefig(FIG / "v4_fig01_adjustment.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---- 图4：三场景性能（交叉拟合后） ----
fig, ax = plt.subplots(figsize=(9.5, 4.6), dpi=200)
x = np.arange(3); w = 0.34
for i, (col, lab) in enumerate([("roc_auc", "ROC AUC"), ("pr_auc", "PR AUC")]):
    b = ax.bar(x + (i - 0.5) * w, met[col], w, label=lab, color=[BLUE, GREEN][i])
    for rect, vv in zip(b, met[col]):
        ax.text(rect.get_x() + rect.get_width()/2, vv + 0.004, f"{vv:.3f}", ha="center", fontsize=8.5)
ax.set_xticks(x); ax.set_xticklabels(met.scenario, fontsize=9)
ax.set_ylim(0.85, 1.02); ax.set_ylabel("AUC", fontsize=10)
ax.set_title("体内方向模型性能（5 折交叉拟合 SVD，去除标签泄漏）", fontsize=12, fontweight="bold")
ax.legend(fontsize=9); ax.grid(axis="y", alpha=0.25, ls="--")
for s in ["top", "right"]: ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "v4_fig02_direction_performance.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

print("figures saved:", [p.name for p in FIG.glob("v4_fig*.png")])
