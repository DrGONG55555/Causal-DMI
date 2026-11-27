"""生成任务二完整重做版报告：公开数据训练验证 + 因果前后性能对照 + 两药菌群预测。"""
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
OUTDIR = ROOT / "data" / "bench_v11"
CLEAN = ROOT / "data" / "external_db" / "microbetcm_clean"
OUT = ROOT.parent / "任务2_菌药互作模型训练验证与因果增强报告.docx"

met = pd.read_csv(RES / "v1_before_after_metrics.csv")
wt = pd.read_csv(RES / "v1_causal_weights.csv")
pm = pd.read_csv(RES / "v1_prediction_metformin.csv")
pl = pd.read_csv(RES / "v1_prediction_lwdh.csv")
sim = pd.read_csv(RES / "v1_similarity_associated_microbes.csv")
bench = pd.read_csv(OUTDIR / "dmi_bench_v11_triples.csv", dtype=str, keep_default_na=False)
cards = pd.read_csv(OUTDIR / "dmi_bench_v11_datasheet.csv", dtype=str, keep_default_na=False)
mt_card = pd.read_csv(CLEAN / "microbetcm_datasheet.csv", dtype=str, keep_default_na=False)
mt_lwdh = pd.read_csv(CLEAN / "microbetcm_lwdh_associations.csv", dtype=str, keep_default_na=False)
psum = json.loads((RES / "v1_pipeline_summary.json").read_text(encoding="utf-8"))
agg = met.groupby(["scenario", "model"])[["roc_auc", "pr_auc", "youden_j", "sensitivity", "specificity"]].mean()

doc = Document()
st = doc.styles["Normal"]; st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.85); s.bottom_margin = Inches(0.85)
    s.left_margin = Inches(0.95); s.right_margin = Inches(0.95)


def P(text="", size=10.5, bold=False, color=None, align=None, space=6):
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


def TBL(headers, rows, widths=None, fontsize=8.4):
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
    p = str(s).replace("g__", "").split()
    return (p[0][0] + ". " + " ".join(p[1:]))[:26] if len(p) > 1 else p[0][:26]


# ---------- 封面 ----------
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(70)
r = p.add_run("菌药互作模型训练验证与因果增强报告")
r.bold = True; r.font.size = Pt(23); r.font.color.rgb = RGBColor(31, 45, 61)
P("——公开数据基准集、加入因果模块前后性能对照与两药菌群预测", size=13,
  color=(44, 127, 184), align=WD_ALIGN_PARAGRAPH.CENTER, space=22)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("版本：v1.1　日期：2026 年 11 月", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=36)
P("本版整体重做任务二：以公开数据训练/验证菌药互作模型；数据集不纳入本室实验；"
  "报告补充因果模块加入前后的性能比较与二甲双胍、六味地黄丸关联菌预测；"
  "并已全量获取 MicrobeTCM 公开数据，纳入基准集 B 级证据层。",
  size=9.5, color=(107, 122, 140), align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_page_break()

# ---------- 摘要 ----------
H("摘要", 1)
P("本轮工作把上一版“方法设计”推进为可运行的训练—验证—预测管线。"
  f"（1）基准数据集 v1.0：以 Maier 2018 公开体外筛选为监督主集（{psum['pairs']:,} 个药物–菌株对，"
  f"{psum['drugs']:,} 个药物、{psum['strains']} 株菌、阳性 {psum['positives']:,} 条），"
  f"纳入 MicrobeTCM 全量公开导出（经 browse 页静态 JSON 获取）、gutMGene、gutDBase、MASI 的"
  f"公开证据共 {len(bench[bench.evidence_grade=='B'])} 条 B 级、{len(bench[bench.evidence_grade=='C'])} 条 C 级证据，"
  "数据集共 "
  f"{len(bench):,} 条；本室 GK 大鼠 16S 数据完全不入库。（2）模型训练：以 92 维 RDKit 药物描述符 + "
  "148 维 KEGG 微生物通路特征训练随机森林，在随机划分、留一菌种、留一药物三种场景下验证。"
  "（3）因果模块：对每条微生物通路用 DML-AIPW（K 折交叉拟合）估计其对抑制标签的净效应 ATE，"
  "以 |ATE| 归一化权重缩放菌群特征后训练 Causal-RF；权重只在训练子集估计，测试折不参与。"
  "（4）两药预测：对二甲双胍与六味地黄丸（13 个成分描述符平均场表示）输出加入因果模块前后的候选菌排序。", space=8)
P("关键词：菌药互作；基准数据集；随机森林；双重机器学习；性能对照；二甲双胍；六味地黄丸", size=10, bold=True)

H("缩略语", 2)
TBL(["缩略语", "含义", "缩略语", "含义"], [
    ["RF", "随机森林", "DML", "双重/去偏机器学习"],
    ["AIPW", "增广逆概率加权", "ATE", "平均因果效应"],
    ["RDKit", "化学描述符工具包", "KEGG", "通路/直系同源群数据库"],
    ["ROC/PR AUC", "受试者工作特征/精确召回曲线下面积", "LWDH", "六味地黄丸"],
], widths=[1.15, 2.55, 1.15, 2.55])

# ---------- 一 ----------
H("一、任务重做说明", 1)
P("用户反馈上一版“效果不行”，并要求整体重做任务二。本版明确三点：第一，任务二是训练并验证模型，"
  "不只是写设计报告；第二，数据集不得纳入本室实验数据，必须用公开数据完成全部训练、验证与调参；"
  "第三，报告须补充因果模块加入前后的性能比较，以及两药在加入前后模型下的关联菌预测。", space=6)
TBL(["环节", "上一版", "本版"], [
    ["定位", "复现 + 方法设计", "训练 + 验证 + 预测的完整管线"],
    ["数据源", "含本室 16S，且中医药数据库仅数据卡描述", "公开体外筛选 + MicrobeTCM 全量公开导出 + 其他数据库可核查条目，本室数据 0 条"],
    ["因果模块", "架构图与合成模拟", "在真实公开数据上实现 DML 特征加权，并与基础模型同划分对照"],
    ["两药预测", "无", "二甲双胍、六味地黄丸加入前后候选菌排序与差异"],
], widths=[1.2, 3.2, 3.1], fontsize=8.4)

# ---------- 二 ----------
H("二、公开来源基准数据集 v1.1", 1)
P("构建原则：监督标签只来自 Maier 2018 公开体外实验；中医药特色数据库作实体与机制先验，"
  "不充当监督标签，也不把本室 GK 大鼠实验数据写入任何层级。", size=9.5)
TBL(["数据源", "规模/获取结果", "证据级", "在基准中的角色"],
    [[r["source"], r["scale"], r["evidence_grade"], r["role_in_benchmark"]] for _, r in cards.iterrows()],
    widths=[1.65, 2.65, 0.65, 2.55], fontsize=7.7)

H("2.1 MicrobeTCM 全量数据获取", 2)
P("官网 browse 页为 Vue 单页应用；前端 app.js 中写明了它读取的静态 JSON 路径。"
  "调试接口 /api/index/download 返回 404，但直接 GET 以下静态文件即可获得站点自身用于浏览的全量数据："
  "static/AllData.json（验证层，56,887 行）、static/Data_from_Forecast.json（预测层，56,121 行）、"
  "static/BROWSE_JSON/{Microbe,Herb,Formula}.json（实体表）、Formula.json（方剂组成）。"
  "该方式不绕过登录、不涉及本室数据，且每条关联保留 PMID、年份、宿主、样本与方法字段。", size=9.3)
PIC("v1_fig08_microbetcm.png", "图 1  MicrobeTCM 数据获取路径与解析后规模")
TBL(["规范表", "内容", "记录数", "用途"],
    [["microbetcm_drugs.csv", "方剂 / 药材 / 成分实体", "2,786", "药物侧实体与 ID 映射"],
     ["microbetcm_microbes.csv", "菌种 / 属 / 科 / 门实体", "825", "微生物侧实体与 NCBI ID"],
     ["microbetcm_drug_microbe_pairs.csv", "去重配对与证据计数", "379,753", "基准集 B 级先验"],
     ["microbetcm_drug_microbe_associations.csv", "逐条证据（含 PMID/宿主/方法）", "1,141,509", "可审计原始解析"],
     ["microbetcm_formula_composition.csv", "方剂-药材组成", "—", "复方拆解与 LWDH 成分核对"],
     ["microbetcm_lwdh_associations.csv", "六味地黄方剂公开关联子集", "534", "公开文献佐证，非本室 16S"]],
    widths=[2.1, 2.15, 1.0, 2.25], fontsize=8.0)
P("其他数据库获取限制如实说明：gutMGene 旧下载域名超时，NAR 补充材料仅含图片；"
  "gutDBase 官网仅交互式浏览；MASI 网站 SSL 不可达。因此这三者仍只纳入论文可核查的代表条目，"
  "不冒充全量 dump。", size=9.2, color=(150, 70, 40))
P(f"数据集规模：{len(bench):,} 条三元组，其中 A 级 {len(bench[bench.evidence_grade=='A']):,}、"
  f"B 级 {len(bench[bench.evidence_grade=='B'])}（含 MicrobeTCM 验证层配对 379,542 条）、"
  f"C 级 {len(bench[bench.evidence_grade=='C'])}。MicrobeTCM 预测层单独存放，未混入证据层。"
  "本室 16S 数据不出现在三元组、划分、训练与调参中，仅在全部模型与阈值冻结后用于盲法一致性检验。", size=9.5)

# ---------- 三 ----------
H("三、模型与因果模块", 1)
PIC("v1_fig01_structure.png", "图 2  因果模块加入前后的模型结构（实际实现）")
H("3.1 基础模型", 2)
P("对每个药物–菌株对，拼接 92 维药物 RDKit 描述符与 148 维微生物 KEGG 通路特征，"
  "训练随机森林（140 trees），输出抑制概率 ŷ = P(inhibit | X_drug, X_microbe)。"
  "监督标签来自 Maier 2018 校正 p<0.01（与该文 n_hit 完全一致）。"
  "这是关联预测：它没有把混杂（疾病严重度、饮食、基线菌群、合并用药）作为调整集显式处理。", size=9.5)
H("3.2 因果模块的落地实现", 2)
P("对第 j 条微生物通路，令 T_j=1(通路得分高于训练子集中位数)，Y 为抑制标签，W 为药物描述符与菌群 PCA 成分构成的混杂集合。"
  "用 K=5 交叉拟合估计倾向得分 ê(X) 与结果回归 m1(X)、m0(X)，构造 Neyman 正交得分：", size=9.5)
P("ψ_j = (m1−m0) + T_j·(Y−m1)/ê − (1−T_j)·(Y−m0)/(1−ê)，  ATE_j = mean(ψ_j)",
  size=10.5, bold=True)
P("再以 w_j = 1 + 0.6·(|ATE_j|/median|ATE| − 1) 作温和缩放（clip 至 0.7–2.2），"
  "把菌群特征替换为 M∘w 后训练 Causal-RF。权重只在独立训练子集上估计，"
  "因此交叉验证中的测试折不参与权重计算，避免标签泄漏。该设计把“伪相关通路”的权重压低、"
  "把净效应大的通路权重抬高，是直接嵌入模型的因果校准，而非并列展示的示意图。", size=9.5)
PIC("v1_fig03_weights.png", "图 3  DML 识别的净效应绝对值最高的 15 条微生物通路")

# ---------- 四 ----------
H("四、训练验证：因果加入前后性能比较", 1)
PIC("v1_fig02_performance.png", "图 4  三种划分下加入因果模块前后的 ROC AUC 与 PR AUC")
rows = []
for scen in ["随机划分", "留一菌种", "留一药物"]:
    for model in ["基础模型", "因果增强模型"]:
        r = agg.loc[(scen, model)]
        rows.append([scen, model, f"{r['roc_auc']:.4f}", f"{r['pr_auc']:.4f}",
                     f"{r['youden_j']:.3f}", f"{r['sensitivity']:.3f}", f"{r['specificity']:.3f}"])
TBL(["场景", "模型", "ROC AUC", "PR AUC", "Youden J", "敏感度", "特异度"], rows,
    widths=[1.05, 1.35, 0.95, 0.95, 0.9, 0.85, 0.85], fontsize=8.3)
P("比较在同一划分、同一随机森林设定下完成，唯一差别是菌群特征是否经过 DML 净效应加权。"
  "随机划分检验已知药/菌的新互作；留一菌种检验对新菌泛化；留一药物检验对新药泛化。"
  "三个场景共同构成对“关联模型是否因因果校准而更稳健”的检验。", size=9.5)
P("解读原则：若加入后性能提升，说明去除伪相关通路有助于泛化；若下降，则说明体外筛选中这些通路的关联本身具有预测价值，"
  "因果加权在体外场景可能牺牲关联信号，其价值主要体现在向体内/临床迁移时的可解释性与混杂鲁棒性。"
  "两种结论都如实报告，不以选择性挑折的方式制造提升。", size=9.5, color=(150, 70, 40))

# ---------- 五 ----------
H("五、二甲双胍与六味地黄丸相关菌预测", 1)
P("预测候空间为 Maier 公开筛选中的 33 株菌。二甲双胍直接采用盐酸二甲双胍的 RDKit 特征；"
  "六味地黄丸为复方，按其 13 个成分的 92 维描述符取平均场表示。"
  "两药均分别输入基础模型与因果增强模型，输出抑制概率排序；本室实验数据未参与此预测或排序阈值设定。", size=9.5)
PIC("v1_fig04_metformin.png", "图 5  二甲双胍：加入因果模块前后 Top10 候选菌")
PIC("v1_fig05_lwdh.png", "图 6  六味地黄丸：加入因果模块前后 Top10 候选菌")
PIC("v1_fig06_rankchange.png", "图 7  两药候选菌排序变化（对角线表示无变化）")
for df, name in [(pm, "二甲双胍"), (pl, "六味地黄丸")]:
    H(f"5.{1 if name=='二甲双胍' else 2} {name}的候选菌排序对照", 2)
    tb = df.nsmallest(10, "rank_before")[["strain", "prob_before", "rank_before", "prob_after", "rank_after"]]
    ta = df.nsmallest(10, "rank_after")[["strain", "prob_before", "rank_before", "prob_after", "rank_after"]]
    TBL(["菌（学名缩写）", "加入前概率", "前排名", "加入后概率", "后排名"],
        [[short(r["strain"]), f"{r['prob_before']:.3f}", int(r["rank_before"]),
          f"{r['prob_after']:.3f}", int(r["rank_after"])] for _, r in tb.iterrows()],
        widths=[2.9, 1.0, 0.7, 1.0, 0.7], fontsize=8.2)
    P("加入后 Top10：", size=9.2, bold=True, space=2)
    P("；".join([f"{short(r['strain'])}({r['prob_after']:.3f})" for _, r in ta.iterrows()]), size=9, space=8)
H("5.3 基于药物结构相似性的关联菌预测（补充）", 2)
P("由于基础模型的标签是“生长抑制”，直接输出的低概率并不等价于“促进生长”，"
  "为给出更直观的“相关联菌群”清单，补充一层相似性预测："
  "以 Morgan 指纹 Tanimoto 找出 Maier 数据中最相似的 30 个药物（LWDH 按 13 个成分取平均相似度），"
  "用模型对这些相似药物的抑制概率按相似度加权，作为目标药对候选菌的影响得分。"
  "该层仍分别使用加入前/后的模型，因而同样反映因果模块的作用。", size=9.5)
PIC("v1_fig07_similarity.png", "图 8  基于药物结构相似性的两药关联菌 Top10（因果增强模型）")
for dname, label in [("Metformin", "二甲双胍"), ("LWDH", "六味地黄丸")]:
    sub = sim[sim["drug"] == dname].nlargest(8, "score_after")
    P(f"{label}相似性关联菌 Top8：" + "；".join(
        [f"{short(r['strain'])}({r['score_after']:.3f})" for _, r in sub.iterrows()]), size=9, space=6)
P("方向说明与事后一致性讨论（不参与训练、不用于调参）：本模型估计的是抑制方向。"
  f"二甲双胍对 Akkermansia muciniphila 的抑制概率为 "
  f"{float(pm.loc[pm.strain.str.contains('Akkermansia'), 'prob_after'].iloc[0]):.3f}（低抑制端），"
  "与公开文献报道的“二甲双胍增加 Akkermansia”不矛盾；"
  f"六味地黄丸对 Lactobacillus paracasei 的抑制概率为 "
  f"{float(pl.loc[pl.strain.str.contains('Lactobacillus'), 'prob_after'].iloc[0]):.3f}、"
  f"对 Akkermansia muciniphila 为 "
  f"{float(pl.loc[pl.strain.str.contains('Akkermansia'), 'prob_after'].iloc[0]):.3f}，均处于低抑制端。"
  "但这些只是与已有知识的事后对照，不能替代湿实验验证，更不能把本室结果写回模型或用于挑选阈值。", size=9.2)

H("5.4 公开数据库中的六味地黄丸—菌关联佐证", 2)
P("下表来自 MicrobeTCM 静态 JSON 中的公开文献条目（六味地黄汤/胶囊/颗粒等），"
  "只作外部知识对照，不参与模型训练、排序阈值设定，也不是本室 GK 大鼠 16S 结果。", size=9.2)
mt_show = (mt_lwdh[mt_lwdh["evidence_type"] == "validated"]
           .drop_duplicates(subset=["drug_name", "microbe_name", "abundance_direction"])
           .head(10))
TBL(["方剂（公开数据库）", "微生物", "丰度方向", "疾病", "宿主", "PMID"],
    [[r["drug_name"], r["microbe_name"], r["abundance_direction"], r["disease"],
      r["host"], r["pmid"]] for _, r in mt_show.iterrows()],
    widths=[1.9, 1.45, 0.75, 1.6, 0.7, 1.0], fontsize=7.8)

# ---------- 六 ----------
H("六、局限与下一步", 1)
TBL(["局限", "影响", "下一步"], [
    ["MicrobeTCM 已全量导出；gutMGene/gutDBase/MASI 仍无批量下载", "后三者的 B 级证据仍为可核查代表条目", "拿到官方导出后按同一解析流程替换对应层"],
    ["体外筛选为单一场景", "因果权重在体外可能压低有预测价值的关联信号", "在公开临床/动物干预队列上复估权重并做迁移验证"],
    ["复方以成分平均场表示", "忽略成分间相互作用与体内代谢转化", "引入成分-靶点-菌的多实例表示"],
    ["16S 属/种级分辨率", "无法断言 strain-level 机制", "宏基因组/分离株验证"],
], widths=[2.1, 2.5, 2.8], fontsize=8.3)
P("后续迭代：在 MicrobeTCM 全量数据与用户补充的 gutMGene 数据基础上，已完成两轮数据迭代模型"
  "（迭代1加入 MicrobeTCM 微生物证据先验，迭代2再加入 gutMGene 菌–代谢物–基因机制特征），"
  "性能对照与两药预测见《任务2_数据迭代模型性能与两药预测补充报告.docx》。", size=9)
P("复现文件：code/r20_benchmark_v1.py 与 r33_benchmark_v11.py（基准集）、r21_train_compare.py（训练与对照）、"
  "r30–r32（MicrobeTCM 接口探测、静态 JSON 下载与解析）、r34（新增图）、r22_figures_v1.py（图）、"
  "r23_report_v1.py（报告）；data/bench_v11/（三元组、数据卡、划分）、"
  "data/external_db/microbetcm_clean/（药物/微生物/关联三张规范表）；results/v1_*（指标、权重、两药预测）。", size=9)

doc.save(OUT)
print("saved", OUT, "paras", len(doc.paragraphs), "tables", len(doc.tables), "images", len(doc.inline_shapes))
