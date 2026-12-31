"""图6-3。默认输出600 dpi PNG，--final 同时导出 PDF 和 SVG。"""
from pathlib import Path
import sys
import warnings
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import fontManager
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[2]
out = root / "build"
out.mkdir(exist_ok=True)
warnings.filterwarnings("error", message="Glyph .*missing.*")
g = pd.read_csv(root / "08_discussion/6.1.3/图6-3.csv")
metrics = ["入选率", "优先推荐率"]
vals = g[[m + "相关系数" for m in metrics]].to_numpy()
assert vals.shape == (9, 2) and g.城市数.eq(19).all() and g.需求.is_unique
assert (vals >= -.30).all() and (vals <= .60).all()
available = {f.name for f in fontManager.ttflist}
cn = next(n for n in ("SimSun", "Noto Serif CJK SC", "Source Han Serif SC",
                      "Microsoft YaHei", "SimHei", "Noto Sans CJK SC") if n in available)
en = "Times New Roman" if "Times New Roman" in available else "DejaVu Serif"
ink, grid = "#182A39", "#dbe3e7"
mpl.rcParams.update({"font.family": [en, cn], "font.size": 10, "text.color": ink,
                     "axes.labelcolor": ink, "xtick.color": ink, "pdf.fonttype": 42,
                     "svg.fonttype": "path", "savefig.bbox": None})
fig = plt.figure(figsize=(6.7, 4.03), facecolor="white")
ax = fig.add_axes([.144, .147, .504, .838])
ax.set(xlim=(-.32, .62), ylim=(8.55, -1.58), yticks=[])
for spine in ax.spines.values():
    spine.set_visible(False)
ticks = np.arange(-3, 7) / 10
ax.set_xticks(ticks, ["0" if v == 0 else f"{v:.1f}".replace("-", "−") for v in ticks])
ax.tick_params(axis="x", length=0, pad=5, labelsize=9.5)
ax.set_xlabel("斯皮尔曼秩相关系数（ρ）", labelpad=5)
for j in range(8):
    ax.plot([-.57, 1.26], [j+.5]*2, clip_on=False, color=grid, lw=.52)
for x in ticks:
    ax.plot([x, x], [-.5, 8.5], color=ink if x == 0 else grid,
            lw=.95 if x == 0 else .5)
for y in [-1.56, -.5, 8.5]:
    ax.plot([-.57, 1.26], [y]*2, clip_on=False, color=ink, lw=.65 if y == -.5 else .9)
def label(x, y, text, **kw):
    ax.text(x, y, text, ha="center", va="center", clip_on=False, **kw)

label(-.448, -1.04, "信息需求")
label(.15, -1.04, "与整体评价中主题提及率的相关性")
for j, topic in enumerate(g.需求):
    label(-.448, j, topic)
for k, (color, marker, x) in enumerate([("#6fbdb9", "o", .79), ("#ea8a49", "D", 1.11)]):
    def point(xp, yp):
        ax.plot(xp, yp, marker=marker, ls="none", ms=6 if k == 0 else 5.4,
                mfc=color, mec=ink, mew=.68, clip_on=False)
    point(x-.105 if k == 0 else x-.138, -1.04)
    label(x+.025, -1.04, metrics[k])
    point(vals[:, k], np.arange(9)+(-.17 if k == 0 else .17))
    for j, v in enumerate(vals[:, k]):
        label(x, j, f"{v:.3f}".replace("-", "−"), fontsize=10.2)
for ext in (["png", "pdf", "svg"] if "--final" in sys.argv else ["png"]):
    fig.savefig(out / ("图6-3." + ext), dpi=600, facecolor="white")
