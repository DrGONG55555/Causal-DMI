"""因果增强版报告图：因果加入前/后模型结构图、DAG、合成基准、数据集 v0.3 流程。"""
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

BLUE, TEAL, GREEN, AMBER, RED, PURPLE, GRAY = (
    "#2C7FB8", "#2A9D8F", "#31A354", "#E08A1E", "#CB4B45", "#8064A2", "#6B7A8C")
LIGHT = "#EEF3F8"


def box(ax, x, y, w, h, text, fc, ec=None, tc="#1F2D3D", fs=9, bold=False, lw=1.2, z=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                facecolor=fc, edgecolor=ec or fc, lw=lw, zorder=z))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold" if bold else "normal", zorder=z + 1, linespacing=1.4)


def arrow(ax, x1, y1, x2, y2, color=GRAY, lw=1.7, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=14,
                                 color=color, lw=lw, linestyle=ls, zorder=2))


def newfig(w=13, h=7.4, title=None):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    if title:
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12, color="#1F2D3D")
    return fig, ax


# ================= 图1：因果加入前 =================
fig, ax = newfig(title="因果加入前：关联型菌药互作模型（基础 RF 模型）")
box(ax, 3, 39, 19, 24, "药物侧输入\n92 维 RDKit 描述符\n（结构/理化性质）", "#DDEBF7", BLUE, fs=10)
box(ax, 3, 10, 19, 24, "微生物侧输入\n148 维 KEGG 通路特征\n（基因组功能潜力）", "#DDEBF7", BLUE, fs=10)
arrow(ax, 22, 51, 30, 42, BLUE)
arrow(ax, 22, 22, 30, 40, BLUE)
box(ax, 31, 31, 16, 20, "特征拼接\nX = [x_drug, x_microbe]", "#FFF2D6", AMBER, fs=10)
arrow(ax, 47, 41, 54, 41, AMBER)
box(ax, 55, 29, 17, 24, "随机森林\n（120 trees）\n学习 P(Y | X)", "#E2EFDA", GREEN, fs=10, bold=True)
arrow(ax, 72, 41, 79, 41, GREEN)
box(ax, 80, 29, 17, 24, "抑制概率 ŷ\n→ 候选菌关联排序", "#FCE4D6", RED, fs=10, bold=True)
box(ax, 3, 78, 94, 12,
    "训练数据：公开体外筛选（Maier 2018）；本室 GK 大鼠 16S 数据不进入任何训练/调参",
    LIGHT, GRAY, fs=9.5)
box(ax, 3, 2, 94, 5,
    "局限：输出为 P(Y|X) 关联；混杂未显式阻断；不能回答 do(T) 干预问题，CATE 不可识别",
    "#FBE9E7", RED, fs=9, tc="#7B2F27")
fig.savefig(FIG / "fig_v03_01_before_model.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ================= 图2：因果加入后 =================
fig, ax = newfig(w=14.2, h=9.2, title="因果加入后：Causal-DMI v2 因果增强菌药互作模型")
# 层 0：数据
box(ax, 2, 83, 22, 11, "① 公开数据层\nMaier 2018 体外筛选（A）\n公共数据库 B/C 级证据", "#DDEBF7", BLUE, fs=9)
box(ax, 26, 83, 22, 11, "② 因果假设层\nDAG → backdoor 调整集 W\n疾病/饮食/基线菌/合并用药", "#E4DFEC", PURPLE, fs=9)
box(ax, 50, 83, 22, 11, "③ 预处理层\nCLR 转换 / ComBat 批次校正\n零值与稀有菌处理", "#E2EFDA", GREEN, fs=9)
box(ax, 74, 83, 24, 11, "④ 基础预测层\n保留 RF → ŷ\n并输出 OOF 残差", "#FFF2D6", AMBER, fs=9)
for x1, x2 in [(24, 26), (48, 50), (72, 74)]:
    arrow(ax, x1, 88.5, x2, 88.5, GRAY)
arrow(ax, 86, 83, 86, 74, GRAY)
# 层 1：识别与估计
box(ax, 2, 62, 29, 12, "⑤ 干扰参数估计（K=5 cross-fitting）\ne(X)=P(T=1|X)：GBM/RF\n结果回归 m1(X), m0(X)：GBM", "#DDEBF7", BLUE, fs=9)
box(ax, 33, 62, 31, 12, "⑥ Neyman 正交双重稳健得分\nscore = m1−m0 + T(Y−m1)/e − (1−T)(Y−m0)/(1−e)\nATE = mean(score)，bootstrap 95%CI", "#E2EFDA", GREEN, fs=8.8, bold=True)
box(ax, 66, 62, 32, 12, "⑦ 异质因果效应\nDR-learner / Causal Forest（honest split）\ntau(x)=E[score|X=x] + 95%CI + calibration", "#E4DFEC", PURPLE, fs=9)
arrow(ax, 31, 68, 33, 68, GRAY); arrow(ax, 64, 68, 66, 68, GRAY)
arrow(ax, 81.5, 62, 81.5, 56, GRAY)
# 层 2：中介与稳健性
box(ax, 2, 42, 30, 13, "⑧ 机制中介一致性\n药物(T) → 候选菌(M) → SCFA(Met)\n→ GPR43/41 → GLP-1 → 血糖(H)\nNIE=a×b，方向须与先验机制一致", "#FFF2D6", AMBER, fs=8.8)
box(ax, 34, 42, 30, 13, "⑨ 可证伪与稳健性\nSMD<0.1 平衡诊断；positivity 检查\nE-value 未测混杂敏感性\n负对照结局 / 负对照暴露 / 留一研究", "#FCE4D6", RED, fs=8.8)
box(ax, 66, 42, 32, 13, "⑩ 融合排序（最终输出）\nScore = sigmoid(impact)^a · sigmoid(|tau|)^b\n· I(中介方向一致) · I(稳健性通过)\n→ 候选菌 + 机制路径 + 可证伪预测", "#DDEBF7", TEAL, fs=8.8, bold=True)
arrow(ax, 32, 48.5, 34, 48.5, GRAY); arrow(ax, 64, 48.5, 66, 48.5, GRAY)
arrow(ax, 50, 42, 50, 35, GRAY)
# 层 3：验证与回灌
box(ax, 2, 20, 44, 12, "(11) 独立盲法验证（不入库）\n本室 GK 大鼠 16S：Con/Mod/Pos/LWDH（各 n=6）\n仅用于检验排序方向与预测，不参与训练、调参与阈值选择", "#F2F2F2", GRAY, fs=8.8)
box(ax, 48, 20, 50, 12, "(12) 机制图回灌与迭代\n湿实验证实 → 更新证据等级 → 重估 ACE/CATE\n未证实边（如 Akkermansia 方向矛盾）保留为待验证问题", "#E2EFDA", GREEN, fs=8.8)
arrow(ax, 46, 26, 48, 26, GRAY)
box(ax, 2, 3, 96, 14,
    "关键变化：① 显式区分关联与干预；② cross-fitting + Neyman 正交消除 ML 干扰参数偏差；\n"
    "③ 输出个体化 CATE 而非单一概率；④ 中介与敏感性分析约束生物学方向；⑤ 本室数据与训练集完全隔离。",
    "#F7F9FC", BLUE, fs=9)
fig.savefig(FIG / "fig_v03_02_after_model.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ================= 图3：因果 DAG =================
fig, ax = newfig(w=11.5, h=7.0, title="菌药互作迁移的因果 DAG 与识别策略")
nodes = {
    "Z": (12, 60, "混杂 Z\n疾病严重度 / 饮食\n基线菌群 / 合并用药", "#E4DFEC", PURPLE),
    "T": (42, 72, "T\n药物暴露\n（LWDH / 成分浓度）", "#DDEBF7", BLUE),
    "M": (42, 38, "M\n候选功能菌\n（丰度/生长）", "#E2EFDA", GREEN),
    "Met": (68, 38, "Met\nSCFA / 胆汁酸\n等代谢物", "#FFF2D6", AMBER),
    "H": (68, 72, "H\n宿主结局\nGLP-1 / 血糖", "#FCE4D6", RED),
}
for x, y, txt, fc, ec in nodes.values():
    box(ax, x, y, 18, 13, txt, fc, ec, fs=8.6, bold=(txt.startswith("T") or txt.startswith("M")))
arrow(ax, 24, 66, 42, 76, PURPLE, 1.8)   # Z->T
arrow(ax, 24, 62, 42, 43, PURPLE, 1.8)   # Z->M
arrow(ax, 24, 66, 68, 76, PURPLE, 1.3, ls="--")  # Z->H
arrow(ax, 51, 72, 51, 51, BLUE, 2.0)     # T->M
arrow(ax, 60, 78, 68, 78, BLUE, 1.6)     # T->H
arrow(ax, 60, 44, 68, 44, GREEN, 2.0)    # M->Met
arrow(ax, 77, 51, 77, 72, AMBER, 2.0)    # Met->H
ax.text(50, 94, "后门路径 Z→T←… 由调整集 W 阻断；未测混杂 U 用 E-value / 负对照做敏感性分析",
        ha="center", fontsize=9.2, color="#7B2F27",
        bbox=dict(boxstyle="round,pad=0.35", fc="#FBE9E7", ec=RED))
box(ax, 4, 5, 92, 15,
    "估计目标：ATE = E[Y(1)−Y(0)]；CATE τ(x)=E[Y(1)−Y(0)|X=x]。\n"
    "识别：在给定 W 下满足无未测混杂、positivity 0<e(X)<1、SUTVA；以 DML-AIPW 估计 ATE，以 DR-learner 估计 CATE，以 NIE=a×b 检验菌→代谢物→宿主的中介链。",
    "#F7F9FC", BLUE, fs=9)
fig.savefig(FIG / "fig_v03_03_dag.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ================= 图4：合成基准 =================
met = pd.read_csv(RES / "causal_benchmark_metrics.csv")
summary = json.loads((RES / "causal_benchmark_summary.json").read_text(encoding="utf-8"))
d = np.load(RES / "causal_benchmark_curves.npz")
fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.2), dpi=200)
fig.suptitle("因果模块方法学合成基准（n=3000，60 维混杂；不含本室数据）", fontsize=13, fontweight="bold")
# A：ATE 偏差
ax = axes[0, 0]
sub = met[met["method"] != "真实 ATE"]
biases = sub["bias"].values
cols = [GRAY, AMBER, GREEN]
bars = ax.bar(range(len(sub)), biases, color=cols, edgecolor="white")
ax.axhline(0, color="#333", lw=1)
ax.set_xticks(range(len(sub)), ["Naive RF\n(关联)", "IPTW\n(单独加权)", "DML-AIPW\n(因果)"], fontsize=9)
ax.set_ylabel("ATE 偏差", fontsize=9)
ax.set_title("A  ATE 估计偏差（越接近 0 越好）", fontsize=10.5, loc="left")
for b, v in zip(bars, biases):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.3f}", ha="center", fontsize=9)
# B：CATE
ax = axes[0, 1]
tt, th = d["tau_true"], d["tau_hat"]
ax.scatter(tt, th, s=9, alpha=0.42, color=TEAL, edgecolors="none")
lim = [min(tt.min(), th.min()) - 0.2, max(tt.max(), th.max()) + 0.2]
ax.plot(lim, lim, "--", color=RED, lw=1.5)
ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("真实 CATE tau(x)", fontsize=9); ax.set_ylabel("DR-learner 估计 tau_hat(x)", fontsize=9)
ax.set_title(f"B  异质效应估计：r={summary['corr_cate_rlearner']:.3f}, RMSE={summary['rmse_cate_rlearner']:.3f}",
             fontsize=10.5, loc="left")
# C：SMD
ax = axes[1, 0]
vals = [summary["smd_max_before"], summary["smd_max_after_iptw"]]
bars = ax.bar(["加权前", "IPTW 加权后"], vals, color=[GRAY, BLUE], edgecolor="white")
ax.axhline(0.1, color=RED, ls="--", lw=1.3, label="SMD=0.1 平衡阈值")
ax.set_ylim(0, max(vals) * 1.25)
ax.set_ylabel("最大 |SMD|", fontsize=9)
ax.set_title("C  混杂平衡诊断（仍超阈值，需敏感性分析）", fontsize=10.5, loc="left")
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.008, f"{v:.3f}", ha="center", fontsize=9)
ax.legend(fontsize=8)
# D：bootstrap 分布
ax = axes[1, 1]
ab = d["ate_boot"]
ax.hist(ab, bins=35, color="#B9D9ED", edgecolor=BLUE, alpha=0.9)
ax.axvline(summary["ate_true"], color=RED, lw=2, label="真实 ATE")
ax.axvline(met.loc[met["method"] == "DML-AIPW（因果）", "ate_estimate"].iloc[0],
           color=GREEN, lw=2, label="DML 估计")
ax.set_xlabel("bootstrap ATE", fontsize=9); ax.set_ylabel("频数", fontsize=9)
ax.set_title("D  DML 估计的抽样分布与 95%CI", fontsize=10.5, loc="left")
ax.legend(fontsize=8)
for a in axes.flat:
    a.tick_params(labelsize=8.5)
    a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(FIG / "fig_v03_04_benchmark.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ================= 图5：数据集 v0.3 流程 =================
fig, ax = newfig(w=13.5, h=6.6, title="TCM-DMI-Bench v0.3：仅公开来源，本室实验数据完全隔离")
box(ax, 2, 40, 20, 20, "v0.2\n47,961 条三元组\n含本室 16S 实测", "#FCE4D6", RED, fs=10)
arrow(ax, 22, 50, 28, 50, RED)
box(ax, 29, 56, 25, 17, "剔除 167 条\n① 本室实测 99\n② D 级投影 65\n③ 本室候选菌派生 3", "#FBE9E7", RED, fs=9.5)
box(ax, 29, 34, 25, 17, "剔除依据逐条存档\nv0.3_exclusion_log.csv\n可审计", LIGHT, GRAY, fs=9.5)
arrow(ax, 54, 50, 60, 50, GREEN)
box(ax, 61, 38, 17, 24, "v0.3\n47,794 条\nA 47,785\nB 8 / C 1\nD 0", "#E2EFDA", GREEN, fs=10, bold=True)
arrow(ax, 78, 50, 84, 50, BLUE)
box(ax, 85, 38, 13, 24, "4 种划分\n随机\n留一药\n留一菌\n10% 留药/菌", "#DDEBF7", BLUE, fs=9.5)
box(ax, 2, 8, 96, 14,
    "隔离原则：本室 GK 大鼠 16S（24 例）不进入三元组、特征矩阵、划分、训练、调参与阈值选择；"
    "仅在模型冻结后作为独立盲法验证集，用于检验候选菌排序方向与可证伪预测。\n"
    "证据分级：A=公开体外实验；B=权威数据库人工整理；C=文献机制链；D 级已全部移除。",
    "#F7F9FC", BLUE, fs=9)
fig.savefig(FIG / "fig_v03_05_dataset.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

print("figures saved:", sorted(p.name for p in FIG.glob("fig_v03_*.png")))
