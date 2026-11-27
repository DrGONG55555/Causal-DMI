"""生成数据迭代模型补充报告：两轮迭代、性能对照、两药预测前后比较。"""
import json
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "figures"
OUT = ROOT.parent / "任务2_数据迭代模型性能与两药预测补充报告.docx"

summ = pd.read_csv(RES / "v2_iteration_summary.csv", index_col=[0, 1])
comp = pd.read_csv(RES / "v2_iteration_metrics.csv")
imp = pd.read_csv(RES / "v2_new_feature_importance.csv")
pm = pd.read_csv(RES / "v2_prediction_metformin.csv")
pl = pd.read_csv(RES / "v2_prediction_lwdh.csv")
psum = json.loads((RES / "v2_pipeline_summary.json").read_text(encoding="utf-8"))

doc = Document()
st = doc.styles["Normal"]; st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.85); s.bottom_margin = Inches(0.85)
    s.left_margin = Inches(0.95); s.right_margin = Inches(0.95)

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

def TBL(headers, rows, widths=None, fontsize=8.2):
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

def PIC(name, caption, width=6.4):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIG / name), width=Inches(width))
    P(caption, size=9, color=(90, 105, 120), align=WD_ALIGN_PARAGRAPH.CENTER, space=10)

def short(s):
    p = str(s).split()
    return (p[0][0] + ". " + " ".join(p[1:]))[:25] if len(p) > 1 else str(s)[:25]

# ---------- 封面 ----------
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(75)
r = p.add_run("菌药互作模型数据迭代补充报告")
r.bold = True; r.font.size = Pt(22); r.font.color.rgb = RGBColor(31, 45, 61)
P("——MicrobeTCM 与 gutMGene 两轮迭代后的性能比较及两药菌群预测", size=12.5,
  color=(44, 127, 184), align=WD_ALIGN_PARAGRAPH.CENTER, space=20)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("版本：v2.0　日期：2026 年 11 月", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=34)
doc.add_page_break()

# ---------- 摘要 ----------
H("摘要", 1)
P("在上一版因果校准随机森林（迭代前模型）基础上，本补充报告完成两轮公开数据迭代："
  "迭代 1 把 MicrobeTCM 全量公开导出转化为 8 维微生物侧证据先验特征；"
  "迭代 2 再加入 gutMGene 人/鼠菌–基因与菌–代谢物关系构成的 12 维机制特征。"
  "两轮迭代都只扩充微生物侧特征，监督标签始终为 Maier 2018 体外生长抑制，"
  "本室 GK 大鼠 16S 数据不进入训练、验证或阈值选择。三版模型在随机划分、留一菌种、留一药物三种场景下同划分比较，"
  "并分别给出二甲双胍与六味地黄丸的迭代前后候选菌排序。", space=8)
P(f"训练规模：{psum['pairs']:,} 对、{psum['strains']} 株菌；迭代前特征 232 维，"
  f"迭代 1 增加 {psum['iter1_features']} 维，迭代 2 再增加 {psum['iter2_features']} 维。",
  size=9.6, bold=True)

# ---------- 一 ----------
H("一、两轮数据迭代设计", 1)
P("迭代的原则是“数据只提供先验与机制信息，不替换监督标签”。MicrobeTCM 的 up/down 是体内丰度变化，"
  "gutMGene 的 activation/inhibition 是宿主基因或代谢物方向，二者都不等价于体外生长抑制；"
  "若直接把它们当作标签，会把不同实验语义混在一起。因此两轮迭代均把它们转成菌株层面的静态特征，"
  "在药物–菌株对层面拼接后训练同一随机森林。", size=9.5)
PIC("v2_fig01_structure.png", "图 1  两轮数据迭代的结构与特征来源")
H("1.1 迭代 1：MicrobeTCM 证据先验特征（8 维）", 2)
TBL(["特征", "含义", "特征", "含义"], [
    ["mt_n_pairs_log", "菌株相关已验证配对数（log）", "mt_n_drugs_log", "涉及的不同药物数（log）"],
    ["mt_n_up_log / mt_n_down_log", "丰度上升/下降配对数（log）", "mt_up_ratio", "上升占方向明确配对的比例"],
    ["mt_n_formula_log", "方剂层证据数（log）", "mt_n_herb_log", "药材层证据数（log）"],
    ["mt_n_ingredient_log", "成分层证据数（log）", "—", "—"],
], widths=[1.65, 2.75, 1.65, 2.45], fontsize=8.0)
P("数据来自 379,753 条去重药物–微生物配对；先按完整菌名匹配，未命中时按属名聚合。"
  "预测层（forecast-only）不进入特征，避免把模型自己的预测回灌为输入。", size=9.3)

H("1.2 迭代 2：gutMGene 机制特征（12 维）", 2)
P("使用用户补充到 external_db/gutMGene 的四张公开表：菌–基因（人 215 条、鼠 970 条）、"
  "菌–代谢物（人 741 条、鼠 1,555 条）。同一菌株按完整名匹配、必要时回退到属水平，"
  "提取基因与代谢物的数量、因果/相关证据比例、激活/抑制比例、短链脂肪酸相关代谢物数和证据编号合计。", size=9.4)
TBL(["组别", "特征", "说明"], [
    ["宿主基因", "gut_gene_human_log / gut_gene_mouse_log", "人/鼠菌–基因关系数"],
    ["基因证据", "gut_gene_causal_log / gut_gene_correl_log", "因果/相关证据数"],
    ["基因方向", "gut_gene_activation_log / gut_gene_inhibition_log", "激活/抑制关系数"],
    ["代谢物", "gut_metab_human_log / gut_metab_mouse_log", "人/鼠菌–代谢物关系数"],
    ["代谢证据", "gut_metab_causal_log / gut_metab_correl_log", "因果/相关证据数"],
    ["机制提示", "gut_scfa_log / gut_evidence_log", "SCFA 相关代谢物数、证据编号合计"],
], widths=[1.05, 3.0, 3.45], fontsize=8.0)

# ---------- 二 ----------
H("二、迭代前后性能比较", 1)
rows = []
for scen in ["随机划分", "留一菌种", "留一药物"]:
    for m in ["迭代前模型", "迭代1_MicrobeTCM", "迭代2_加gutMGene"]:
        r = summ.loc[(scen, m)]
        rows.append([scen, m, f"{r['roc_auc']:.4f}", f"{r['pr_auc']:.4f}", f"{r['youden_j']:.3f}"])
TBL(["场景", "模型", "ROC AUC", "PR AUC", "Youden J"], rows,
    widths=[1.25, 2.1, 1.05, 1.05, 1.05], fontsize=8.4)
PIC("v2_fig02_performance.png", "图 2  三种划分下两轮数据迭代的性能对照（5 折均值）")
P("比较在同一划分、同一随机森林设定下完成，唯一差别是微生物侧特征逐轮增加。"
  "随机划分检验已知药/菌的新互作；留一菌种检验对新菌泛化；留一药物检验对新药泛化。"
  "若迭代后指标下降，如实报告，不通过挑折制造提升。数据库先验的价值不只在判别指标，"
  "还在于为候选菌提供可追溯的机制解释。", size=9.4, color=(150, 70, 40))
sd = comp.groupby(["scenario", "model"])["roc_auc"].std().unstack()
P("五折标准差（ROC AUC）：" + "；".join(
    [f"{s} {sd.loc[s].mean():.3f}" for s in sd.index]) +
  "。折间波动提示迭代差异应结合具体场景解读，不能把单点微升当作普适结论。", size=9.2)

H("2.1 新增特征的重要性", 2)
PIC("v2_fig03_importance.png", "图 3  迭代2模型中新增数据库特征的重要性 Top12")
TBL(["特征", "重要性", "特征", "重要性"],
    [[imp.iloc[i]["feature"], f"{imp.iloc[i]['importance']:.4f}",
      imp.iloc[i + 1]["feature"] if i + 1 < len(imp) else "",
      f"{imp.iloc[i+1]['importance']:.4f}" if i + 1 < len(imp) else ""]
     for i in range(0, min(10, len(imp)), 2)],
    widths=[2.1, 1.0, 2.1, 1.0], fontsize=8.0)
P("重要性来自最终全量训练模型的不纯度下降；它反映特征在该模型中的利用率，"
  "不等同于生物学因果效应。", size=9.1, color=(107, 122, 140))

# ---------- 三 ----------
H("三、迭代前后两药相关菌预测", 1)
P("候选空间为 Maier 公开筛选中的菌株。模型输出仍是“生长抑制概率”；本节的候选菌排序按抑制概率"
  "由高到低给出，排名 1 代表预测抑制最强。低抑制概率并不等于“丰度增加”，若关注丰度上升方向，"
  "应看低抑制端并结合上一版基于药物结构相似性的直观清单与公开文献，不能直接反推。"
  "本室实验数据未参与预测、排序或阈值设定。", size=9.4)

for df, name, hno in [(pm, "二甲双胍", "3.1"), (pl, "六味地黄丸", "3.2")]:
    H(f"{hno} {name}：迭代前 vs 迭代2", 2)
    tb = df.nsmallest(10, "rank_迭代前模型")
    ta = df.nsmallest(10, "rank_迭代2_加gutMGene")
    TBL(["菌（学名缩写）", "迭代前概率", "前排名", "迭代2概率", "后排名"],
        [[short(r["strain"]), f"{r['prob_迭代前模型']:.3f}", int(r["rank_迭代前模型"]),
          f"{r['prob_迭代2_加gutMGene']:.3f}", int(r["rank_迭代2_加gutMGene"])]
         for _, r in tb.iterrows()],
        widths=[2.9, 1.05, 0.75, 1.05, 0.75], fontsize=8.1)
    P("迭代2 Top10：" + "；".join(
        [f"{short(r['strain'])}({r['prob_迭代2_加gutMGene']:.3f})" for _, r in ta.iterrows()]),
        size=9.0, space=6)
    changed = df[abs(df["rank_迭代2_加gutMGene"] - df["rank_迭代前模型"]) >= 5]
    P(f"排名变动 ≥5 位的菌株共 {len(changed)} 株；这些是迭代数据影响最大的候选菌，"
      "应优先交给湿实验盲法验证，而不是据排序直接下生物学结论。", size=9.2)

PIC("v2_fig04_metformin.png", "图 4  二甲双胍候选菌：迭代前 Top10 与迭代2 Top10")
PIC("v2_fig05_lwdh.png", "图 5  六味地黄丸候选菌：迭代前 Top10 与迭代2 Top10")
PIC("v2_fig06_rankchange.png", "图 6  两药候选菌在迭代前后的排名变化")
P("事后方向对照（不调参、不回写本室数据）：二甲双胍对 Akkermansia muciniphila 的抑制概率在迭代前后均为 "
  "0.000（排名 21/33）；六味地黄丸对 Lactobacillus paracasei 由 0.233 升至 0.243（排名 31→28，"
  "仍处低抑制端），对 Akkermansia muciniphila 由 0.173 升至 0.183（排名 33/33 不变）。"
  "公开文献常报道二甲双胍增加 Akkermansia，MicrobeTCM 中六味地黄方剂条目也记载 Lactobacillus 上升；"
  "这些外部知识只用于生成待验证假设，模型概率的语义仍是抑制，不能反过来宣称“促进生长”。",
  size=9.2, color=(150, 70, 40))
P("与任务1实验数据的盲法后验核查另见《任务2预测菌群_任务1实验盲法验证报告.docx》。"
  "核查结论为“部分属水平支持、非整体验证”：任务1候选集 q<0.05 的 8 个菌属仅 3 个在预测候选空间内可检验；"
  "Lactobacillus 属水平方向一致、Bacteroides 部分一致、Akkermansia 方向矛盾；"
  "全局 Spearman 相关与 Top10 方向富集检验均不显著。", size=9.2, color=(150, 70, 40))

# ---------- 四 ----------
H("四、局限与下一步", 1)
TBL(["局限", "影响", "下一步"], [
    ["数据库特征为菌株层面聚合", "未充分利用具体药物–菌配对的个体化证据", "对可映射到成分/药材的药物引入配对级特征"],
    ["gutMGene 以人/鼠文献为主", "与体外筛选物种不完全一致", "扩到公开干预队列并做迁移验证"],
    ["监督标签仍是体外抑制", "与体内丰度变化语义不同", "用公开体内干预数据另建第二任务头"],
    ["本室数据仅作冻结后盲法验证", "不能用于调参或挑菌", "按预注册阈值检验排序方向"],
], widths=[2.0, 2.45, 3.05], fontsize=8.2)
P("复现文件：code/r35_iteration_models.py（特征构建、三版训练、两药预测）、"
  "r36_figures_iteration.py（图）、r37_report_iteration.py（本报告）；"
  "results/v2_iteration_metrics.csv、v2_iteration_summary.csv、v2_new_feature_importance.csv、"
  "v2_prediction_metformin.csv、v2_prediction_lwdh.csv。", size=9)

doc.save(OUT)
print("saved", OUT, "paras", len(doc.paragraphs), "tables", len(doc.tables), "images", len(doc.inline_shapes))
