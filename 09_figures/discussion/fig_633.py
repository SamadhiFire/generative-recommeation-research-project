"""图6-9 两种跨文化解释功能在回答中的组合与在具体事实附近的出现情况。"""
from pathlib import Path
import sys
import csv
import warnings
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.3.3"
warnings.filterwarnings("error",message="Glyph .*missing.*")
mpl.rcParams.update({"font.family":["Times New Roman","SimSun"], "font.size":10.5,
                     "pdf.fonttype":42, "svg.fonttype":"path", "savefig.bbox":None})


def read_rows(name):
    with (DATA/name).open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


a = read_rows("图6-9a.csv")
b = read_rows("邻近范围复核.csv")
assert len(a) == len(b) == 4 and sum(int(t["回答数"]) for t in a) == 11493
assert [int(t["编号范围"]) for t in b] == list(range(4))
assert all(int(t["单元数"]) == 134236 for t in b)
fig=plt.figure(figsize=(7.5,4.45),dpi=180)
ax=fig.add_axes([0,0,1,1])
ax.axis("off")
ax.set(xlim=(0,540), ylim=(320.4,0))
ink="#17292b"


def put(x,y,s,ha="center",size=10.6,bold=False):
    ax.text(x,y,s,va="center",ha=ha,color=ink,fontsize=size,
            weight="bold" if bold else "regular",zorder=3)


panels=[
    ("（a）回应人才需求的回答中参照与提示的组合", "11,493 份回答",
     ["两者均未出现","仅有参照","仅有提示","两者兼有"],
     a, "回答数","占比",11493,50,"#6fbdb9","#316963"),
    ("（b）高具体度单元及其邻近范围内出现参照或提示的比例", "134,236 个单元",
     ["仅本单元","前后各 1 个编号","前后各 2 个编号","前后各 3 个编号"],
     b,"桥接或提示","单元占比",134236,20,"#ea8a49","#914519")]
for j,(title,den,labels,rows,count,rate,n,maximum,fill,edge) in enumerate(panels):
    y=160*j
    put(2,y+13,title,"left",11.6)
    put(532,y+13,den,"right",10.3)
    def X(value):
        return 107+410*value/maximum
    for tick in range(0,maximum+1,10 if not j else 5):
        ax.vlines(X(tick),y+30,y+130,colors="#cbd7d6" if tick else "#445755",lw=.52 if tick else .8)
        put(X(tick),y+143,str(tick)+"%",size=9.7)
    for i,row in enumerate(rows):
        cy=y+41+26*i
        val=float(row[rate])
        assert abs(val-int(row[count])*100/n)<1e-8
        put(97,cy,labels[i],"right")
        ax.barh(cy,X(val)-107,left=107,height=13.6,color=fill,edgecolor=edge,linewidth=.55,zorder=2.5)
        # 将数值直接放在条形末端，防止误读两个分母。
        ax.text(X(val)+5,cy,f"{val:.2f}%",ha="left",va="center",fontsize=10.8,
                color=ink,weight="bold",bbox=dict(fc="white",ec="none",pad=.34),zorder=4)
ax.hlines(158,6,533,colors="#a1afad",lw=.58)
fig.canvas.draw()
boxes=[]
for t in ax.texts:
    box=t.get_window_extent(fig.canvas.get_renderer())
    assert box.x0>0 and box.y0>0 and box.x1<fig.bbox.width and box.y1<fig.bbox.height,t.get_text()
    assert not any(box.overlaps(prev) for prev in boxes),t.get_text()
    boxes.append(box)
for ext in (["png","pdf","svg"] if "export" in sys.argv else ["png"]):
    fig.savefig("图6-9."+ext,dpi=600,facecolor="white")
plt.close(fig)
