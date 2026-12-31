"""图6-8  同一回答中两类语义单元的需求响应占比差。"""
from pathlib import Path
import csv
import sys
import warnings
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.3.2"
warnings.filterwarnings("error", message="Glyph .*missing.*")
with (DATA/"图6-8.csv").open(encoding="utf-8-sig") as fp:
    rows = list(csv.DictReader(fp))
assert sum(int(r["份数"]) for r in rows[1:]) == int(rows[0]["份数"]) == 1581
mpl.rcParams.update({"font.family":["Times New Roman","SimSun"],"font.size":10,
                     "pdf.fonttype":42,"svg.fonttype":"path","savefig.bbox":None})
fig = plt.figure(figsize=(7.5, 3.95), dpi=200)
ax = fig.add_axes([0,0,1,1])
ax.axis("off")
ax.set(xlim=(0,540), ylim=(284.4,0))
ink = "#17292b"
grid = "#d5dfde"
def text(x,y,label,ha="center",size=10,bold=False,back=False):
    ax.text(x,y,label,ha=ha,va="center",fontsize=size,color=ink,zorder=4,
            weight="bold" if bold else "normal",
            bbox=dict(facecolor="white",edgecolor="none",pad=.55) if back else None)

def point(x,y,direct):
    ax.plot(x,y,"o" if direct else "D",ms=6.1 if direct else 5.35,
            mec="#285957" if direct else "#c72d47",mew=.95 if direct else 1.2,
            mfc="#6fbdb9" if direct else "white",zorder=3)

point(145,13,True)
text(156,13,"同一回答内直接比较","left",10.45)
point(278,13,False)
text(289,13,"同一回答内按单元长度分组比较","left",10.45)
X = lambda val: 201+49*val
for tick in range(-2,7):
    ax.vlines(X(tick),27,237,colors=grid if tick else "#526563",lw=.52 if tick else .98)
    text(X(tick),248,str(tick).replace("-","−"))
for i,row in enumerate(rows):
    y = 48+42*i
    text(41,y-6,row["范围"] if i else "总体",size=10.55)
    text(41,y+7,"n = "+format(int(row["份数"]),","),size=9.15)
    for col,direct in [("差值",True),("相近长度差值",False)]:
        value=float(row[col])
        yy=y+(-8 if direct else 8)
        ax.plot([X(0),X(value)],[yy,yy],lw=1.3,color="#498a87" if direct else "#c72d47")
        point(X(value),yy,direct)
        text(X(value)+(7 if value>0 else -7),yy,format(value,"+.2f").replace("-","−"),
             "left" if value>0 else "right",10.35,i==0,True)
for i in range(6):
    ax.hlines(27+42*i,6,534,colors=grid if i in [2,3,4] else "#778b8a",lw=.5 if i in [2,3,4] else .7)
text(290,270,"需求响应占比差（含本城特色词项组减去未含组，百分点）",size=10.6)
fig.canvas.draw()
boxes=[]
for t in ax.texts:
    box=t.get_window_extent(fig.canvas.get_renderer())
    assert box.x0>0 and box.y0>0 and box.x1<fig.bbox.width and box.y1<fig.bbox.height
    assert not any(box.overlaps(prev) for prev in boxes), t.get_text()
    boxes.append(box)
for ext in (["png","pdf","svg"] if "export" in sys.argv else ["png"]):
    fig.savefig("图6-8."+ext,dpi=600,facecolor="white")
plt.close(fig)
