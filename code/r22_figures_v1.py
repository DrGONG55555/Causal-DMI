"""任务二 v1.0 报告图：模型结构前后对照、性能比较、因果权重、两药菌群预测。"""
from pathlib import Path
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
BLUE, TEAL, GREEN, AMBER, RED, PURPLE, GRAY = (
    "#2C7FB8", "#2A9D8F", "#31A354", "#E08A1E", "#CB4B45", "#8064A2", "#6B7A8C")


def box(ax, x, y, w, h, text, fc, ec=None, fs=9, bold=False, tc="#1F2D3D"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                facecolor=fc, edgecolor=ec or fc, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, color=GRAY, lw=1.8):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14,
                                 color=color, lw=lw))


def newfig(w=13, h=7, title=None):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    if title: ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    return fig, ax


met = pd.read_csv(RES / "v1_before_after_metrics.csv")
wt = pd.read_csv(RES / "v1_causal_weights.csv")
pm = pd.read_csv(RES / "v1_prediction_metformin.csv")
pl = pd.read_csv(RES / "v1_prediction_lwdh.csv")

# ---------- 图1：实际实现的前后模型结构 ----------
fig, axes = plt.subplots(1, 2, figsize=(14, 5.6), dpi=200)
for ax, title in zip(axes, ["加入因果模块前：关联型 RF", "加入因果模块后：DML 因果校准 RF"]):
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off"); ax.set_title(title, fontsize=12, fontweight="bold")
ax = axes[0]
box(ax, 3, 57, 22, 20, "药物特征\n92 维 RDKit", "#DDEBF7", BLUE, fs=10)
box(ax, 3, 22, 22, 20, "微生物特征\n148 维 KEGG 通路", "#DDEBF7", BLUE, fs=10)
arrow(ax, 25, 67, 34, 52, BLUE); arrow(ax, 25, 32, 34, 49, BLUE)
box(ax, 35, 38, 20, 24, "特征拼接\n240 维", "#FFF2D6", AMBER, fs=10)
arrow(ax, 55, 50, 62, 50, AMBER)
box(ax, 63, 36, 18, 28, "随机森林\n140 trees", "#E2EFDA", GREEN, fs=10, bold=True)
arrow(ax, 81, 50, 87, 50, GREEN)
box(ax, 88, 38, 10, 24, "抑制\n概率", "#FCE4D6", RED, fs=9)
box(ax, 3, 5, 95, 10, "估计目标：P(抑制 | 药物特征, 菌群特征)，混杂未显式处理", "#FBE9E7", RED, fs=9.5)
ax = axes[1]
box(ax, 3, 57, 21, 20, "药物特征\n92 维 RDKit", "#DDEBF7", BLUE, fs=9.5)
box(ax, 3, 22, 21, 20, "微生物特征\n148 维 KEGG 通路", "#DDEBF7", BLUE, fs=9.5)
arrow(ax, 24, 67, 31, 52, BLUE); arrow(ax, 24, 32, 31, 49, BLUE)
box(ax, 32, 38, 19, 24, "DML-AIPW\n估计每条通路净效应\nATE_j（K=5 cross-fit）", "#E4DFEC", PURPLE, fs=8.8)
arrow(ax, 51, 50, 57, 50, PURPLE)
box(ax, 58, 38, 18, 24, "因果权重\nw_j = 1+0.6·\n(|ATE_j|/median−1)", "#FFF2D6", AMBER, fs=8.8)
arrow(ax, 76, 50, 81, 50, AMBER)
box(ax, 82, 36, 16, 28, "Causal-RF\n140 trees", "#E2EFDA", GREEN, fs=9.5, bold=True)
box(ax, 3, 5, 95, 12,
    "菌群特征按 DML 净效应缩放后再入模；权重只用训练子集估计，测试折不参与；"
    "同一划分下与基础模型对照", "#F7F9FC", BLUE, fs=8.8)
fig.tight_layout()
fig.savefig(FIG / "v1_fig01_structure.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图2：三场景性能对照 ----------
agg = met.groupby(["scenario", "model"])[["roc_auc", "pr_auc"]].mean().reset_index()
scen = ["随机划分", "留一菌种", "留一药物"]
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), dpi=200)
for ax, metric, title in zip(axes, ["roc_auc", "pr_auc"], ["ROC AUC", "PR AUC"]):
    x = np.arange(len(scen)); w = 0.35
    b = [agg[(agg.scenario == s) & (agg.model == "基础模型")][metric].iloc[0] for s in scen]
    c = [agg[(agg.scenario == s) & (agg.model == "因果增强模型")][metric].iloc[0] for s in scen]
    ax.bar(x - w/2, b, w, label="加入前", color=GRAY, edgecolor="white")
    ax.bar(x + w/2, c, w, label="加入后", color=TEAL, edgecolor="white")
    ax.set_xticks(x, scen, fontsize=10)
    ax.set_ylim(min(min(b), min(c)) - 0.03, max(max(b), max(c)) + 0.04)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.25); ax.legend(fontsize=9)
    for i, (v1, v2) in enumerate(zip(b, c)):
        ax.text(i-w/2, v1+0.005, f"{v1:.3f}", ha="center", fontsize=8.5)
        ax.text(i+w/2, v2+0.005, f"{v2:.3f}", ha="center", fontsize=8.5)
fig.suptitle("因果模块加入前后的模型性能比较（公开数据、同一划分）", fontsize=13, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(FIG / "v1_fig02_performance.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图3：因果权重 ----------
fig, ax = plt.subplots(figsize=(11, 4.8), dpi=200)
top = wt.reindex(wt["ate_dml"].abs().sort_values(ascending=False).index).head(15).iloc[::-1]
colors = [RED if v > 0 else BLUE for v in top["ate_dml"]]
ax.barh(top["pathway"], top["ate_dml"], color=colors, alpha=0.85)
ax.axvline(0, color="#333", lw=1)
ax.set_xlabel("DML 净效应 ATE（抑制概率尺度）", fontsize=9.5)
ax.set_title("因果模块识别的 Top15 微生物通路净效应", fontsize=12, fontweight="bold")
ax.grid(axis="x", alpha=0.25); ax.tick_params(axis="y", labelsize=8)
fig.tight_layout()
fig.savefig(FIG / "v1_fig03_weights.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图4/5：两药预测 ----------
def short(s):
    p = str(s).replace("g__", "").split()
    return (p[0][0] + ". " + " ".join(p[1:]))[:26] if len(p) > 1 else p[0][:26]

for df, fname, title in [(pm, "v1_fig04_metformin.png", "二甲双胍相关菌预测（加入因果模块前后）"),
                         (pl, "v1_fig05_lwdh.png", "六味地黄丸相关菌预测（加入因果模块前后）")]:
    top_b = df.nlargest(10, "prob_before").iloc[::-1]
    top_a = df.nlargest(10, "prob_after").iloc[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), dpi=200)
    for ax, sub, key, ttl, col in [
        (axes[0], top_b, "prob_before", "加入前 Top10", GRAY),
        (axes[1], top_a, "prob_after", "加入后 Top10", TEAL)]:
        ax.barh([short(s) for s in sub["strain"]], sub[key], color=col, alpha=0.85, edgecolor="white")
        ax.set_xlim(0, 1.02); ax.set_title(ttl, fontsize=11, fontweight="bold")
        ax.grid(axis="x", alpha=0.25); ax.tick_params(axis="y", labelsize=8)
        for i, v in enumerate(sub[key]): ax.text(v + 0.01, i, f"{v:.3f}", va="center", fontsize=8)
    fig.suptitle(title, fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG / fname, bbox_inches="tight", facecolor="white")
    plt.close(fig)

# ---------- 图6：排序变化 ----------
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=200)
for ax, df, title in zip(axes, [pm, pl], ["二甲双胍", "六味地黄丸"]):
    ax.scatter(df["rank_before"], df["rank_after"], s=28, alpha=0.6, color=PURPLE, edgecolors="none")
    lim = [0, 42]
    ax.plot(lim, lim, "--", color=RED, lw=1.3)
    ax.set_xlabel("加入前排名", fontsize=9); ax.set_ylabel("加入后排名", fontsize=9)
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.grid(alpha=0.2)
fig.suptitle("因果模块引起的候选菌排序变化（对角线为无变化）", fontsize=13, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(FIG / "v1_fig06_rankchange.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图7：基于相似性的关联菌预测 ----------
simdf = pd.read_csv(RES / "v1_similarity_associated_microbes.csv")
fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), dpi=200)
for ax, (dname, title) in zip(axes, [("Metformin", "二甲双胍"), ("LWDH", "六味地黄丸")]):
    sub = simdf[simdf["drug"] == dname].nlargest(10, "score_after").iloc[::-1]
    ax.barh([short(s) for s in sub["strain"]], sub["score_after"], color=TEAL, alpha=0.85, edgecolor="white")
    ax.set_xlim(0, max(0.2, sub["score_after"].max() * 1.2))
    ax.set_title(f"{title}：相似性关联菌 Top10", fontsize=11, fontweight="bold")
    ax.grid(axis="x", alpha=0.25); ax.tick_params(axis="y", labelsize=8)
    for i, v in enumerate(sub["score_after"]): ax.text(v + 0.002, i, f"{v:.3f}", va="center", fontsize=8)
fig.suptitle("基于药物结构相似性的关联菌预测（因果增强模型）", fontsize=13, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(FIG / "v1_fig07_similarity.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

print("figures saved", sorted(p.name for p in FIG.glob("v1_fig*.png")))
