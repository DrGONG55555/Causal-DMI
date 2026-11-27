"""数据迭代模型报告图：迭代结构、性能对照、新特征重要性、两药预测。"""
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

comp = pd.read_csv(RES / "v2_iteration_metrics.csv")
summ = pd.read_csv(RES / "v2_iteration_summary.csv", index_col=[0, 1])
imp = pd.read_csv(RES / "v2_new_feature_importance.csv")
pm = pd.read_csv(RES / "v2_prediction_metformin.csv")
pl = pd.read_csv(RES / "v2_prediction_lwdh.csv")
summary = json = None

MODELS = ["迭代前模型", "迭代1_MicrobeTCM", "迭代2_加gutMGene"]
LABELS = ["迭代前", "迭代1\n+MicrobeTCM", "迭代2\n+gutMGene"]
COLORS = [BLUE, AMBER, GREEN]

# ---------- 图1：迭代结构 ----------
fig, ax = plt.subplots(figsize=(13, 4.6), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
ax.set_title("两轮数据迭代：公开数据库作为微生物侧先验特征接入", fontsize=13, fontweight="bold")

def box(x, y, w, h, text, fc, ec, fs=9.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.45,rounding_size=1.5",
                                facecolor=fc, edgecolor=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color="#1F2D3D")

def arrow(x1, x2, color):
    ax.add_patch(FancyArrowPatch((x1, 42), (x2, 42), arrowstyle="-|>", mutation_scale=16,
                                 color=color, lw=1.8))

box(2, 25, 24, 34, "迭代前模型\n92 药物描述符 + 148 菌群通路\nDML 因果加权 + RF", "#DDEBF7", BLUE)
arrow(26, 38, AMBER)
box(38, 25, 24, 34, "迭代 1\n+ MicrobeTCM 证据先验\n8 维微生物侧特征", "#FFF2D6", AMBER)
arrow(62, 74, GREEN)
box(74, 25, 24, 34, "迭代 2\n+ gutMGene 机制特征\n12 维菌-代谢物-基因特征", "#E2EFDA", GREEN)
box(2, 7, 96, 10, "监督标签始终为 Maier 2018 体外生长抑制；数据库关联不作标签；本室 GK 大鼠 16S 数据 0 条",
    "#F7F9FC", GRAY, fs=9.2)
fig.savefig(FIG / "v2_fig01_structure.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图2：性能对照 ----------
fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=200)
x = np.arange(3); w = 0.25
for ax, metric, title in zip(axes, ["roc_auc", "pr_auc"], ["ROC AUC", "PR AUC"]):
    for i, (m, c) in enumerate(zip(MODELS, COLORS)):
        vals = [summ.loc[(s, m), metric] for s in ["随机划分", "留一菌种", "留一药物"]]
        b = ax.bar(x + (i - 1) * w, vals, w, label=LABELS[i], color=c)
        for rect, v in zip(b, vals):
            ax.text(rect.get_x() + rect.get_width() / 2, v + 0.005, f"{v:.3f}",
                    ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(["随机划分", "留一菌种", "留一药物"], fontsize=9)
    ax.set_ylim(0.60, 1.02); ax.set_ylabel(title, fontsize=10)
    ax.set_title(title + "（同划分、同随机森林设定）", fontsize=11, fontweight="bold")
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    ax.legend(fontsize=8, loc="lower left")
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "v2_fig02_performance.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图3：新特征重要性 ----------
top = imp.head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=200)
cols = [AMBER if n.startswith("mt_") else GREEN for n in top["feature"]]
ax.barh(top["feature"], top["importance"], color=cols)
ax.set_xlabel("随机森林不纯度下降重要性", fontsize=9)
ax.set_title("迭代2模型中新增数据库特征的重要性 Top12", fontsize=11, fontweight="bold")
ax.tick_params(axis="y", labelsize=8.5)
ax.grid(axis="x", alpha=0.25, linestyle="--")
for s in ["top", "right"]:
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "v2_fig03_importance.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------- 图4/5：两药 Top10 候选菌对照 ----------
def short(s):
    p = str(s).split()
    return (p[0][0] + ". " + " ".join(p[1:]))[:24] if len(p) > 1 else str(s)[:24]

def drug_figure(df, name, path):
    before = df.nsmallest(10, "rank_迭代前模型")
    after = df.nsmallest(10, "rank_迭代2_加gutMGene")
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=200)
    for ax, sub, col, title in [(axes[0], before, BLUE, "迭代前模型 Top10"),
                                (axes[1], after, GREEN, "迭代2模型 Top10")]:
        ypos = np.arange(len(sub))[::-1]
        vals = sub["prob_迭代前模型"].values if ax is axes[0] else sub["prob_迭代2_加gutMGene"].values
        ax.barh(ypos, vals, color=col)
        ax.set_yticks(ypos); ax.set_yticklabels([short(s) for s in sub["strain"]], fontsize=8.5)
        ax.set_xlim(0, 1); ax.set_xlabel("生长抑制概率", fontsize=9)
        ax.set_title(title, fontsize=11, fontweight="bold")
        for yp, v in zip(ypos, vals):
            ax.text(v + 0.01, yp, f"{v:.3f}", va="center", fontsize=8)
        ax.grid(axis="x", alpha=0.25, linestyle="--")
        for s in ["top", "right"]:
            ax.spines[s].set_visible(False)
    fig.suptitle(name + "：数据迭代前后候选菌排序对照", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)

drug_figure(pm, "二甲双胍", FIG / "v2_fig04_metformin.png")
drug_figure(pl, "六味地黄丸", FIG / "v2_fig05_lwdh.png")

# ---------- 图6：排序变化散点 ----------
fig, axes = plt.subplots(1, 2, figsize=(12, 5.2), dpi=200)
for ax, df, name in zip(axes, [pm, pl], ["二甲双胍", "六味地黄丸"]):
    a = df["rank_迭代前模型"].values
    b = df["rank_迭代2_加gutMGene"].values
    ax.scatter(a, b, s=42, color=TEAL, alpha=0.8)
    ax.plot([0, 36], [0, 36], "--", color=GRAY, lw=1)
    for _, r in df.iterrows():
        if abs(r["rank_迭代2_加gutMGene"] - r["rank_迭代前模型"]) >= 5:
            ax.annotate(short(r["strain"]), (r["rank_迭代前模型"], r["rank_迭代2_加gutMGene"]),
                        fontsize=7)
    ax.set_xlabel("迭代前排名", fontsize=9); ax.set_ylabel("迭代2排名", fontsize=9)
    ax.set_title(name + "：排名变化（对角线为无变化）", fontsize=10.5, fontweight="bold")
    ax.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(FIG / "v2_fig06_rankchange.png", bbox_inches="tight", facecolor="white")
plt.close(fig)
print("saved", sorted(p.name for p in FIG.glob("v2_fig*.png")))
