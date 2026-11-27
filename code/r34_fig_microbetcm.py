"""报告新增图：MicrobeTCM 静态 JSON 获取流程与解析规模。"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
BLUE, TEAL, GREEN, AMBER, GRAY = "#2C7FB8", "#2A9D8F", "#31A354", "#E08A1E", "#6B7A8C"

fig = plt.figure(figsize=(13, 6.2), dpi=200)
gs = fig.add_gridspec(1, 2, width_ratios=[1.35, 1], wspace=0.25)

ax = fig.add_subplot(gs[0, 0])
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
ax.set_title("MicrobeTCM 数据获取路径（无需下载接口）", fontsize=12, fontweight="bold")

def box(y, text, fc, ec, fs=9.2):
    ax.add_patch(FancyBboxPatch((5, y), 88, 13, boxstyle="round,pad=0.4,rounding_size=1.4",
                                facecolor=fc, edgecolor=ec, lw=1.3))
    ax.text(49, y + 6.5, text, ha="center", va="center", fontsize=fs, color="#1F2D3D")

def arrow(y1, y2):
    ax.add_patch(FancyArrowPatch((49, y1), (49, y2), arrowstyle="-|>", mutation_scale=14,
                                 color=GRAY, lw=1.6))

box(84, "浏览页 /microbetcm/browse（前端 Vue 单页应用）", "#DDEBF7", BLUE)
arrow(84, 75)
box(66, "前端 JS 暴露静态 JSON 路径：static/AllData.json 等", "#FFF2D6", AMBER)
arrow(66, 57)
box(48, "直接 HTTP GET 全量文件（登录/接口均不需要）", "#E2EFDA", GREEN)
arrow(48, 39)
box(30, "解析药物 / 微生物 / 关联三类规范表", "#DDEBF7", BLUE)
arrow(30, 21)
box(12, "纳入基准集 v1.1 B 级证据层（本室数据 0 条）", "#E4DFEC", "#8064A2", fs=9.5)
ax.text(49, 3, "说明：/api/index/download 返回 404，静态 JSON 是站点自身 browse 页读取的数据源",
        ha="center", fontsize=8.6, color="#7B5B2B")

ax2 = fig.add_subplot(gs[0, 1])
labels = ["药物实体", "微生物实体", "LWDH 公开关联", "唯一药物-菌配对",
          "预测层关联行", "验证层关联行"]
vals = [2786, 825, 534, 379753, 563555, 577954]
colors = [BLUE, TEAL, GREEN, AMBER, "#CB4B45", BLUE]
bars = ax2.barh(labels[::-1], vals[::-1], color=colors[::-1], height=0.62)
ax2.set_xscale("log")
ax2.set_xlim(100, 2_000_000)
ax2.set_xlabel("记录数（对数刻度）", fontsize=9)
ax2.set_title("解析后数据规模", fontsize=12, fontweight="bold")
for b, v in zip(bars, vals[::-1]):
    ax2.text(v * 1.15, b.get_y() + b.get_height() / 2, f"{v:,}", va="center", fontsize=8.6)
ax2.grid(axis="x", alpha=0.25, linestyle="--")
ax2.tick_params(axis="y", labelsize=9)
for s in ["top", "right"]:
    ax2.spines[s].set_visible(False)

fig.savefig(FIG / "v1_fig08_microbetcm.png", bbox_inches="tight", facecolor="white")
print("saved", FIG / "v1_fig08_microbetcm.png")
