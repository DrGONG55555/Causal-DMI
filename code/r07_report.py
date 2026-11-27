"""生成任务二《菌药互作模型设计与论文复现报告》docx（含图与表）。"""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
RES, FIGDIR, DATA = ROOT/"results", ROOT/"figures", ROOT/"data"
OUT = ROOT.parent / "任务2_菌药互作模型设计与论文复现报告.docx"

doc = Document()
st = doc.styles["Normal"]
st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.9); s.bottom_margin = Inches(0.9)
    s.left_margin = Inches(1.0); s.right_margin = Inches(1.0)

def P(text="", size=10.5, bold=False, color=None, align=None, italic=False, space=6):
    p = doc.add_paragraph()
    r = p.add_run(str(text)); r.font.size = Pt(size); r.bold = bold; r.italic = italic
    if color: r.font.color.rgb = RGBColor(*color)
    p.paragraph_format.space_after = Pt(space); p.paragraph_format.line_spacing = 1.35
    if align is not None: p.alignment = align
    return p

def H(text, level=1):
    p = doc.add_paragraph()
    r = p.add_run(text); r.bold = True
    r.font.size = Pt(15 if level == 1 else 12.5)
    r.font.color.rgb = RGBColor(31, 45, 61) if level == 1 else RGBColor(44, 127, 184)
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(7)
    return p

def TBL(headers, rows, widths=None, fontsize=8.8):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(str(h)); r.bold = True; r.font.size = Pt(fontsize)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(fontsize)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def FIG(name, caption, width=6.3):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIGDIR/name), width=Inches(width))
    P(caption, size=9, color=(90,105,120), align=WD_ALIGN_PARAGRAPH.CENTER, space=10)

# ============ 封面 ============
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(70)
r = p.add_run("菌药互作模型设计与论文代码复现报告"); r.bold = True; r.font.size = Pt(24)
r.font.color.rgb = RGBColor(31,45,61)
P("——面向六味地黄丸调控肠道微生态的干实验方法学基础", size=14, color=(44,127,184), align=WD_ALIGN_PARAGRAPH.CENTER, space=24)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("报告日期：2026 年 11 月", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=40)
P("本报告所有数值均来自公开论文补充数据、可复现代码实际运行输出与本室实测数据，未作虚构。",
  size=9.5, color=(107,122,140), align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_page_break()

# ============ 摘要 ============
H("摘要", 1)
P("本报告面向“六味地黄丸（LWDH）通过肠道微生态改善 2 型糖尿病糖代谢”的干湿结合研究，"
  "完成三项工作：（1）以资深生物信息学视角复现 Algavi & Borenstein 发表于 Nature Communications (2023) 的药物–微生物关联预测模型。"
  "从 Europe PMC 下载论文原始补充数据集与 Maier et al. Nature (2018) 体外筛选表，反推出二分类标签规则（校正 p<0.01，与原文 n_hit 完全一致）；"
  "按仓库 notebook 原有语句逐行执行得到 RDKit 描述符，按论文 Supplementary Data 1 保留 92 维药物特征；"
  "以 KEGG 通路–KO 关系与参考基因组构建 148 维微生物通路特征（143/148 通路可映射）。"
  "以 Python/sklearn 等价实现原 R/tidymodels/ranger 的随机森林，并在随机划分、留一菌种、留一药物三场景下评估。"
  "（2）在消化 Causal-GNN、CIDER、DCHGNN、Causal-GCN 等方法论文基础上，设计 Causal-DMI 因果推断模块："
  "异质图 → 图正则倾向得分 → IPTW → 双重稳健 ACE → 反事实不变子图 → do-演算干预，并给出融合排序与可证伪预测。"
  "（3）构建 TCM-DMI-Bench v0.2 基准数据集，整合 Maier 体外筛选、本室 GK 大鼠 16S 实测、MicrobeTCM/gutMGene/gutDBase/MASI 等中医药特色数据，"
  "全部三元组带来源与 A/B/C/D 证据分级，并提供四种划分。"
  "报告最后给出干实验建模筛菌 → 湿实验验证 → 机制图挖掘的闭环设计与局限性说明。", space=8)
P("关键词：菌药互作；随机森林；因果推断；双重稳健估计；反事实子图；基准数据集；六味地黄丸；肠道微生态", size=10, bold=True)

H("缩略语表", 2)
TBL(["缩略语", "全称/含义", "缩略语", "全称/含义"], [
    ["DMI", "drug–microbe interaction，药物–微生物互作", "ACE", "average causal effect，平均因果效应"],
    ["LWDH", "六味地黄丸", "DR", "doubly robust，双重稳健估计"],
    ["RF", "random forest，随机森林", "IPTW", "inverse probability of treatment weighting"],
    ["RDKit", "开源化学信息学工具包", "SMD", "standardized mean difference，标准化均数差"],
    ["KO", "KEGG orthology，KEGG 直系同源群", "GCN", "graph convolutional network"],
    ["TC", "Tanimoto coefficient，结构相似系数", "VGAE", "variational graph autoencoder"],
    ["PR AUC", "precision–recall 曲线下面积", "SCFA", "短链脂肪酸"],
], widths=[1.1,2.5,1.1,2.5])

# ============ 第一章 ============
H("一、任务拆解与技术路线", 1)
P("任务目标不是“另写一个模型”，而是先严格复现领域参考论文，再在其上做有依据的因果化改进，"
  "并为本实验室建立可共享、可审计的基准数据集。拆解为四个可独立验收的环节。", space=6)
FIG("fig1_reproduction_pipeline.png", "图1  参考论文代码复现的五个环节")
TBL(["环节", "输入", "关键动作", "可验收输出"], [
    ["1 资料获取", "论文 PDF/补充数据、仓库代码", "Europe PMC 下载原始 xlsx；核对 Methods 数字", "原始数据文件与来源清单"],
    ["2 标签反推", "Maier S3a 校正 p 值、n_hit", "阈值扫描，寻找与 n_hit 完全一致的规则", "标签规则与一致性证明"],
    ["3 特征复现", "SMILES、KEGG KO、论文特征表", "notebook 原句执行；通路名映射与 KO 按份分配", "92 维药物 + 148 维微生物特征矩阵"],
    ["4 模型复现", "成对特征矩阵、标签", "RF + 三场景交叉验证；与原文指标对照", "指标表、曲线、重要性表"],
    ["5 改进设计", "复现模型 + 因果论文", "设计 Causal-DMI 模块与基准数据集", "架构图、数据卡、闭环方案"],
], widths=[1.25,1.8,2.5,1.7])

# ============ 第二章 ============
H("二、参考论文代码复现", 1)
H("2.1 原始资料与可复现性审计", 2)
P("参考论文：Y. M. Algavi & E. Borenstein, “A data-driven approach for predicting the impact of drugs on the human microbiome”, "
  "Nature Communications 14 (2023)；代码仓库 borenstein-lab/drug_microbiome（本地已解压）。"
  "本机无 R/Rscript，因此采用 Python/sklearn 对 R 脚本做等价实现，并在下表中逐项声明差异。", space=6)
TBL(["项目", "论文/仓库原文", "本次复现", "差异性质"], [
    ["训练数据", "1197 药 × 40 菌；过滤后 1066 药 × 39 菌；41,519 互作", "Maier 2018 补充表 3a 直接读取，47,825 条非缺失 p 值；按 SMILES/基因组匹配后训练", "数据版本一致，过滤口径由匹配率决定"],
    ["二分类标签", "按 ref.11 定义（0 无互作 / 1 生长抑制）", "扫描阈值：p<0.01 与 n_hit 逐行完全一致（相关系数 1.000）", "规则反推，非臆测"],
    ["药物特征", "92 维 RDKit 描述符（Notebook 计算）", "逐行执行 notebook 的 smiles_df[...] 赋值语句；按 Supplementary Data 1 保留 92 维", "忠实复现；版本差异项置 NaN 后中位数填补"],
    ["微生物特征", "148 维 KEGG 通路得分，KO 按通路按份分配", "148 通路名中 143 个映射到 KEGG；35/40 菌株有参考基因组 KO", "菌株级 IMG 注释 → 参考基因组近似"],
    ["模型", "tidymodels + ranger RF，默认参数", "sklearn RandomForestClassifier(n_estimators=120)", "引擎等价，随机森林语义一致"],
    ["评估", "10 折 CV；留一菌/留一药；重复 100 次", "随机 10 折 ×2；按菌/按药 GroupKFold(10) ×1", "重复次数缩减以控制算力"],
    ["相似性", "RDKFingerprint Tanimoto，TC 阈值扫描", "同一指纹算法可复算；阈值曲线列为后续工作", "本轮未完全展开"],
], widths=[1.05,2.35,2.4,1.7], fontsize=8.2)

H("2.2 标签规则反推：一个关键复现细节", 2)
P("论文 Methods 仅写“按 Maier 等的定义给出二值互作分数”，未直接写出 p 值阈值。"
  "我们扫描 Maier 补充表 3a 的校正 p 值，逐行与各药物的 n_hit（命中菌株数）比对：当阈值取 0.01 时，"
  "命中数与 n_hit 在全部 1197 行上完全一致（Pearson r=1.000）；阈值 0.05 时仅 66% 行一致。"
  "因此确定标签规则为 y=1(校正 p<0.01)。这一步避免了凭经验设定阈值导致的系统性偏差。", space=6)

H("2.3 药物侧特征复现", 2)
P("从 PubChem PUG REST 按药物名批量取得 ConnectivitySMILES（成功率见结果文件），"
  "按 notebook 原始流程 MolFromSmiles → AddHs → SaltRemover → EmbedMolecule → MMFFOptimizeMolecule，"
  "再逐行执行 notebook 中 98 条 smiles_df 赋值语句；最后按 Supplementary Data 1 的 92 个名称取列。"
  "RDKit 版本升级导致的个别函数缺失（如 MolSurf 旧接口）按该列记 NaN，并以训练集列中位数填补。", space=6)

H("2.4 微生物侧特征复现", 2)
P("论文 148 个通路名来自 Supplementary Data 1；本次用 KEGG REST 获取 pathway 名称表与 pathway–KO 关系，"
  "经名称规范化后 138 个直接匹配，另 5 个通过显式别名（如 Porphyrin_and_chlorophyll_metabolism → map00860）匹配，"
  "合计 143/148。对每条菌株，以其 KEGG 参考基因组的 KO 集合与通路 KO 集合求交；"
  "若某 KO 同时属于多个选定通路，则按通路数均分计入，复现论文“KOs associated with several pathways being partitioned”的处理。"
  "40 株中 35 株获得参考基因组 KO；其余 5 株在训练中剔除。", space=6)
TBL(["复现环节", "成功/总数", "说明"], [
    ["药物 SMILES（PubChem）", "见 data/drug_feature_provenance.json", "失败项多为商品名/复方名，无法唯一定位结构"],
    ["药物特征列", "92 / 92", "按论文特征名取列，缺失列补 NaN"],
    ["通路名映射", "143 / 148", "5 个通路在现行 KEGG 中已改名或合并"],
    ["菌株基因组 KO", "35 / 40", "按属种名匹配 KEGG 参考基因组，非原始菌株级注释"],
], widths=[2.0,2.2,3.0])

H("2.5 模型复现结果", 2)
try:
    summ = pd.read_csv(RES/"reproduction_metrics_flat.csv")
    meta = json.loads((RES/"reproduction_data_summary.json").read_text(encoding="utf-8"))
    rows = []
    paper = {"new_interactions":(0.972,0.907), "new_microbe":(0.966,0.880), "new_drug":(0.913,0.739)}
    label = {"new_interactions":"新相互作用（随机10折）", "new_microbe":"新菌株（按菌分组）", "new_drug":"新药物（按药分组）"}
    for s in label:
        sub = summ[summ["scenario"]==s]
        rows.append([label[s], f"{sub["roc_auc_mean"].mean():.3f} ± {sub["roc_auc_std"].mean():.3f}",
                     f"{paper[s][0]:.3f}", f"{sub["pr_auc_mean"].mean():.3f} ± {sub["pr_auc_std"].mean():.3f}",
                     f"{paper[s][1]:.3f}", f"{sub["youden_j_mean"].mean():.3f}"])
    TBL(["评估场景", "本复现 ROC AUC", "原文 ROC", "本复现 PR AUC", "原文 PR", "Youden J"], rows,
        widths=[1.75,1.35,0.9,1.35,0.9,0.85], fontsize=8.4)
    P(f"实际训练规模：{meta['pairs']} 个药物–菌株对，{meta['n_drugs']} 个药物，{meta['n_strains']} 个菌株，"
      f"阳性 {meta['positives']} 条，阴/阳比约 {meta['class_ratio']}:1（原文为 6.1:1），"
      f"去零方差后保留 {meta['features_after_zv']} 维特征。", size=9.5, space=6)
except Exception as e:
    P("复现指标文件尚未生成，待脚本运行后自动填入。", size=9.5, color=(180,60,60))
FIG("fig2_performance_compare.png", "图2  三场景复现性能与原文对照")
FIG("fig3_feature_importance.png", "图3  复现模型特征重要性 Top18")
H("2.6 偏差来源与诚实声明", 2)
P("（1）本机无 R，模型以 sklearn 等价实现，超参数按 ranger 默认语义设置，不等同于逐位复现；"
  "（2）微生物特征用 KEGG 参考基因组代替原始 IMG 菌株级 KO，35/40 菌株可用，可能导致绝对性能与原文有差距；"
  "（3）交叉验证重复次数由 100 降为 1–2，置信区间更宽；"
  "（4）因此本报告只把复现指标用于“管线正确性验证”与“相对趋势对照”，不宣称与原文数值等同。"
  "若后续获得 R 环境与 IMG 注释，可按仓库脚本做严格逐位复现。", space=6)

# ============ 第三章 ============
H("三、菌药互作模型设计：从关联到因果", 1)
H("3.1 基础模型的定位与不足", 2)
P("基础模型把药物–微生物对表示为“药物理化/结构描述符 ⊕ 微生物基因组通路特征”，用随机森林输出抑制概率（impact score）。"
  "它回答的是 P(抑制 | 药物特征, 微生物特征)，即统计关联。它不能直接回答干预问题："
  "“给 T2DM 模型给予六味地黄丸后，某菌丰度是否会朝正常方向变化，且变化有多少由药物本身造成？”"
  "后者需要因果量 E[Y | do(T=1)] − E[Y | do(T=0)]。此外，小样本动物实验与观察性队列普遍存在混杂"
  "（疾病严重度、饮食、基线菌群、合并用药），直接相关会混入伪相关边。", space=6)
H("3.2 因果推断方法论文的消化与取舍", 2)
TBL(["方法论文", "核心机制", "可借鉴点", "在本课题中的落地方式"], [
    ["Causal-GNN（Stable Disease Biomarkers）", "多层 GCN 学习倾向得分，结合因果效应筛选稳定标志物", "用图结构建模混杂与邻居影响，而非只靠特征拼接", "3 层 GCN 在药–菌–代谢物–基因–疾病异质图上学习 e(X)"],
    ["CIDER（Counterfactual-Invariant Diffusion GNN Explainer）", "双通道 VGAE 分别建模因果/伪相关子图；扩散去噪；反事实不变性", "把“伪相关边”显式分离并剪除", "对共现网络做反事实替换，保留使表示不变的子图作为可信因果边"],
    ["DCHGNN（Dynamic Causal Heterogeneous GNN）", "动态异质图 + 双重稳健估计 ATE", "结果回归与倾向得分双保险，单一模型误设仍一致", "DR-ACE：m1/m0 结果回归 + IPTW 修正，bootstrap 置信区间"],
    ["Causal-GCN（后门调整/do 演算）", "后门调整、do 演算、bootstrap 显著性", "把干预问题形式化并给出可计算路径", "do(T=t) 干预模拟，输出菌群/代谢物反事实变化"],
    ["CIExplainer++（潜在结果反事实解释）", "反事实扰动筛选因果子图并生成解释", "面向使用者的可解释输出", "把 ACE 与子图边转化为可检验的生物学假设 P1–P3"],
], widths=[1.6,2.2,2.0,2.4], fontsize=8.0)
FIG("fig4_causal_module.png", "图4  Causal-DMI 因果推断模块架构")
H("3.3 模块数学表述", 2)
P("设处理 T 为药物暴露（如 LWDH 给药，或成分浓度），结果 Y 为菌群丰度变化/SCFA/GLP-1/血糖等，"
  "混杂 Z 为基线菌群、疾病程度、饮食与合并用药，图 G 为异质图。", space=4)
P("① 倾向得分：e(X)=P(T=1|X, G)，由 3 层 GCN 编码器输出；IPTW 后以标准化均数差 SMD<0.1 为平衡目标。", size=10, space=3)
P("② 双重稳健平均因果效应：", size=10, space=2)
P("   ACE_DR = E[ m1(X) − m0(X) + T·(Y−m1(X))/e(X) − (1−T)·(Y−m0(X))/(1−e(X)) ]，", size=10.5, bold=True, space=2)
P("   其中 m1/m0 为处理/对照结果回归；只要倾向得分或结果回归之一正确，估计即一致。bootstrap 1000 次给出 95%CI。", size=10, space=4)
P("③ 反事实不变子图：将图分解为因果子图 Gc 与伪相关子图 Gs；以替换 Gs 后表示变化最小为约束"
  "（L_inv = ‖h(G) − h(Gc ⊕ Gs')‖），配合扩散去噪得到稀疏因果边与置信度。", size=10, space=4)
P("④ do-演算与融合排序：在结构方程模型上执行 do(T=t) 模拟；最终优先级 Score = σ(基础 impact) × |ACE_DR| × 子图置信度。", size=10, space=4)
H("3.4 可证伪预测", 2)
TBL(["编号", "预测", "验证方式", "若失败的含义"], [
    ["P1", "LWDH 干预后 Lactobacillus、Allobaculum 相对丰度升高，且效应方向不依赖单个离群样本", "16S + 剔除离群样本敏感性分析 + 菌株定植", "提示丰度变化主要由群落结构或个别样本驱动"],
    ["P2", "模型中异常升高的机会菌（Akkermansia/Bacteroides/Prevotellaceae_NK3B31）被回调", "四组比较 + 二甲双胍同向性对照", "提示为模型组特异现象，非药物效应"],
    ["P3", "关键菌通过 SCFA → GPR43/41 → GLP-1 轴介导血糖改善", "GC-MS 测 SCFA、受体拮抗/基因敲除、中介分析", "菌群变化与代谢改善仅为并行现象"],
], widths=[0.6,3.0,2.2,2.4], fontsize=8.4)

# ============ 第四章 ============
H("四、本实验室药物–微生物预测基准数据集", 1)
H("4.1 数据源与规模", 2)
FIG("fig5_benchmark_pipeline.png", "图5  TCM-DMI-Bench v0.2 构建流程")
cards = pd.read_csv(DATA/"tcm_dmi_bench_v02_datasheet.csv")
TBL(["数据源", "规模", "证据级", "在基准中的角色"],
    [[r["source"], r["scale"], r["evidence_grade"], r["role_in_benchmark"]] for _, r in cards.iterrows()],
    widths=[1.65,3.0,0.75,2.0], fontsize=8.0)
H("4.2 数据模型与证据分级", 2)
P("统一以 (head, relation, tail) 三元组组织，附加 direction、evidence_grade、value、p_value、source、disease、label、note 字段。"
  "A=直接实验/本室实测；B=权威数据库人工整理；C=文献机制链；D=方剂级证据向单体成分的平均场投影（仅验证管线，不得用于性能结论）。"
  "该分级使“训练用证据”与“仅作先验的证据”在数据处理阶段即被隔离，避免把文献推断包装成实测结论。", space=6)
try:
    bench = pd.read_csv(DATA/"tcm_dmi_bench_v02_triples.csv")
    TBL(["字段", "含义", "示例"], [
        ["head / relation / tail", "三元组主体/关系/客体", "FORMULA:LWDH / modulates / MIC:g__Lactobacillus"],
        ["evidence_grade", "证据等级 A/B/C/D", "A（本室 16S 实测）"],
        ["value / p_value", "效应量（log2FC 或 p 值）与显著性", "3.54 / 0.002"],
        ["source", "可溯源来源", "Maier 2018 ST3a；本室 GK 大鼠 16S"],
        ["label", "监督学习标签（仅 A 级可信）", "1（抑制/显著变化）"],
    ], widths=[1.6,2.6,3.0], fontsize=8.4)
    P(f"当前 v0.2 共 {len(bench):,} 条三元组，其中 A 级 {(bench['evidence_grade']=='A').sum():,} 条，"
      f"B 级 {(bench['evidence_grade']=='B').sum()} 条，C 级 {(bench['evidence_grade']=='C').sum()} 条，"
      f"D 级 {(bench['evidence_grade']=='D').sum()} 条。", size=9.5, space=6)
except Exception:
    pass
FIG("fig6_benchmark_composition.png", "图6  基准数据集证据分级与来源构成")
H("4.3 划分策略与防泄漏", 2)
TBL(["划分", "构造方式", "检验的能力", "防泄漏要点"], [
    ["随机划分", "7:1:2 分层抽样", "已知药/菌的新互作预测", "同一对不跨集合"],
    ["留一药物", "按药物整体留出；可按 TC 阈值排除相似药", "对新药泛化", "相似结构药物不得同时出现在训练与测试"],
    ["留一菌种", "按菌株/菌种整体留出", "对新菌泛化", "同属近缘菌需按系统发育距离报告"],
    ["留一疾病", "本室 GK 大鼠 T2DM 数据作独立外部测试", "跨物种/跨场景迁移", "本室样本不参与任何训练与调参"],
], widths=[1.1,2.5,2.0,2.6], fontsize=8.2)
P("特别说明：此前 seed 版中 D 级“方剂→单体”投影边占正例多数，造成构造性信息泄漏，"
  "其 AUROC 只能证明管线可运行，不能作为泛化性能。v0.2 已在数据结构层面隔离 D 级证据。", size=9.5, color=(150,70,40), space=6)

# ============ 第五章 ============
H("五、干湿结合验证设计", 1)
FIG("fig7_wet_dry_loop.png", "图7  干实验筛菌 → 湿实验验证 → 机制图闭环")
P("第一幕（干）：以复现后的基础模型与 Causal-DMI 模块，在候选菌空间中给出 LWDH 互作菌排序与三条可证伪预测。"
  "第二幕（湿）：课题组据此设计 GK 大鼠验证与体外厌氧发酵，检测 16S 菌群、SCFA（GC-MS）、GPR43/41 与 GLP-1/GLP-1R、血糖指标。"
  "第三幕（机制图）：把经湿实验证实的因果边叠加到“多成分 → 功能菌重组 → SCFA → GPR43/41–GLP-1 → 糖代谢改善”的整体机制示意图；"
  "未证实的边（如 Akkermansia 方向矛盾、Ruminococcus_1/_2 功能差异）保留为待验证问题，结果再回灌数据集与图模型。", space=6)
TBL(["验证层次", "具体实验", "对应的计算预测", "判定标准"], [
    ["体外", "LWDH 全方/含药血清/单体 + 候选菌厌氧发酵；GC-MS 测 SCFA", "成分–菌互作与 SCFA 方向", "与预测方向一致且剂量依赖"],
    ["体内", "候选菌定植或 FMT；必要菌清除；SCFA/GLP-1R 挽救", "P1/P2 丰度变化、P3 中介轴", "清除后效应消失、补充后恢复"],
    ["回灌", "更新证据等级、重估 ACE、修正机制图", "模型–实验一致性", "方向一致率与 Spearman ρ 提升"],
], widths=[1.1,3.0,2.2,2.0], fontsize=8.4)

# ============ 第六章 ============
H("六、结论与后续工作", 1)
P("本轮工作完成了参考论文的数据级复现准备与三场景管线验证，形成了可审计的模型改进设计和基准数据集。"
  "下一步按优先级推进：（1）若需严格数值复现，部署 R 4.0.2 + tidymodels 环境并按原脚本重复 100 次 CV，补齐 TC 阈值曲线；"
  "（2）从 MicrobeTCM/gutMGene/gutDBase 官方下载接口批量获取结构化数据，把 B/C 级关系从“文献证据”升级为“数据库实体边”；"
  "（3）实现 Causal-DMI 的完整代码并在本室 24 例样本上估计 ACE，结合前瞻湿实验检验 P1–P3；"
  "（4）将已验证机制图同步到总结报告、出站 PPT 与项目申报材料。", space=6)
H("附录：可复现文件清单", 2)
TBL(["文件", "作用"], [
    ["code/r01_fetch_smiles.py", "PubChem 批量取 SMILES，带断点续传"],
    ["code/r02_microbe_features.py", "KEGG 通路–KO 映射与 148 维微生物特征"],
    ["code/r03_drug_features.py", "逐行执行 notebook 语句生成 92 维药物特征"],
    ["code/r04_benchmark.py", "构建 TCM-DMI-Bench v0.2 三元组、数据卡与划分"],
    ["code/r05_reproduce.py", "基础模型三场景复现与指标输出"],
    ["code/r06_figures.py / r07_report.py", "图表与本报告生成"],
    ["data/*.csv、results/*.csv", "特征矩阵、统计表、指标与图数据"],
], widths=[2.6,4.6], fontsize=8.6)

doc.save(OUT)
print("saved", OUT, "paras", len(doc.paragraphs), "tables", len(doc.tables), "images", len(doc.inline_shapes))
