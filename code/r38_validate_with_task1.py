"""任务2预测菌群在任务1实验数据中的盲法后验核查。
本室 16S 数据只用于事后验证，不参与任何训练、调参或阈值选择。
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, fisher_exact
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
STAT = ROOT.parent / "任务1_菌群筛选" / "analysis_outputs"
RES, FIG = ROOT / "results", ROOT / "figures"
OUT = ROOT.parent / "任务2预测菌群_任务1实验盲法验证报告.docx"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
RED, GREEN, GRAY, AMBER, BLUE = "#C0392B", "#2E8B57", "#9AA5B1", "#E08A1E", "#2C7FB8"

# ---------------- 读取数据 ----------------
gen = pd.read_csv(STAT / "genus_LWDH_vs_Mod.csv")
gen["genus"] = gen["Taxon"].str.replace("g__", "", regex=False).str.strip("'")
candq = pd.read_csv(STAT / "paper_candidates_fdr18.csv")
candq["genus"] = candq["Taxon"].str.replace("g__", "", regex=False).str.strip("'")
pred = pd.read_csv(RES / "v2_prediction_lwdh.csv")
pred["genus"] = pred["strain"].str.split().str[0]

m = pred.merge(gen[["genus", "Mean_Mod", "Mean_LWDH", "log2FC", "pvalue", "qvalue_BH"]],
               on="genus", how="left")
matched = m.dropna(subset=["log2FC"]).copy()
n_pred, n_matched, n_genus = len(pred), len(matched), matched["genus"].nunique()

sig = candq[candq["q_18_p_lwdh"] < 0.05].copy().sort_values("q_18_p_lwdh")
sig_genus = set(sig["genus"])
present_sig = [g for g in sig["genus"] if g in set(matched["genus"])]
absent_sig = [g for g in sig["genus"] if g not in set(matched["genus"])]

# ---------------- 全局统计 ----------------
rho_s, p_s = spearmanr(matched["prob_迭代2_加gutMGene"], matched["log2FC"])
gmean = (matched.groupby("genus")
         .agg(prob=("prob_迭代2_加gutMGene", "mean"), log2FC=("log2FC", "first"),
              p=("pvalue", "first"))
         .reset_index())
rho_g, p_g = spearmanr(gmean["prob"], gmean["log2FC"])
top = matched[matched["rank_迭代2_加gutMGene"] <= 10]
top_g = top.groupby("genus").agg(prob=("prob_迭代2_加gutMGene", "mean"),
                                 log2FC=("log2FC", "first"), p=("pvalue", "first")).reset_index()
neg_top = int((top_g["log2FC"] < 0).sum())
neg_all = int((gmean["log2FC"] < 0).sum())
fisher_p = fisher_exact([[neg_top, len(top_g) - neg_top],
                         [neg_all, len(gmean) - neg_all]])[1]

# ---------------- 图 ----------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), dpi=200,
                               gridspec_kw={"width_ratios": [1.2, 1.15]})
dir_col = np.where(matched["log2FC"] > 0.2, RED,
                   np.where(matched["log2FC"] < -0.2, GREEN, GRAY))
ax1.scatter(matched["log2FC"], matched["prob_迭代2_加gutMGene"],
            s=46, c=dir_col, alpha=0.82, edgecolors="white", linewidths=0.5)
ax1.axvline(0, color=BLUE, ls="--", lw=1.2, alpha=0.7)
ax1.set_xlabel("实验 log2FC（LWDH vs Mod）", fontsize=10)
ax1.set_ylabel("迭代2模型抑制概率", fontsize=10)
ax1.set_title(f"A  抑制概率 vs 实验丰度变化\n菌株水平 rho={rho_s:.3f}, p={p_s:.3f}；属水平 rho={rho_g:.3f}, p={p_g:.3f}",
              fontsize=11, fontweight="bold")
for g in ["Lactobacillus", "Bacteroides", "Akkermansia"]:
    s = matched[matched["genus"] == g]
    ax1.annotate(g, xy=(s["log2FC"].mean(), s["prob_迭代2_加gutMGene"].mean()),
                 xytext=(7, 7), textcoords="offset points", fontsize=8.5, fontweight="bold")
ax1.text(0.02, 0.96, "左上象限 = 高抑制 / 实验下降（方向一致）", transform=ax1.transAxes,
         fontsize=8.5, color=GREEN, va="top")
ax1.grid(alpha=0.22, ls="--")
for side in ["top", "right"]:
    ax1.spines[side].set_visible(False)

ax2.axis("off")
ax2.set_xlim(0, 1); ax2.set_ylim(0, 1)
ax2.set_title("B  任务1 显著菌（候选集 q<0.05）在模型中的可检验性",
              fontsize=11, fontweight="bold", pad=12)
entries = [
    ("Lactobacillus", "实验↑ q=.013", "唯一株 rank28，低抑制", "属水平一致", GREEN),
    ("Bacteroides", "实验↓ q=.013", "7株 rank2–32，多数中低抑制", "部分一致", AMBER),
    ("Akkermansia", "实验↓ q=.039", "rank33，抑制最低", "方向矛盾", RED),
    ("Allobaculum", "实验↑ q=.019", "无对应株", "不可检验", GRAY),
    ("Ruminococcus_2", "实验↑ q=.041", "仅有 R. torques", "不可检验", GRAY),
    ("Ruminiclostridium_9", "实验↓ q=.013", "无对应株", "不可检验", GRAY),
    ("Prevotellaceae_NK3B31", "实验↓ q=.031", "无对应株", "不可检验", GRAY),
    ("Quinella", "实验↓ q=.039", "无对应株", "不可检验", GRAY),
]
for i, (g, exp, mp, verdict, color) in enumerate(entries):
    y = 0.90 - i * 0.105
    ax2.add_patch(FancyBboxPatch((0.015, y - 0.040), 0.97, 0.083,
                                 boxstyle="round,pad=0.25,rounding_size=0.8",
                                 facecolor="#F5F7FA", edgecolor="#D7DEE6", lw=0.8))
    ax2.text(0.030, y, g, fontsize=8.2, fontweight="bold", va="center")
    ax2.text(0.315, y, exp, fontsize=8.0, color="#41546B", va="center")
    ax2.text(0.485, y, mp, fontsize=8.0, color="#41546B", va="center")
    ax2.text(0.965, y, verdict, ha="right", fontsize=8.5, color=color,
             fontweight="bold", va="center")
ax2.text(0.02, 0.055, "注：一致性按“抑制概率高对应实验丰度下降”的事后方向假设判定，仅作假设检验，不等于因果验证。",
         fontsize=8, color="#6B7A8C")
fig.tight_layout()
fig.savefig(FIG / "v3_fig01_task1_validation.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---------------- 报告 ----------------
doc = Document()
st = doc.styles["Normal"]; st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.85); s.bottom_margin = Inches(0.85)
    s.left_margin = Inches(0.9); s.right_margin = Inches(0.9)


def P(text="", size=10.3, bold=False, color=None, align=None, space=6):
    p = doc.add_paragraph(); r = p.add_run(str(text)); r.font.size = Pt(size)
    r.bold = bold
    if color: r.font.color.rgb = RGBColor(*color)
    p.paragraph_format.space_after = Pt(space); p.paragraph_format.line_spacing = 1.32
    if align is not None: p.alignment = align
    return p


def H(text, level=1):
    p = doc.add_paragraph(); r = p.add_run(text); r.bold = True
    r.font.size = Pt(14.5 if level == 1 else 12)
    r.font.color.rgb = RGBColor(31, 45, 61) if level == 1 else RGBColor(44, 127, 184)
    p.paragraph_format.space_before = Pt(13 if level == 1 else 9)
    p.paragraph_format.space_after = Pt(7)
    return p


def TBL(headers, rows, widths=None, fontsize=8.1):
    t = doc.add_table(rows=1, cols=len(headers)); t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        rr = c.paragraphs[0].add_run(str(h)); rr.bold = True; rr.font.size = Pt(fontsize)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            rr = cells[i].paragraphs[0].add_run(str(v)); rr.font.size = Pt(fontsize)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def PIC(name, caption, width=6.5):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIG / name), width=Inches(width))
    P(caption, size=9, color=(90, 105, 120), align=WD_ALIGN_PARAGRAPH.CENTER, space=10)


p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(70)
r = p.add_run("任务2预测菌群在任务1实验数据中的\n盲法后验核查")
r.bold = True; r.font.size = Pt(22); r.font.color.rgb = RGBColor(31, 45, 61)
P("——六味地黄丸候选菌是否被本室 16S 结果验证", size=12.5, color=(44, 127, 184),
  align=WD_ALIGN_PARAGRAPH.CENTER, space=20)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("版本：v1.0　日期：2026 年 11 月", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=34)
doc.add_page_break()

H("摘要", 1)
P(f"本研究在模型、阈值与候选菌排序全部冻结之后，才调用任务1的 24 例 GK 大鼠 16S 结果做事后核查；"
  f"本室数据未进入训练、验证、调参或阈值选择。任务2迭代2模型给出 {n_pred} 株候选菌的抑制概率，"
  f"其中 {n_matched} 株可按属匹配到任务1差异表（覆盖 {n_genus} 个属）。"
  f"结论是“部分验证、不能宣称整体验证”：任务1候选集 q<0.05 的 {len(sig)} 个菌属中，"
  f"只有 {len(present_sig)} 个在预测候选空间内可检验；Lactobacillus 属水平方向一致，"
  f"Bacteroides 部分一致，Akkermansia 方向矛盾；全局 Spearman 相关不显著"
  f"（菌株水平 rho={rho_s:.3f}, p={p_s:.3f}；属水平 rho={rho_g:.3f}, p={p_g:.3f}），"
  f"预测 Top10 属的下降方向与背景无显著富集（Fisher p={fisher_p:.2f}）。", space=8)

H("一、核查设定与判定标准", 1)
P("1. 盲法顺序：任务2模型使用 Maier 2018 公开体外筛选作监督标签，"
  "MicrobeTCM / gutMGene 只作微生物侧特征；任务1数据在模型冻结后才读取，属于独立后验。", size=10)
P("2. 语义限制：模型输出是“生长抑制概率”，任务1测的是体内丰度变化（log2FC）。"
  "二者不等价；本文按“抑制概率高对应实验丰度下降”的探索性方向假设做核查，"
  "该假设不成立时结论需重新解读，不能把低抑制概率写成“促进丰度增加”。", size=10)
P("3. 匹配层级：先按菌株全名匹配，未命中回退到属；Ruminococcus torques 不能替代 Ruminococcus_2，"
  "Parabacteroides 不能并入 Bacteroides。仅报告中位/均值，不把同属多株当作独立生物学重复。", size=10)
P("4. 显著性标准：任务1候选菌集（18 属）BH 校正 q<0.05 视为实验显著；"
  "全 357 属水平 BH 校正后无 q<0.05，故所有实验信号均应表述为探索性。", size=10)

H("二、实验显著菌 → 模型预测：能否被检验", 1)
rows = []
for _, r in sig.iterrows():
    g = r["genus"]
    s = matched[matched["genus"] == g]
    if len(s) == 0:
        rows.append([g, f"{r['log2FC_LWDH_Mod']:+.2f}", f"{r['q_18_p_lwdh']:.3f}",
                     "候选空间无对应株", "不可检验"])
    else:
        ranks = ", ".join(str(int(x)) for x in s["rank_迭代2_加gutMGene"])
        probs = f"{s['prob_迭代2_加gutMGene'].mean():.3f}"
        if g == "Lactobacillus":
            v = "属水平一致：实验富集，唯一株处低抑制端"
        elif g == "Bacteroides":
            v = "部分一致：实验下降；7 株中 2 株高抑制，其余中低抑制"
        elif g == "Akkermansia":
            v = "方向矛盾：实验下降，却为全表最低抑制"
        else:
            v = "需结合具体菌株判断"
        rows.append([g, f"{r['log2FC_LWDH_Mod']:+.2f}", f"{r['q_18_p_lwdh']:.3f}",
                     f"{len(s)} 株；rank {ranks}；均概率 {probs}", v])
TBL(["实验显著菌属", "实验 log2FC", "候选集 q", "模型中对应菌株（迭代2）", "核查判定"],
    rows, widths=[1.25, 0.82, 0.72, 1.85, 2.05], fontsize=7.9)
P(f"可检验覆盖：{len(present_sig)}/{len(sig)} = {len(present_sig)/len(sig):.0%}。"
  f"未在候选空间：{', '.join(absent_sig)}。其中 Ruminococcus_2 与 Ruminiclostridium_9 的旧命名"
  "易与表中的 Ruminococcus torques / Clostridium 混淆，本文不作替代匹配。", size=9.6, color=(150, 70, 40))

H("三、模型预测 Top10 → 实验变化：方向是否吻合", 1)
rows2 = []
for _, r in top_g.sort_values("prob", ascending=False).iterrows():
    q = candq[candq["genus"] == r["genus"]]["q_18_p_lwdh"]
    qs = f"{q.iloc[0]:.3f}" if len(q) else "—"
    expect = "一致" if r["log2FC"] < 0 else "不一致"
    rows2.append([r["genus"], f"{r['prob']:.3f}", f"{r['log2FC']:+.2f}",
                  f"{r['p']:.3f}", qs, expect])
TBL(["Top10 对应属", "平均抑制概率", "实验 log2FC", "实验 p", "候选集 q", "方向假设判定"],
    rows2, widths=[1.3, 0.95, 0.9, 0.8, 0.8, 1.15], fontsize=8.0)
P(f"Top10 共 {len(top)} 株、{len(top_g)} 个属；按属计 {neg_top}/{len(top_g)} 呈实验下降方向，"
  f"背景为 {neg_all}/{len(gmean)}，Fisher 精确检验 p={fisher_p:.2f}，未达到显著。"
  "唯一在候选集 q<0.05 且方向一致的属是 Bacteroides；Collinsella、Streptococcus 呈上升趋势，"
  "与“高抑制→下降”的事后假设相反。", size=9.6)

PIC("v3_fig01_task1_validation.png",
    "图 1　模型抑制概率与实验丰度变化的事后对照（A）及任务1显著菌的可检验性（B）")

H("四、整体一致性统计", 1)
TBL(["指标", "数值", "解读"], [
    ["匹配规模", f"{n_matched}/{n_pred} 株，{n_genus} 属", "候选空间以人源菌株为主，覆盖有限"],
    ["菌株水平 Spearman", f"rho={rho_s:.3f}, p={p_s:.3f}", "无显著单调关联"],
    ["属水平 Spearman", f"rho={rho_g:.3f}, p={p_g:.3f}", "无显著单调关联"],
    ["Top10 下降方向富集", f"{neg_top}/{len(top_g)} vs 背景 {neg_all}/{len(gmean)}，p={fisher_p:.2f}", "未显著富集"],
    ["显著菌属可检验率", f"{len(present_sig)}/{len(sig)}", "多数任务1关键菌不在候选空间"],
    ["种水平精确命中", "0/2", "L. paracasei 与 A. muciniphila 均非任务1显著种"],
], widths=[1.45, 2.25, 3.0], fontsize=8.2)

H("五、结论与表述建议", 1)
P("（1）不能写“模型预测的六味地黄丸相关菌已被实验验证”。全局统计不支持这一表述："
  "抑制概率与实验 log2FC 无显著相关，Top10 的下降方向也未显著富集。", size=10)
P("（2）可以写“获得有限的属水平事后支持”：Lactobacillus 是任务1最稳健的富集属，"
  "模型中唯一代表株 L. paracasei 处低抑制端（rank 28/33）；Bacteroides 是任务1显著下降属，"
  "模型中 B. vulgatus、B. uniformis 等高抑制株（rank 2、9）与其下降方向一致。", size=10)
P("（3）必须写“存在明确矛盾”：Akkermansia 在任务1中由模型组 3.87% 被 LWDH 回调至 0.80%"
  "（log2FC=-2.26, q=0.039），但模型给它全表最低抑制概率 0.183（rank 33/33）。"
  "这提示体外生长抑制与体内丰度变化不可直接互推，也支持报告中保留的“方向矛盾待验证”结论。", size=10)
P("（4）不可检验项需明示：Allobaculum、Ruminococcus_2、Ruminiclostridium_9、"
  "Prevotellaceae_NK3B31_group、Quinella 在 Maier 候选空间中没有代表株；"
  "任务1的乳酸杆菌显著种为 L. salivarius / L. reuteri / L. hilgardii，"
  "与模型中的 L. paracasei 不是同一物种，因此种水平精确验证为 0/2。", size=10)

H("六、后续改进方向", 1)
P("① 扩充候选菌株空间至包含 Allobaculum、Ruminococcus_2 等任务1关键属，或改用宏基因组/分离株体外筛选；"
  "② 将体内丰度变化作为独立验证标签而非监督标签，建立“体外抑制—体内丰度”方向一致性判别准则；"
  "③ 对 Akkermansia 的体外/体内方向矛盾做菌株分辨实验；"
  "④ 所有后续迭代仍须保持本室数据仅在冻结后盲法使用。", size=10)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("saved", OUT)
print(f"matched {n_matched}/{n_pred} strains; rho_s={rho_s:.3f} p={p_s:.3f}; "
      f"rho_g={rho_g:.3f} p={p_g:.3f}; fisher_p={fisher_p:.2f}; "
      f"testable_sig={len(present_sig)}/{len(sig)}")
