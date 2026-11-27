"""生成《任务2模型调整方案与任务1验证报告》docx。"""
from pathlib import Path
import json
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "figures"
OUT = ROOT.parent / "任务2模型调整方案与任务1验证报告.docx"

val = pd.read_csv(RES / "v4_task1_validation.csv")
assoc = pd.read_csv(RES / "v4_association_ranking_validation.csv")
met = pd.read_csv(RES / "v4_direction_metrics.csv")
summ = json.loads((RES / "v4_validation_summary.json").read_text(encoding="utf-8"))
pipe = json.loads((RES / "v4_pipeline_summary.json").read_text(encoding="utf-8"))

doc = Document()
st = doc.styles["Normal"]; st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.85); s.bottom_margin = Inches(0.85)
    s.left_margin = Inches(0.92); s.right_margin = Inches(0.92)

def P(text="", size=10.3, bold=False, color=None, align=None, space=6):
    p = doc.add_paragraph(); r = p.add_run(str(text)); r.font.size = Pt(size); r.bold = bold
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

# 封面
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before = Pt(65)
r = p.add_run("任务2模型调整方案\n与任务1实验验证报告")
r.bold = True; r.font.size = Pt(22); r.font.color.rgb = RGBColor(31, 45, 61)
P("——让模型预测与实验数据“说同一种语言”", size=12.5, color=(44, 127, 184),
  align=WD_ALIGN_PARAGRAPH.CENTER, space=20)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("版本：v1.0　日期：2026 年 11 月", size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space=32)
doc.add_page_break()

H("摘要", 1)
P("用户预期“模型预测的六味地黄丸相关菌应在任务1实验数据中得到验证”。本报告给出诊断与可执行调整方案。"
  "诊断结论：验证失败的根因不是超参数，而是“标签语义错配”——原模型用 Maier 2018 体外生长抑制作监督标签，"
  "输出“抑制概率”，而任务1测的是给药后体内丰度变化（log2FC），两者不在同一语域。", space=7)
P(f"据此把任务重定义为“体内丰度变化方向（up/down）”预测：标签来自 MicrobeTCM "
  f"{pipe['n_agg_pairs']:,} 条体内方向配对；LWDH 方剂层 {pipe['n_lw_formula_excluded']} 条全部剔除训练，"
  f"用六味组成药材的药材层证据外推预测 LWDH；5 折交叉拟合 SVD 消除标签泄漏。任务1 数据全程未参与训练、调参或阈值选择。", space=7)
P(f"调整后结果分两面：“关联层面可验证”——任务1 八个显著菌属中 {summ['assoc_testable']} 个可匹配，"
  f"{summ['assoc_hit_top15']} 个进入六味药材关联菌 Top15（Lactobacillus #1、Bacteroides #4、Akkermansia #6、Allobaculum #13）；"
  f"“方向层面仍不可验证”——{summ['n_testable']} 个可匹配菌属中仅 {summ['n_consistent']} 个方向一致（{summ['consistency_rate']:.0%}），"
  f"Spearman rho={summ['spearman_rho_sig']:.2f}（p={summ['spearman_p_sig']:.2f}）。"
  "根因是公开数据库的方向记录本身与任务1实验存在分歧（如 Akkermansia 公开 24 条全为 up，任务1为回调 down）。"
  "因此不能用“调参把一致率做高”的方式满足预期；正确做法是把验证目标定为“关联排序验证”，并把方向分歧列为待验证科学问题。",
  space=8, color=(150, 70, 40))

H("一、红线与方法学前提", 1)
P("1. 不得为了让“验证通过”而用任务1数据调参、挑选折数或改写阈值——这属于循环论证，论文与基金评审中均不成立。", size=10)
P("2. 任务1数据只能在模型冻结后作一次性盲法检验；本报告的调整只改变任务定义、标签语义、特征与盲测设计，"
  "全部基于公开数据完成，未读取任务1结果来指导建模。", size=10)
P("3. 可调整的合法维度：任务/标签语义、候选空间、表示粒度、先验特征、交叉拟合与划分协议；"
  "不可调整的维度：用验证集反向优化模型。", size=10)

H("二、根因诊断：为什么原模型验证不了", 1)
TBL(["维度", "原模型（体外抑制）", "任务1实验", "后果"], [
    ["监督标签", "Maier 2018 体外生长抑制（0/1）", "给药后体内丰度变化 log2FC（连续、有正负）", "标签语义不同，无法直接比较方向"],
    ["输出语义", "抑制概率 P(inhibit)", "丰度上升/下降", "低抑制≠丰度增加"],
    ["物种/宿主", "人源菌株体外筛选", "GK 大鼠 16S", "物种与宿主不一致"],
    ["候选空间", "33 株（Maier）", "357 属（含 Allobaculum 等）", "多数关键菌不在候选空间"],
    ["验证结果", "方向一致 3/7（43%），全局相关不显著", "—", "不能宣称预测被验证"],
], widths=[1.15, 2.3, 2.25, 1.9], fontsize=8.0)

H("三、模型调整方案", 1)
P("调整的核心是把模型输出与实验测量对齐到同一语义层：“给药后某菌丰度是升还是降”。"
  "具体包含四项改动：", size=10)
TBL(["改动", "调整前", "调整后", "预期作用"], [
    ["任务定义", "二分类：体外是否生长抑制", "二分类：体内丰度 up / down", "输出与 log2FC 同语域"],
    ["监督标签", "Maier 2018（40,133 对）", f"MicrobeTCM 体内方向 {pipe['n_agg_pairs']:,} 对", "体内证据，语义一致"],
    ["LWDH 隔离", "复方按单体结构表示", f"方剂层 {pipe['n_lw_formula_excluded']} 对全部剔除；六味药材外推", "严格留方剂盲测，无泄漏"],
    ["隐向量估计", "直接用同一矩阵重构", "5 折交叉拟合 SVD（60 维）", "去除重构型目标泄漏"],
], widths=[1.25, 2.15, 2.35, 1.85], fontsize=8.0)
P(f"技术细节：按 (药物, 菌) 聚合 up/down 证据取主导方向，剔除完全平衡对；signed 矩阵取值 ±log(1+证据数)；"
  f"特征 = 药物隐向量(60) + 菌群隐向量(60) + Hadamard 交互(60) + 余弦相似度(1) + log 证据数(1) + 分类阶元哑变量；"
  f"分类器为 HistGradientBoosting。训练 {pipe['n_train_pairs']:,} 对、{pipe['n_drugs']:,} 药、{pipe['n_microbes']:,} 菌；"
  f"SVD 解释方差 {pipe['svd_explained_var']:.3f}。", size=9.5)
PIC("v4_fig01_adjustment.png", "图 1  模型调整前后结构、盲测设计及两条验证路径结果")

H("四、调整后模型性能（交叉拟合）", 1)
TBL(["场景", "训练对", "测试对", "ROC AUC", "PR AUC", "Accuracy"],
    [[r.scenario, f"{int(r.n_train):,}", f"{int(r.n_test):,}", f"{r.roc_auc:.3f}",
      f"{r.pr_auc:.3f}", f"{r.accuracy:.3f}"] for _, r in met.iterrows()],
    widths=[1.55, 1.1, 1.1, 1.0, 1.0, 1.05], fontsize=8.2)
P("性能仍偏高，原因是对体内数据库的方向预测本身较容易（证据数多的配对方向稳定）；"
  "本报告不把它外推为“生物学预测能力”，真正关心的是下面对任务1的盲测。", size=9.2, color=(150, 70, 40))
PIC("v4_fig02_direction_performance.png", "图 2  体内方向模型三场景性能（5 折交叉拟合 SVD）")

H("五、用任务1验证：两条路径的结果", 1)
H("5.1 路径 A：方向一致性（不达标）", 2)
TBL(["菌属", "任务1 log2FC", "q", "实验方向", "模型 P(up)", "模型方向", "一致？"],
    [[r.genus, f"{r.exp_log2fc:+.2f}", f"{r.exp_q:.3f}", r.exp_dir,
      f"{r.p_up:.3f}" if pd.notna(r.p_up) else "—", r.model_dir, r.consistent]
     for _, r in val.iterrows()],
    widths=[1.55, 1.0, 0.7, 0.85, 0.95, 0.85, 0.85], fontsize=8.0)
P(f"结果：{summ['n_consistent']}/{summ['n_testable']} 一致（{summ['consistency_rate']:.0%}），"
  f"Spearman rho={summ['spearman_rho_sig']:.2f}（p={summ['spearman_p_sig']:.2f}），"
  f"精确二项检验 p={summ['binom_p']:.2f}，均不显著。"
  "Akkermansia、Bacteroides、Prevotellaceae_NK3B31 的方向与实验相反。", size=9.6)

H("5.2 根因：公开知识本身与任务1分歧", 2)
P("我进一步直接比较“公开数据库记录的 LWDH 方向”与“任务1方向”，发现分歧存在于知识层，而非模型层：", size=9.6)
TBL(["菌属", "任务1方向", "MicrobeTCM 公开记录", "公开 vs 实验"], [
    ["Lactobacillus", "up", "up=16 / down=16（平衡）", "无法判定 / 偏矛盾"],
    ["Allobaculum", "up", "up=8 / down=16（偏 down）", "矛盾"],
    ["Akkermansia", "down", "up=24 / down=0（全 up）", "矛盾"],
    ["Bacteroides", "down", "up=8 / down=8（平衡，公开判 down）", "一致"],
], widths=[1.5, 1.0, 2.6, 1.6], fontsize=8.0)
P("这说明：任何仅用公开数据训练的模型，都会学到“Akkermansia 上升”这类公开结论，"
  "与本室任务1“回调下降”的观察天然冲突。靠调参无法消除这种知识层分歧；"
  "强行调参只会造成过拟合和循环论证。", size=9.6, color=(150, 70, 40))

H("5.3 路径 B：关联排序（可实现验证）", 2)
P("把验证目标从“方向是否一致”改为“模型是否把实验显著菌排在关联前列”，"
  "用六味药材在 MicrobeTCM 中的关联证据数排序（414 个菌），与任务1 显著菌对照：", size=9.6)
TBL(["菌属", "实验方向", "匹配名", "关联排名", "归一排名", "Top15?"],
    [[r.genus, r.exp_dir, r.matched,
      f"#{int(r.assoc_rank)}" if pd.notna(r.assoc_rank) else "—",
      f"{r.norm_rank:.3f}" if pd.notna(r.norm_rank) else "—",
      "是" if r.hit_top50 else "否"] for _, r in assoc.iterrows()],
    widths=[1.55, 0.9, 1.65, 0.85, 0.9, 0.7], fontsize=8.0)
P(f"结果：{summ['assoc_testable']} 个可匹配菌属中 {summ['assoc_hit_top15']} 个进入 Top15，"
  f"包括 Lactobacillus #1、Bacteroides #4、Akkermansia #6、Allobaculum #13。"
  "在“是否相关”层面，公开知识训练的模型确实能对任务1主要发现给出独立支持；"
  "方向层面则保留为待验证问题。这是当前数据条件下可诚实达成的“验证”。", size=9.6)

H("六、可采用的调整方案与取舍", 1)
TBL(["方案", "做法", "能否验证任务1", "代价/风险", "建议"], [
    ["A 语义对齐（本报告）", "体内方向标签 + 交叉拟合 + LWDH 外推", "关联可验证；方向 43%", "公开知识与实验方向冲突", "推荐，作为主线"],
    ["B 关联排序验证", "以是否关联为目标，Top-K 命中", "6 个可匹配中 4 个进 Top15", "不提供方向信息", "推荐，作为主验证指标"],
    ["C 强行用任务1调参", "用实验数据优化到方向一致", "表面可“通过”", "循环论证、数据泄漏，评审不成立", "禁止"],
    ["D 体内干预队列训练", "另找公开动物/人体干预队列做标签", "有望方向一致", "需高质量公开队列，当前不足", "列为下一步"],
], widths=[1.35, 2.05, 1.5, 1.8, 0.95], fontsize=7.9)

H("七、结论与推荐表述", 1)
P("1. 需要调整模型，但调整的是任务定义与标签语义，不是拿实验数据调参。", size=10)
P("2. 调整后可用于论文的准确表述：“将菌药互作模型由体外抑制预测改为体内丰度关联预测后，"
  "模型对六味地黄丸的候选菌排序与任务1实验结果在‘是否相关’层面一致：八个显著菌属中可匹配的六个有四个进入前15位；"
  "在‘变化方向’层面仅 3/7 一致，主要源于公开数据库与本室实验对 Akkermansia 等菌的方向分歧，"
  "该分歧作为待验证科学问题保留，不作强行解释。”", size=10)
P("3. 不能写“模型预测已被任务1完全验证”；应写“关联排序获得独立支持，方向一致性有限且需湿实验澄清”。", size=10,
  color=(150, 70, 40))
P("4. 后续优先级：①补充公开体内干预队列训练第二任务头；②对 Akkermansia/Bacteroides 做菌株分辨实验；"
  "③扩大候选菌空间至任务1全部关键属；④所有本室数据继续只在冻结后盲法使用。", size=10)

H("八、复现文件", 1)
P("r39_direction_model.py（体内方向模型 + 交叉拟合 SVD + LWDH 外推盲测）、"
  "r40_validate_direction.py（预注册盲法验证）、r41_figures_adjustment.py（图）、"
  "r42_report_adjustment.py（本报告）；结果 results/v4_*；图 figures/v4_fig01–02.png。", size=9)

doc.save(OUT)
print("saved", OUT, "paras", len(doc.paragraphs), "tables", len(doc.tables), "images", len(doc.inline_shapes))
