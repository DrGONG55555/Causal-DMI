#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三个临床队列外部一致性核查图（中文论文专用，不覆盖任务3的g05两队列图）。"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(r"D:/project/菌药互作+六味地黄丸/分析结果/任务3_干湿结合研究方案/figures_v2")
BLUE="#2E5C8A"; ORANGE="#D97736"; GREEN="#2E8B6B"; GRAY="#6B7280"

fig, ax = plt.subplots(figsize=(12.5, 8.0))
ax.set_xlim(0,12.5); ax.set_ylim(0,8.0); ax.axis("off")
ax.text(6.25,7.7,"三个临床公开队列的外部一致性核查",ha="center",fontsize=16,fontweight="bold",color=BLUE)
ax.text(6.25,7.35,"均为已发表论文的文献一致性核查，非重分析；不参与模型拟合、不回写模型",ha="center",fontsize=10,color=GRAY)

def card(x,y,w,h,title,lines,fc,ec):
    p=FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.08",linewidth=1.6,edgecolor=ec,facecolor=fc)
    ax.add_patch(p)
    ax.text(x+w/2,y+h-0.28,title,ha="center",fontsize=11.5,fontweight="bold",color=ec)
    ax.text(x+0.18,y+h-0.62,"\n".join(lines),ha="left",va="top",fontsize=9.2,color="#333333",linespacing=1.5)

# 左：模型输出
card(0.25,2.4,3.0,4.4,"模型冻结后输出",[
 "二甲双胍：",
 "  高抑制 P. merdae / P. distasonis",
 "  Odoribacter / L. paracasei",
 "  低抑制 A. muciniphila / B. vulgatus",
 "",
 "六味地黄丸：",
 "  关联 Top15：Lactobacillus #1",
 "  Bacteroides #4 / Akkermansia #6",
 "  Allobaculum #13",
 "",
 "按 |ATE| 净效应权重排序",
],"#EAF1F8",BLUE)

# 右：三队列
card(3.75,5.15,8.5,1.65,"队列1  Elbere 2020  |  ENA PRJEB39500  |  18 应答 / 28 无应答",[
 "应答=3个月 HbA1c 降≥1%；应答者基线 Enterococcus faecium、Lactococcus lactis、Odoribacter、Dialister 富集（VIP，非FDR）；NR 的 Prevotella copri FDR=0.01",
 "模型映射：Top 预测的 P. distasonis、O. splanchnicus、L. paracasei、B. adolescentis 与乳酸菌相关菌/Odoribacter 方向一致 → 支持",
],"#FDF0E6",ORANGE)

card(3.75,3.25,8.5,1.65,"队列2  APSB 2025  |  SRA PRJNA806510  |  36 例（18 应答 / 18 无应答）",[
 "二甲双胍单药3个月；无应答者 Phocaeicola vulgatus 高 11.96 倍（q<0.1）；A. muciniphila 两组无差异",
 "模型映射：对 B. vulgatus（=P. vulgatus）抑制概率0.000、rank 21/33（低抑制端），与“持续增多对应疗效差”一致 → 支持；A. muciniphila 中性",
],"#EAF1F8",BLUE)

card(3.75,1.35,8.5,1.65,"队列3  宋德超 2025  |  六味地黄胶囊 T2DM 阴虚证 RCT  |  30/30 例",[
 "观察组加六味地黄胶囊、对照组加模拟剂，均含二甲双胍，4周；Coprococcus 3、Faecalibaculum、Dubosiella 等上升，Sphingomonas、Ruminiclostridium 等下降（P<0.05）",
 "模型映射：10差异菌属中8可匹配，上升菌中位 #50 vs 下降菌 #200，U=0，单尾 p=0.0179；无一进 Top15 → 方向趋势弱支持（联合用药，非同构）",
],"#E8F5EF",GREEN)

# 箭头
for y in [5.98,4.08,2.18]:
    ax.add_patch(FancyArrowPatch((3.25,y),(3.75,y),arrowstyle="-|>",mutation_scale=14,linewidth=1.6,color=GRAY))

ax.text(6.25,0.75,"共同边界：无个体水平丰度矩阵 → 不能重分析；L. rhamnosus 与疗效的直接相关原文均未报告 → 仅为预注册假设；GSE205815 为小鼠肺 scRNA-seq，已排除",
        ha="center",fontsize=9.2,color=ORANGE)
ax.text(6.25,0.35,"证据强度：队列1/2 方向一致性支持；队列3 关联先验方向趋势弱支持；三者均非确证",ha="center",fontsize=9.2,color=GRAY)

plt.tight_layout()
p=OUT/"g09_three_cohorts.png"
fig.savefig(p,dpi=200,bbox_inches="tight",facecolor="white")
plt.close(fig)
print("SAVED",p)
