"""生成设计报告图表：复现流程、性能对比、特征重要性、因果模块架构、数据集流程、闭环设计。"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

ROOT = Path(__file__).resolve().parents[1]
RES, FIG, DATA = ROOT / "results", ROOT / "figures", ROOT / "data"
FIG.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

BLUE, GREEN, AMBER, RED, PURPLE, GRAY = "#2C7FB8", "#31A354", "#E08A1E", "#CB4B45", "#8064A2", "#6B7A8C"
LIGHT = "#EEF3F8"

def box(ax, x, y, w, h, text, fc, ec=None, tc="#1F2D3D", fs=9, bold=False, lw=1.2, z=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.35,rounding_size=1",
                                facecolor=fc, edgecolor=ec or fc, lw=lw, zorder=z))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold" if bold else "normal", zorder=z+1, linespacing=1.35)

def arrow(ax, x1, y1, x2, y2, color=GRAY, lw=1.6, style="-|>"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=13,
                                 color=color, lw=lw, zorder=2))

def newfig(w=13, h=7.2):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    return fig, ax

# ---------- 图1 复现流程 ----------
fig, ax = newfig()
ax.set_title("图1  参考论文代码复现流程（Algavi & Borenstein, Nat Commun 2023）", fontsize=13, fontweight="bold", pad=12)
steps = [
    ("① 原始资料获取", "论文补充数据 xlsx\nMaier 2018 筛选表\n仓库 R/Notebook 代码", BLUE),
    ("② 标签规则反推", "校正 p<0.01\n与 n_hit 完全一致\n41,519 互作对标", GREEN),
    ("③ 药物特征复现", "PubChem SMILES\nnotebook 原句执行\n92 维 RDKit 描述符", AMBER),
    ("④ 微生物特征复现", "148 KEGG 通路名\nKO 按份分配\n参考基因组 KO", PURPLE),
    ("⑤ 模型与三场景", "Random Forest\n随机/留菌/留药\nROC-AUC / PR-AUC", RED),
]
for i, (t, b, c) in enumerate(steps):
    x = 2 + i*20
    box(ax, x, 40, 17, 32, t, c, tc="white", fs=10.5, bold=True)
    box(ax, x, 12, 17, 24, b, LIGHT, ec=c, tc="#33404D", fs=8.3)
    if i < 4:
        arrow(ax, x+17.3, 51, x+19.7, 51, GRAY, 2)
ax.text(50, 6, "Python/sklearn 等价实现（本机无 R）；差异与局限在报告中逐项说明", ha="center", fontsize=9.5, color=GRAY)
fig.savefig(FIG/"fig1_reproduction_pipeline.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图2 性能对比 ----------
metric = pd.read_csv(RES/"reproduction_metrics_flat.csv") if (RES/"reproduction_metrics_flat.csv").exists() else None
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=200)
if metric is not None:
    m = metric.reset_index()
    scenarios = ["new_interactions", "new_microbe", "new_drug"]
    labels = ["新相互作用", "新菌株", "新药物"]
    ours_roc = [float(m.loc[m.scenario==s, "roc_auc_mean"].iloc[0]) for s in scenarios]
    ours_pr = [float(m.loc[m.scenario==s, "pr_auc_mean"].iloc[0]) for s in scenarios]
    paper_roc = [0.972, 0.966, 0.913]; paper_pr = [0.907, 0.880, 0.739]
    x = np.arange(3); w = 0.35
    axes[0].bar(x-w/2, ours_roc, w, label="本复现", color=BLUE)
    axes[0].bar(x+w/2, paper_roc, w, label="论文报告", color="#B9C7D6")
    axes[0].set_xticks(x); axes[0].set_xticklabels(labels, fontsize=10)
    axes[0].set_ylim(0, 1.05); axes[0].set_ylabel("ROC AUC", fontsize=10)
    axes[0].set_title("ROC AUC：复现 vs 原文", fontsize=11, fontweight="bold")
    for i,v in enumerate(ours_roc): axes[0].text(i-w/2, v+0.02, f"{v:.3f}", ha="center", fontsize=8.5)
    for i,v in enumerate(paper_roc): axes[0].text(i+w/2, v+0.02, f"{v:.3f}", ha="center", fontsize=8.5)
    axes[0].legend(fontsize=9); axes[0].grid(axis="y", alpha=0.25)
    axes[1].bar(x-w/2, ours_pr, w, label="本复现", color=GREEN)
    axes[1].bar(x+w/2, paper_pr, w, label="论文报告", color="#BFD8C6")
    axes[1].set_xticks(x); axes[1].set_xticklabels(labels, fontsize=10)
    axes[1].set_ylim(0, 1.05); axes[1].set_ylabel("PR AUC", fontsize=10)
    axes[1].set_title("PR AUC：复现 vs 原文", fontsize=11, fontweight="bold")
    for i,v in enumerate(ours_pr): axes[1].text(i-w/2, v+0.02, f"{v:.3f}", ha="center", fontsize=8.5)
    for i,v in enumerate(paper_pr): axes[1].text(i+w/2, v+0.02, f"{v:.3f}", ha="center", fontsize=8.5)
    axes[1].legend(fontsize=9); axes[1].grid(axis="y", alpha=0.25)
fig.suptitle("图2  基础模型三场景复现性能与原文对照", fontsize=13, fontweight="bold", y=1.02)
fig.tight_layout(); fig.savefig(FIG/"fig2_performance_compare.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图3 特征重要性 ----------
imp = RES/"importance_new_interactions.csv"
if imp.exists():
    d = pd.read_csv(imp, index_col=0).head(18)[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 6.2), dpi=200)
    ax.barh(range(len(d)), d.iloc[:,0].values, color=[BLUE if "MIC" not in str(i) else GREEN for i in d.index])
    ax.set_yticks(range(len(d))); ax.set_yticklabels([str(i)[:34] for i in d.index], fontsize=8.5)
    ax.set_xlabel("RF 不纯度重要性", fontsize=10)
    ax.set_title("图3  复现模型 Top18 特征重要性（药物侧/微生物侧）", fontsize=12, fontweight="bold")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout(); fig.savefig(FIG/"fig3_feature_importance.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图4 因果推断模块架构 ----------
fig, ax = newfig(13.5, 8)
ax.set_title("图4  Causal-DMI 因果推断模块设计（在基础模型之上嵌入）", fontsize=13, fontweight="bold", pad=12)
box(ax, 2, 66, 22, 20, "异质图构建\n药/方-菌-代谢物-宿主基因-疾病\n边带证据等级 A/B/C/D", BLUE, tc="white", fs=9.5)
box(ax, 28, 66, 21, 20, "① 图正则倾向得分\n3 层 GCN → e(X)=P(T=1|X)\nIPTW 加权，SMD 评估", GREEN, tc="white", fs=9.5)
box(ax, 53, 66, 21, 20, "② 双重稳健 ACE\n结果回归 m1/m0 + IPS 修正\nbootstrap 95%CI", AMBER, tc="white", fs=9.5)
box(ax, 78, 66, 20, 20, "③ 反事实不变子图\n双通道 VGAE + 扩散去噪\n剪除伪相关边", PURPLE, tc="white", fs=9.5)
for x in [24.5, 49.5, 74.5]: arrow(ax, x, 76, x+3.2, 76, GRAY, 2)
box(ax, 28, 36, 44, 17, "④ do-演算干预模拟：do(T=t) → 菌群/代谢物/表型反事实预测", "#F7E9E7", ec=RED, tc="#8A2E28", fs=10, bold=True)
arrow(ax, 88, 66, 50, 53, PURPLE, 1.8)
box(ax, 28, 12, 44, 16, "融合排序  Score = σ(基础 impact) × |ACE| × 子图置信度", "#E9F3EC", ec=GREEN, tc="#1B6B35", fs=10.5, bold=True)
arrow(ax, 50, 36, 50, 28, GRAY, 2)
box(ax, 77, 14, 21, 27, "可证伪预测\nP1 Lactobacillus/Allobaculum↑\nP2 机会菌回调\nP3 SCFA-GLP-1 中介\n→ 湿实验验证", LIGHT, ec=AMBER, tc="#7A4A08", fs=8.7)
arrow(ax, 72, 53, 77, 30, AMBER, 1.8)
ax.text(50, 5, "方法来源：Causal-GNN（倾向得分GCN）· DCHGNN（双重稳健）· CIDER（反事实不变子图）· Causal-GCN（do-演算/后门调整）",
        ha="center", fontsize=9, color=GRAY)
fig.savefig(FIG/"fig4_causal_module.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图5 基准数据集流程 ----------
fig, ax = newfig(13.5, 7.4)
ax.set_title("图5  TCM-DMI-Bench v0.2 基准数据集构建流程", fontsize=13, fontweight="bold", pad=12)
cols = [
    ("① 多源汇聚", ["Maier 2018：47,825 体外互作", "本室 16S：24 例 GK 大鼠", "MicrobeTCM：725菌/1468方/15780成分", "gutMGene：菌-代谢物-靶基因", "gutDBase：15类肠病多组学", "MASI：1051药/119中药/806菌"], BLUE),
    ("② 标准化与对齐", ["实体：药物→SMILES/InChIKey", "微生物→Taxonomy/SILVA", "疾病→MeSH/DO", "关系统一为三元组", "证据分级 A/B/C/D", "D 级仅作管线验证"], GREEN),
    ("③ 负采样与划分", ["A 级正例：p<0.01 抑制", "负例：同头节点分层采样", "随机 7:1:2", "留一药物（TC 距离）", "留一菌种（系统发育）", "留一疾病：本室 T2DM 外部测试"], AMBER),
    ("④ 任务与指标", ["任务1：互作二分类", "任务2：作用方向预测", "任务3：因果效应估计", "ROC/PR AUC、Youden J", "校准度、SMD 平衡", "湿实验前瞻验证"], PURPLE),
]
for i, (title, items, c) in enumerate(cols):
    x = 1.5 + i*24.6
    box(ax, x, 66, 22.5, 11, title, c, tc="white", fs=10.5, bold=True)
    for j, it in enumerate(items):
        box(ax, x+0.4, 59-j*8.2, 21.7, 6.8, it, LIGHT, ec=c, tc="#33404D", fs=7.9)
    if i < 3: arrow(ax, x+22.8, 71, x+24.3, 71, GRAY, 1.8)
ax.text(50, 3.5, "全部三元组带 source / evidence_grade / p_value 字段，可溯源、可审计；固定随机种子 20261125", ha="center", fontsize=9, color=GRAY)
fig.savefig(FIG/"fig5_benchmark_pipeline.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图6 数据集构成 ----------
bench = pd.read_csv(DATA/"tcm_dmi_bench_v02_triples.csv") if (DATA/"tcm_dmi_bench_v02_triples.csv").exists() else None
if bench is not None:
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5), dpi=200)
    g = bench["evidence_grade"].value_counts().sort_index()
    axes[0].bar(g.index, g.values, color=[BLUE, GREEN, AMBER, RED][:len(g)])
    axes[0].set_title("证据分级构成", fontsize=11, fontweight="bold"); axes[0].grid(axis="y", alpha=0.25)
    for i,v in enumerate(g.values): axes[0].text(i, v*1.01, str(v), ha="center", fontsize=9)
    axes[0].set_yscale("log"); axes[0].set_ylabel("三元组数（对数轴）")
    src = bench["source"].value_counts().head(6)[::-1]
    axes[1].barh(range(len(src)), src.values, color=PURPLE)
    axes[1].set_yticks(range(len(src))); axes[1].set_yticklabels([str(x)[:26] for x in src.index], fontsize=8.5)
    axes[1].set_title("数据来源 Top6", fontsize=11, fontweight="bold"); axes[1].grid(axis="x", alpha=0.25)
    fig.suptitle("图6  TCM-DMI-Bench v0.2 数据集构成", fontsize=13, fontweight="bold", y=1.03)
    fig.tight_layout(); fig.savefig(FIG/"fig6_benchmark_composition.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

# ---------- 图7 干湿闭环 ----------
fig, ax = newfig(13, 6.6)
ax.set_title("图7  “干实验建模筛菌 → 湿实验验证 → 机制图”闭环设计", fontsize=13, fontweight="bold", pad=12)
items = [
    ("干：基础模型复现", "92+148 维特征\nRF 预测抑制概率", BLUE),
    ("干：因果模块", "倾向得分 + DR ACE\n反事实子图 + do 模拟", GREEN),
    ("输出：优先清单", "融合排序 + 可证伪预测\nP1/P2/P3", AMBER),
    ("湿：实验验证", "体外发酵 + 定植/FMT\nSCFA/GLP-1/血糖", PURPLE),
    ("回灌：机制图与迭代", "机制示意图\n结果反哺数据与图", RED),
]
for i,(t,b,c) in enumerate(items):
    x=1.5+i*19.6
    box(ax,x,55,17,20,t,c,tc="white",fs=9.6,bold=True)
    box(ax,x,25,17,24,b,LIGHT,ec=c,tc="#33404D",fs=8.6)
    if i<4: arrow(ax,x+17.3,65,x+19.3,65,GRAY,1.9)
arrow(ax, 91, 28, 6, 28, RED, 1.6)
ax.text(50, 12, "回灌路径：湿实验结果 → 更新证据分级 → 重估 ACE → 修正机制图（形成可证伪闭环）", ha="center", fontsize=9.5, color=RED)
ax.text(50, 5, "科研主线：干实验在硅筛菌 → 课题组湿实验验证模型发现 → 依据湿实验结果挖掘整体机制示意图", ha="center", fontsize=9.5, color=GRAY)
fig.savefig(FIG/"fig7_wet_dry_loop.png", bbox_inches="tight", facecolor="white"); plt.close(fig)

print("figures saved:", sorted(p.name for p in FIG.glob("*.png")))
