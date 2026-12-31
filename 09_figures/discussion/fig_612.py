"""图6-2。运行后在 build 输出600 dpi PNG，--final 同时导出PDF和SVG。"""
from pathlib import Path
import sys, warnings
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[2]
out = root / "build"
out.mkdir(exist_ok=True)
warnings.filterwarnings("error", message="Glyph .*missing.*")
g = pd.read_csv(root / "08_discussion/6.1.2/图6-2.csv")
A, B = g.沪京深穗份额.to_numpy(), g.各题领先四城份额.to_numpy()
labels = g.需求.tolist()
C = g.columns[6:].tolist()
X = g[C].to_numpy(dtype=int)
ix = C.index
assert X.shape == (10, 19) and (X.sum(axis=1) == g.前五总次数).all()
assert X.min() >= 0 and X.max() <= 96
np.testing.assert_allclose(np.sort(X,axis=1)[:,-4:].sum(axis=1)*100/X.sum(axis=1), B)
np.testing.assert_allclose(g[["上海","北京","广州","深圳"]].sum(axis=1)*100/X.sum(axis=1), A)
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import fontManager
available = {f.name for f in fontManager.ttflist}
cn = next(name for name in ("SimSun","Noto Serif CJK SC","Source Han Serif SC","Microsoft YaHei","SimHei","Noto Sans CJK SC") if name in available)
en = "Times New Roman" if "Times New Roman" in available else "DejaVu Serif"
ink='#182A39';teal='#6fbdb9';red='#c72d47'; grid='#dbe3e7'
mpl.rcParams.update({'font.family':[en,cn],'font.size':9.5,'text.color':ink,'axes.labelcolor':ink,'axes.edgecolor':'#546375','axes.linewidth':.65,'xtick.color':ink,'ytick.color':ink,'xtick.direction':'out','ytick.direction':'out','axes.grid':False,'axes.spines.top':False,'axes.spines.right':False,'xtick.top':False,'ytick.right':False,'xtick.labelsize':9,'ytick.labelsize':9,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False,'axes.unicode_minus':False,'axes.labelsize':9.5})
def finish(fig,name):
    fig.canvas.draw()
    bounds = []
    for label in fig.findobj(mpl.text.Text):
        if not label.get_visible() or not label.get_text().strip():
            continue
        bb = label.get_window_extent(fig.canvas.get_renderer())
        assert bb.x0 >= 0 and bb.y0 >= 0 and bb.x1 < fig.bbox.width and bb.y1 < fig.bbox.height, label.get_text()
        for earlier, title in bounds:
            assert not bb.overlaps(earlier), (label.get_text(),title)
        bounds.append((bb,label.get_text()))
    for extension in (["png","pdf","svg"] if "--final" in sys.argv else ["png"]):
        fig.savefig(out/(name+"."+extension),dpi=600,facecolor="white")
    plt.close(fig)
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
fig=plt.figure(figsize=(6.7,4.14),dpi=150)
a=fig.add_axes([.099,.103,.366,.665]);b=fig.add_axes([.506,.103,.485,.665])
orange='#ea8a49'
fig.text(.240,.955,'（a）两组城市的优先推荐份额（%）',fontsize=9.5,ha='center',va='center')
fig.text(.744,.955,'（b）代表性城市进入前五位的次数',fontsize=9.5,ha='center',va='center')
a.set(xlim=(39,91),ylim=(9.5,-.5),yticks=np.arange(10),yticklabels=labels,xticks=np.arange(40,91,10))
a.set_axisbelow(True);a.grid(axis='x',color=grid,lw=.45);a.tick_params(axis='x',length=2.4,pad=3);a.tick_params(axis='y',length=0,pad=4);a.spines['left'].set_visible(False)
for i,(x,y) in enumerate(zip(A,B)):
 if i:a.axhline(i-.5,lw=.6 if i==1 else .36,color='#6a8288' if i==1 else grid,ls='--'if i==1 else '-',zorder=0)
 if abs(x-y)<4:
  a.plot([x,y],[i-.181,i+.181],color='#536770',lw=.8,zorder=1)
  delta=.181
 else:
  a.plot([x,y],[i,i],color='#536770',lw=.9,zorder=1);delta=0
 a.plot(x,i-delta,'o',color=teal,ms=5.3,mec=ink,mew=.6,label='固定四城（沪京深穗）'if not i else None,zorder=3)
 a.plot(y,i+delta,'D',color=orange,ms=4.6,mec=ink,mew=.6,label='各题进入前五位次数最多的四城'if not i else None,zorder=3)
 for val,align,off in [(x,'right',-1.65),(y,'left',1.65)]:
  a.text(val+off,i,f'{val:.1f}',ha=align,va='center',fontsize=8.55,bbox=dict(facecolor='white',pad=.36,edgecolor='none'))
a.legend(loc='center',bbox_to_anchor=(.415,1.172),frameon=False,ncol=1,labelspacing=.38,handlelength=1.1,handletextpad=.26,columnspacing=.9,fontsize=8.75)
cities='上海 北京 深圳 广州 厦门 杭州 成都 南京 西安'.split()
assert all({C[j]for j in np.argsort(-row)[:4]}<=set(cities)for row in X)
cm=LinearSegmentedColormap.from_list('counts',[(0,'#ffffff'),(.30,'#ede29f'),(.62,'#b4cda5'),(1,teal)])
im=b.imshow(X[:,[ix(c)for c in cities]],vmin=0,vmax=96,cmap=cm,interpolation='none',aspect='auto')
b.set(xticks=range(9),xticklabels=cities,yticks=[])
b.xaxis.tick_top();b.tick_params(axis='x',pad=4,length=0,labelsize=8.45)
for s in b.spines.values():s.set_visible(False)
for i,row in enumerate(X):
 top=np.flatnonzero(row>=np.sort(row)[-4])
 assert set(C[k]for k in top)<=set(cities)
 assert len(top)==(5 if labels[i]=='经济' else 4)
 for j,c in enumerate(cities):
  h=ix(c)
  b.add_patch(Rectangle((j-.5,i-.5),1,1,ec='#c7d4cd',fc='none',lw=.34))
  if h in top:b.add_patch(Rectangle((j-.46,i-.45),.92,.9,ec=ink,fc='none',lw=.75))
  b.text(j,i,str(row[h]),ha='center',va='center',fontfamily=en,fontsize=8.85,fontweight='bold'if h in top else 'normal')
b.axhline(.5,color='#6a8288',lw=.7,ls='--')
b.axvline(3.5,color='#6a8288',lw=.6)
cb=fig.add_axes([.543,.871,.165,.018]);fig.colorbar(im,cax=cb,orientation='horizontal',ticks=[])
cb.text(-.072,.5,'0',transform=cb.transAxes,ha='right',va='center',fontsize=8.5)
cb.text(1.072,.5,'96',transform=cb.transAxes,ha='left',va='center',fontsize=8.5)
fig.add_artist(Rectangle((.77,.865),.022,.032,fc='white',ec=ink,lw=.82,transform=fig.transFigure))
fig.text(.8,.881,'各题领先四城（含并列）',fontsize=8.15,fontfamily=cn,color=ink,ha='left',va='center',zorder=10,clip_on=False)
finish(fig,'图6-2')
