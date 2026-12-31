"""图6-12 同一门户内的页面重合与南京教育回答所列的高校网页。"""
from pathlib import Path
import csv
import sys
import warnings
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.4.3"
warnings.filterwarnings("error",message="Glyph .*missing.*")
mpl.rcParams.update({"font.family":["Times New Roman","SimSun"],"font.size":10.5,
                     "hatch.linewidth":.45,"pdf.fonttype":42,"svg.fonttype":"path",
                     "savefig.bbox":None})


def rows(file):
    with (DATA/file).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


a = rows("门户网址重合汇总.csv")
b = rows("图6-12b.csv")
assert a[0]["城市"] == "合计" and len(a) == 7 and len(b) == 2
for field in ("回答对数","共用网址","未共用网址"):
    assert int(a[0][field]) == sum(int(r[field]) for r in a[1:])
assert int(a[0]["回答对数"]) == 256
assert all(sum(int(r[k]) for k in ("两者均列","仅推荐列出","仅评价列出","均未列出"))==49 for r in b)
W,H=146/25.4*72,365
fig=plt.figure(figsize=(W/72,H/72),dpi=180)
ax=fig.add_axes([0,0,1,1])
ax.axis("off")
ax.set(xlim=(0,W),ylim=(H,0))
ink="#17292b"
teal="#6fbdb9"
orange="#ea8a49"


def text(x,y,label,ha="center",size=10.3,bold=False):
    ax.text(x,y,label,ha=ha,va="center",fontsize=size,color=ink,zorder=5,
            weight="bold" if bold else "regular",
            bbox=dict(fc="white",ec="none",pad=.3))


def bar(x,y,w,fill,h=11,pattern=""):
    if w>0:
        ax.add_patch(Rectangle((x,y-h/2),w,h,facecolor=fill,edgecolor="#3b504f",
                               lw=.52,hatch=pattern,zorder=3))


text(W/2,10,"（a）两类回答均列出同一城市门户时，未共用具体网址的比例",size=11.2)
x0,x1=52,302
for tick in range(0,101,25):
    x=x0+(x1-x0)*tick/100
    ax.vlines(x,37,185,colors="#cbd7d6" if tick else "#475b5a",lw=.5)
    text(x,27,str(tick)+"%",size=9.25)
text(363,27,"未共用 / 合计",size=9.5)
for j,r in enumerate(a):
    n=int(r["回答对数"])
    diff=int(r["未共用网址"])
    assert diff+int(r["共用网址"])==n
    y=46+21*j+(3 if j else 0)
    text(39,y,r["城市"],"right")
    width=(x1-x0)*diff/n
    bar(x0,y,width,teal,12)
    text(x0+width+4,y,f"{diff/n:.1%}","left",10.1,j==0)
    text(363,y,f"{diff} / {n}",size=10.45,bold=j==0)
ax.hlines([57,194],5,W-5,colors=["#c4cece","#8ba3a0"],lw=.6)
text(W/2,210,"（b）南京教育回答中列出两校网页的份数（每类49份）",size=11.2)
for x,c,label,hatch in [(105,orange,"开放式推荐","///"),(212,teal,"指定城市评价","")]:
    bar(x,230,14,c,9,hatch)
    text(x+20,230,label,"left",10.25)
x0,x1=103,390
for tick in range(0,41,10):
    x=x0+(x1-x0)*tick/40
    ax.vlines(x,244,338,colors="#cbd7d6" if tick else "#475b5a",lw=.5)
    text(x,350,str(tick),size=9.75)
for j,(label,r) in enumerate(zip(["两校主域及子域","其中，国际教育\n相关学院网站"],b[::-1])):
    y=265+49*j
    text(93,y,label,"right",10.3)
    for col,dy,c,hatch in [("开放式推荐",-8,orange,"///"),("指定城市评价",8,teal,"")]:
        n=int(r[col])
        width=(x1-x0)*n/40
        bar(x0,y+dy,width,c,12,hatch)
        text(x0+width+5,y+dy,str(n),"left",10.5,True)
fig.canvas.draw()
boxes=[]
for t in ax.texts:
    box=t.get_window_extent(fig.canvas.get_renderer())
    assert box.x0>0 and box.y0>0 and box.x1<fig.bbox.width and box.y1<fig.bbox.height,t.get_text()
    assert not any(box.overlaps(prev) for prev in boxes), t.get_text()
    boxes.append(box)
for ext in (["png","pdf","svg"] if "export" in sys.argv else ["png"]):
    fig.savefig("图6-12."+ext,dpi=600,facecolor="white")
plt.close(fig)
