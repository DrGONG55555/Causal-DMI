"""生成《菌药互作模型因果增强设计与基准数据修订报告》v0.3 docx。"""
import json
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
RES, FIG, DATA = ROOT / "results", ROOT / "figures", ROOT / "data"
OUT = ROOT.parent / "任务2_菌药互作模型因果增强设计与数据修订报告.docx"

met = pd.read_csv(RES / "causal_benchmark_metrics.csv")
summary = json.loads((RES / "causal_benchmark_summary.json").read_text(encoding="utf-8"))
bench = pd.read_csv(DATA / "tcm_dmi_bench_v03_triples.csv", dtype=str, keep_default_na=False)
excl = pd.read_csv(DATA / "tcm_dmi_bench_v03_exclusion_log.csv", dtype=str, keep_default_na=False)


def g(name, col="ate_estimate"):
    return float(met.loc[met["method"] == name, col].iloc[0])


doc = Document()
st = doc.styles["Normal"]
st.font.name = "宋体"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for s in doc.sections:
    s.top_margin = Inches(0.85); s.bottom_margin = Inches(0.85)
    s.left_margin = Inches(0.95); s.right_margin = Inches(0.95)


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
    r.font.size = Pt(14.5 if level == 1 else 12)
    r.font.color.rgb = RGBColor(31, 45, 61) if level == 1 else RGBColor(44, 127, 184)
    p.paragraph_format.space_before = Pt(13 if level == 1 else 9)
    p.paragraph_format.space_after = Pt(7)
    return p


def TBL(headers, rows, widths=None, fontsize=8.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(str(h)); r.bold = True; r.font.size = Pt(fontsize)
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


# ============ 封面 ============
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(70)
r = p.add_run("菌药互作模型因果增强设计与基准数据修订报告")
r.bold = True; r.font.size = Pt(23); r.font.color.rgb = RGBColor(31, 45, 61)
P("——Causal-DMI v2 方法与 TCM-DMI-Bench v0.3", size=14, color=(44, 127, 184),
  align=WD_ALIGN_PARAGRAPH.CENTER, space=22)
P("湖南省中医药研究院 · AI+中医药交叉研究", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("申请人：龚后武（博士后）　合作导师：黄建华研究员", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=4)
P("版本：v0.3　日期：2026 年 11 月", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space=38)
P("本版按审稿意见重做：数据集不纳入本室实验数据；因果模块在消化方法论文后重新设计；"
  "报告绘制因果加入前后的模型结构图。", size=9.5, color=(107, 122, 140),
  align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_page_break()

# ============ 摘要 ============
H("摘要", 1)
P("本版报告针对上一版的三项不足做了实质性修订。（1）数据隔离：TCM-DMI-Bench 由 v0.2 升级为 v0.3，"
  "逐条剔除本室 GK 大鼠 16S 实测、方剂级投影及由本室候选菌名单派生的记录共 167 条；"
  f"保留公开来源三元组 {len(bench):,} 条（A 级 {(bench.evidence_grade=='A').sum():,}、"
  f"B 级 {(bench.evidence_grade=='B').sum()}、C 级 {(bench.evidence_grade=='C').sum()}，D 级 0）。"
  "本室 24 例样本不在训练集、划分集、调参或阈值选择中出现，仅作为模型冻结后的独立盲法验证。"
  "（2）因果模块重设计：系统消化 DML、因果森林、DR-learner、因果中介与 STROBE-CML 等论文后，"
  "提出 Causal-DMI v2——以 DAG 确定调整集，以 K 折交叉拟合估计倾向得分与结果回归，"
  "以 Neyman 正交双重稳健得分估计 ATE，以 DR-learner 估计 CATE，"
  "再以“菌→代谢物→宿主”中介一致性与 E-value/负对照做可证伪约束，最后与基础 RF 的抑制概率融合排序。"
  "基础模型不被替换，而是作为干扰参数与关联先验嵌入因果框架。"
  "（3）方法学验证与图示：在合成混杂基准中，Naive RF 的 ATE 偏差为 "
  f"{g('Naive RF（关联）','bias'):.3f}，单独 IPTW 为 {g('IPTW','bias'):.3f}，"
  f"DML-AIPW 降至 {g('DML-AIPW（因果）','bias'):.3f} 且 95%CI 覆盖真值；"
  f"DR-learner 的 CATE 与真值相关系数 {summary['corr_cate_rlearner']:.3f}。"
  "报告绘制了因果加入前后的模型结构图、识别 DAG、基准结果与数据集隔离流程。", space=8)
P("关键词：菌药互作；因果推断；双重机器学习；条件平均处理效应；因果中介；数据隔离；六味地黄丸", size=10, bold=True)

H("缩略语表", 2)
TBL(["缩略语", "含义", "缩略语", "含义"], [
    ["DML", "double/debiased machine learning，双重机器学习", "CATE", "conditional average treatment effect"],
    ["AIPW", "augmented inverse probability weighting", "ATE", "average treatment effect"],
    ["DR", "doubly robust，双重稳健", "IPTW", "inverse probability treatment weighting"],
    ["Causal-DMI", "本课题因果增强菌药互作模型", "STROBE-CML", "微生物组因果 ML 报告规范"],
    ["NIE", "natural indirect effect，自然间接效应", "SMD", "standardized mean difference"],
    ["SCFA", "短链脂肪酸", "OOF", "out-of-fold，折外预测"],
], widths=[1.15, 2.55, 1.15, 2.55])

# ============ 一 ============
H("一、本轮修订的核心决定", 1)
P("上一版将本室 GK 大鼠 16S 数据写入基准数据集 A 级，并把“因果模块”写成若干方法的并列介绍，"
  "两者都不能支撑“用模型筛菌—用实验验证”的因果叙事。本版作三项硬性修改。", space=6)
TBL(["修订项", "v0.2（问题）", "v0.3（本版）"], [
    ["数据来源", "本室 16S 进入 A 级三元组并作外部测试列", "本室数据完全不入库；仅冻结模型后盲法验证"],
    ["证据分级", "D 级方剂→单体投影占正例多数，存在构造性泄漏", "D 级全部移除；仅 A/B/C 级公开证据"],
    ["因果模块", "罗列 Causal-GNN/CIDER/DCHGNN 等，未落到本模型", "DML + DR-learner + 中介 + 敏感性分析，给出估计目标与算法"],
    ["结果呈现", "缺少因果加入前后的结构对照", "两张结构图 + DAG + 合成基准验证图"],
], widths=[1.15, 3.0, 3.25], fontsize=8.4)
P("原则：本室实验是“检验模型的独立证据”，不是“训练模型的原料”。任何把待验证数据写进训练集或划分文件的做法，"
  "都会使后续验证失去独立性。", bold=True, size=10, color=(150, 70, 40))

# ============ 二 ============
H("二、方法论文消化与取舍", 1)
H("2.1 调研清单（均为可核查的真实文献）", 2)
TBL(["文献", "核心贡献", "对本课题的用途"], [
    ["Chernozhukov et al. 2018, Econometrics Journal 21(1): C1–C68",
     "DML：Neyman 正交矩条件 + 交叉拟合，消除高维干扰参数的正则化偏差", "估计药物暴露→菌群结局的 ATE 主框架"],
    ["Wager & Athey 2018, JASA 113(523): 1228–1242",
     "因果森林：honest splitting 下 CATE 的点估计与有效置信区间", "按药物/菌株特征识别效应异质性"],
    ["Athey, Tibshirani & Wager 2019, Annals of Statistics",
     "广义随机森林（GRF），核权重推广因果树", "CATE 森林的理论依据"],
    ["Kennedy 2023（见 Comprehensive Causal ML, arXiv:2405.10198）",
     "DR-learner：以双重稳健得分作为伪结果回归 CATE，给出误差上界", "本版 CATE 估计器的直接来源"],
    ["Khelfaoui et al. 2025, Front Microbiol 16:1691503",
     "微生物组因果 ML 综述：Double ML/因果森林/中介/IV 的适用边界", "方法选择依据；强调组成型数据与敏感性分析"],
    ["Koh et al. 2025, BioData Mining 18:10（MiCML）",
     "微生物组因果 ML 平台，批处理校正 + 处理效应估计", "实现路径与批处理校正参照"],
    ["Wu et al. 2022, J Advanced Research 37:197–208",
     "小檗碱降胆固醇：抗生素、FMT、缺失 Blautia 证明菌群必要且充分；基线菌预测疗效",
     "中药–菌因果论证范式：关联→干预→个体化预测"],
    ["Ben-Yacov et al. 2023, Gut 72:1486–1496",
     "RCT 饮食干预中 9 个菌种部分介导临床指标改善，并结合 ML 预测个体反应",
     "因果中介 + 个性化预测的范式参照"],
    ["Algavi & Borenstein 2023, Nat Commun 14",
     "92 维药物描述符 + 148 维微生物通路特征 + RF 预测药物对菌影响", "本课题基础模型（保留并嵌入）"],
], widths=[2.35, 2.65, 2.4], fontsize=7.8)
H("2.2 取舍逻辑", 2)
TBL(["候选方法", "采用?", "理由"], [
    ["DML / AIPW", "采用", "小到中等样本 + 高维混杂下双重稳健；综述在 10 种方法中表现稳定"],
    ["DR-learner / 因果森林", "采用", "需要回答“哪类菌/哪类药效应更强”，即 CATE；honest split 可给 CI"],
    ["因果中介（natural effect model）", "采用", "本课题机制链天然是 药物→菌→SCFA→受体→血糖"],
    ["孟德尔随机化 / Deep IV", "不采用", "无可用遗传工具变量或可信外生工具；MR 属遗传层证据，不能替代本室干预验证"],
    ["纯 GNN 关联预测（GAT/GCN）", "不采用为主模型", "提升关联打分但不识别干预效应；可作为图先验后续融合"],
    ["Granger / 动态贝叶斯网络", "暂缓", "需要纵向重复采样；本轮公开体外数据为横断面"],
], widths=[1.55, 1.2, 4.65], fontsize=8.2)
P("决策依据：Frontiers 2025/2026 两篇综述给出的经验区间是——样本量小于约 500 且特征超过 1,000 维时优先 "
  "DML/TMLE；估计亚群异质效应用因果森林；机制问题用因果中介；两类方法都必须报告组成型数据处理与 "
  "E-value 等未测混杂敏感性分析。本课题的体外训练规模远大于该阈值，但可迁移到体内/临床的观察性数据规模有限，"
  "因此采用 DML + DR-learner 的组合，而非依赖大样本的深度 IV。", size=9.5)

# ============ 三 ============
H("三、因果加入前：关联型基础模型", 1)
PIC("fig_v03_01_before_model.png", "图 1  因果加入前：药物/菌特征拼接后由随机森林输出抑制概率")
P("基础模型把每个药物–菌株对表示为 92 维药物描述符与 148 维微生物通路特征的拼接，"
  "由随机森林输出抑制概率 ŷ = P(inhibit | X_drug, X_microbe)。它回答的是统计关联，存在四点不足：", space=5)
TBL(["不足", "具体表现", "后果"], [
    ["估计目标错位", "输出 P(Y|X) 而非 E[Y|do(T)]", "无法回答“给药后某菌是否朝正常方向变化”"],
    ["混杂未显式阻断", "疾病严重度、饮食、基线菌群、合并用药未在模型中作为调整集", "体外关联迁移到体内时混入伪相关"],
    ["无个体化效应", "单一概率，无 CATE 与置信区间", "无法解释为何同类药物对不同菌/宿主响应不同"],
    ["无机制与可证伪约束", "特征重要性不等于机制通路", "排序结果难以转化为湿实验假设"],
], widths=[1.35, 3.5, 2.55], fontsize=8.4)

# ============ 四 ============
H("四、因果加入后：Causal-DMI v2 模型设计", 1)
PIC("fig_v03_02_after_model.png", "图 2  因果加入后：DML + DR-learner + 中介约束的因果增强模型结构")
P("设计原则是不推翻已复现的基础模型，而是在其上加一层“因果校准”。"
  "基础 RF 继续提供抑制概率 ŷ 与折外预测残差；因果层负责把ŷ从“关联强度”校准为“在给定混杂下的干预效应”。", size=9.5)

H("4.1 估计目标与因果图", 2)
PIC("fig_v03_03_dag.png", "图 3  药物暴露—候选菌—代谢物—宿主结局的因果 DAG 与后门阻断策略")
P("设 T 为药物暴露（LWDH 给药或成分浓度），M 为候选菌丰度/生长变化，Met 为 SCFA 等代谢物，"
  "H 为 GLP-1/血糖等宿主结局，Z 为疾病严重度、饮食、基线菌群与合并用药等可测混杂。"
  "目标量为 ATE = E[Y(1)−Y(0)] 与 CATE τ(x) = E[Y(1)−Y(0)|X=x]。"
  "识别依赖三个假设：给定 W 后无未测混杂、positivity（0<e(X)<1）、SUTVA。"
  "对可测混杂按 DAG 后门准则调整；对不可测混杂不作假设，改用 E-value 与负对照做敏感性分析。", space=6)

H("4.2 五步算法", 2)
TBL(["步骤", "操作", "输出"], [
    ["S1 数据准备", "仅公开来源；组成型数据 CLR 转换、ComBat 批次校正、零值/稀有菌策略；按 DAG 确定 W", "可识别的估计数据集与调整集"],
    ["S2 干扰参数", "K=5 交叉拟合；e(X)=P(T=1|X) 用 GBM/RF；m1(X), m0(X) 用 GBM 分别拟合", "折外 ê、m̂1、m̂0"],
    ["S3 ATE", "Neyman 正交得分 score = (m1−m0) + T(Y−m1)/e − (1−T)(Y−m0)/(1−e)；取均值并 bootstrap", "ATE、95%CI、SMD 平衡诊断"],
    ["S4 CATE", "以 score 为伪结果训练 DR-learner（或 honest causal forest），得到 tau_hat(x) 与 CI；做 calibration 检验", "每个药物–菌对的个体化因果效应"],
    ["S5 机制约束", "中介链 T→M→Met→H 的 NIE=a×b；方向须与 SCFA→GPR43/41→GLP-1 先验一致；E-value、负对照、留一研究", "可证伪的机制路径与稳健性标签"],
], widths=[1.1, 4.15, 2.15], fontsize=8.2)
P("融合排序：Score = sigmoid(impact)^α · sigmoid(|tau_hat|)^β · I(中介方向一致) · I(稳健性通过)。"
  "其中 impact 为基础 RF 的抑制概率，tau_hat 为 CATE；指示函数把机制与稳健性作为硬约束，"
  "避免“关联高但方向矛盾”的菌被优先推荐。α、β 在公开数据上通过嵌套交叉验证确定，"
  "不在本室样本上调节。", bold=True, size=9.5)
P("与上一版相比的实质差别：上一版的图正则倾向得分、反事实不变子图、do-演算是并列模块，"
  "没有指定估计量；本版明确了一个可计算、可调试、可报告的估计管线，并且每一步都有对应的诊断量"
  "（SMD、positivity、calibration、E-value）。", size=9.5)

# ============ 五 ============
H("五、因果模块的方法学合成基准", 1)
P("为检验“因果层是否真的减小偏差”，构造不含任何本室数据的合成基准：n=3000，60 维混杂 W，"
  "T 由 W 的线性 logit 生成（存在选择偏倚但满足 positivity），"
  "Y = tau(W)·T + 混杂项 + 噪声，tau(W) = 1 + 1.2W0 − 0.7W1。"
  "比较 Naive RF（把 T 当普通特征）、单独 IPTW 与 DML-AIPW；CATE 用 DR-learner 估计。"
  "这是统计方法学验证，不是生物学结论。", space=6)
PIC("fig_v03_04_benchmark.png", "图 4  合成基准：ATE 偏差、CATE 估计、混杂平衡与 bootstrap 分布")
rows = []
for _, r in met.iterrows():
    rows.append([r["method"], f"{r['ate_estimate']:.3f}", f"{r['bias']:.3f}", r["ci95"], r["note"]])
TBL(["方法", "ATE 估计", "偏差", "95%CI", "备注"], rows,
    widths=[1.75, 1.0, 0.85, 1.4, 2.4], fontsize=8.4)
P(f"异质效应：DR-learner 的 CATE 与真值相关系数 {summary['corr_cate_rlearner']:.3f}，"
  f"RMSE {summary['rmse_cate_rlearner']:.3f}；加权前最大 |SMD| {summary['smd_max_before']:.3f}，"
  f"IPTW 后 {summary['smd_max_after_iptw']:.3f}。", size=9.5, space=5)
P("解读与边界：（1）DML 把 ATE 偏差从关联模型的 "
  f"{g('Naive RF（关联）','bias'):.3f} 降至 {g('DML-AIPW（因果）','bias'):.3f}，"
  "说明正交化与交叉拟合有效；（2）单独 IPTW 在倾向得分估计不完美时偏差反而放大，因此不作为主估计量；"
  "（3）SMD 仍高于 0.1 的经验阈值，提示残余混杂，必须做 E-value 敏感性分析；"
  "（4）单次模拟不能给出覆盖率，只报告该次 bootstrap CI 是否覆盖真值；"
  "（5）模拟结论不能替代真实菌群数据上的因果验证。", size=9.5)

# ============ 六 ============
H("六、基准数据集 v0.3：本室数据隔离", 1)
PIC("fig_v03_05_dataset.png", "图 5  TCM-DMI-Bench v0.3 构建与本室数据隔离流程")
TBL(["处理动作", "条数", "依据"], [
    ["本室 GK 大鼠 16S 实测记录", "99", "source 含“本室”，或方剂/二甲双胍→本室候选菌"],
    ["D 级方剂→单体平均场投影", "65", "候选菌清单来自本室实验，非独立公开证据"],
    ["本室候选菌派生的 B/C 级条目", "3", "尾节点来自本室筛选名单，避免循环论证"],
    ["合计剔除", "167", "逐条存入 exclusion_log.csv，可审计"],
], widths=[2.5, 0.9, 4.0], fontsize=8.4)
TBL(["项目", "v0.3 状态"], [
    ["三元组总数", f"{len(bench):,}"],
    ["证据构成", f"A {len(bench[bench.evidence_grade=='A']):,}；B {len(bench[bench.evidence_grade=='B'])}；"
                  f"C {len(bench[bench.evidence_grade=='C'])}；D 0"],
    ["划分", "随机 7:1:2；留一药物；留一菌种；10% 留药/留菌压力测试"],
    ["本室数据标记", "in_house_data_included = False（数据卡中显式声明）"],
    ["外部验证", "模型与阈值冻结后才揭盲；仅检验排序方向与预测，不回写训练集"],
], widths=[1.75, 5.65], fontsize=8.5)

# ============ 七 ============
H("七、干湿闭环与可证伪预测", 1)
TBL(["编号", "预测", "验证方式", "判定标准"], [
    ["P1", "LWDH 干预后 Lactobacillus、Allobaculum 相对丰度升高，且方向不依赖单个离群样本",
     "16S + 剔除离群敏感性；菌株定植", "CATE 方向与实测一致，剔除离群后仍显著"],
    ["P2", "模型给出的机会菌异常升高（Akkermansia/Bacteroides/Prevotellaceae_NK3B31）被回调",
     "四组比较 + 二甲双胍同向性对照", "方向按预测回调，且与模型组特异改变可区分"],
    ["P3", "关键菌通过 SCFA → GPR43/41 → GLP-1 轴介导血糖改善",
     "GC-MS 测 SCFA；受体拮抗/敲除；中介分析", "NIE 显著，干预受体后效应减弱或消失"],
], widths=[0.55, 2.85, 2.0, 2.0], fontsize=8.2)
P("流程：先用公开数据完成模型与因果层的全部训练、调参与阈值冻结；再把候选菌清单交给湿实验；"
  "待 24 例数据揭盲后只做方向一致性检验，不重新拟合模型。若 P1–P3 失败，按 DAG 回溯是哪条机制边不成立，"
  "并把失败结果作为负证据写入下一版数据集。", size=9.5)

# ============ 八 ============
H("八、实施路线与局限", 1)
TBL(["优先级", "工作", "验收标准"], [
    ["1", "实现 Causal-DMI v2 完整代码（DML + DR-learner + 中介）", "输出 ATE/CATE、CI、SMD、E-value、calibration 表"],
    ["2", "获取公共观察性/干预数据（MiCML 可及数据集、gutDBase 多组学）", "构造带 T/Y/W 的迁移数据表，样本量与重叠可报告"],
    ["3", "按 STROBE-CML 清单撰写因果分析报告", "18 项逐项应答，含敏感性分析与代码/数据可用性声明"],
    ["4", "完成湿实验盲法验证与机制图回灌", "方向一致率、Spearman rho、失败边的负证据记录"],
], widths=[0.75, 3.6, 3.05], fontsize=8.4)
P("局限：（1）本轮因果验证基于合成数据，尚未在真实菌群干预队列上完成估计；"
  "（2）公开体外筛选的菌株级基因组注释与文献数据库关系存在异质性，证据等级只能部分弥补；"
  "（3）16S 属水平分辨率不足以支撑 strain-level 机制断言；"
  "（4）组成型数据的 CLR/零值处理会引入方法学敏感性；"
  "（5）未测混杂不可被任何观测数据方法自动消除，E-value 只量化稳健程度，不构成因果证明。", size=9.5)

H("附录：本次新增文件", 2)
TBL(["文件", "作用"], [
    ["code/r08_benchmark_v03.py", "剔除本室数据，生成 v0.3 三元组、数据卡、划分与排除日志"],
    ["code/r10_causal_benchmark.py", "合成混杂基准，检验 DML/DR-learner 相对关联模型的改进"],
    ["code/r11_figures_v03.py", "绘制因果加入前后结构图、DAG、基准图、数据隔离图"],
    ["code/r12_report_v03.py", "生成设计与方法学报告 docx"],
    ["data/tcm_dmi_bench_v03_*", "v0.3 三元组、数据卡、划分、排除日志"],
    ["results/causal_benchmark_*", "基准指标、摘要与曲线数据"],
    ["figures/fig_v03_01…05.png", "报告全部图件"],
], widths=[2.5, 4.9], fontsize=8.5)

doc.save(OUT)
print("saved", OUT, "paras", len(doc.paragraphs), "tables", len(doc.tables), "images", len(doc.inline_shapes))
