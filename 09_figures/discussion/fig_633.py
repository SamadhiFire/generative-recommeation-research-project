from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.3.3"
import sys,csv,warnings
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt





warnings.filterwarnings('error',message='Glyph .*missing.*')
def data(fn):return list(csv.reader(open(DATA/(fn+'.csv'),encoding='utf-8-sig')))[1:]
a=data('图6-9a');b=data('邻近范围复核')
assert len(a)==len(b)==4 and sum(int(r[1]) for r in a)==11493
assert all(int(r[1])==134236 for r in b)
from matplotlib.patches import Rectangle
mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':9,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False})
for bw in [False]:
 f=plt.figure(figsize=(7.5,5.25),dpi=200)
 g=f.add_axes([0,0,1,1]);g.axis('off');g.set_xlim(0,540);g.set_ylim(378,0)
 ink='#141414' if bw else '#172b2a'
 faint='#c6c6c6' if bw else '#ccd7d5'
 dark='#555555' if bw else '#536562'
 def put(x,y,s,size=9.3,ha='center',bold=False):
  latin=all(ord(z)<128 or z=='−' for z in s)
  return g.text(x,y,s,va='center',ha=ha,size=size,color=ink,fontfamily='Times New Roman' if latin else 'SimSun',weight='bold' if bold and latin else 'regular',bbox=dict(facecolor='white',edgecolor='none',pad=.3))
 for j,(desc,n,labels,mx) in enumerate([
 ('（a）回应迁移决策需求的回答中参照与提示的组合','11,493 份回答',['两者均无','仅有参照','仅有提示','两者兼有'],50),
 ('（b）不同查找范围内出现参照或提示的高具体度单元占比','134,236 个单元',['仅本单元','前后各 1 个编号','前后各 2 个编号','前后各 3 个编号'],20)]):
  dy=j*192
  put(12,dy+12,desc,11.7,'left');put(528,dy+12,n,10.5,'right')
  X=lambda v:100+v/mx*306
  for tick in range(0,mx+1,10 if j==0 else 5):
   g.plot([X(tick)]*2,[dy+39,dy+156],color=faint if tick else dark,lw=.5,zorder=0)
   put(X(tick),dy+168,str(tick),10)
  g.plot([100,406],[dy+156]*2,color=dark,lw=.7)
  put(253,dy+31,'占比（%）',9.8)
  put(454,dy+31,['回答数','单元数'][j],9.8);put(512,dy+31,'占比',9.8)
  for i,t in enumerate(labels):
   y=dy+54+29*i
   h=int(a[i][1] if not j else b[i][5]);v=float(a[i][2] if not j else b[i][6])
   assert abs(h/(11493 if not j else 134236)*100-v)<1e-8
   put(91,y,t,10.5,'right')
   g.add_patch(Rectangle((100,y-7.8),X(v)-100,15.6,facecolor=['#6fbdb9','#ea8a49'][j],edgecolor=['#2d6764','#944714'][j],lw=.6))
   put(454,y,f'{h:,}',10.5);put(512,y,f'{v:.2f}%',10.6,bold=True)
 f.canvas.draw()
 boxes=[]
 for t in g.texts:
  b=t.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,t.get_text()
  for p,q in boxes:assert not b.overlaps(p),(q,t.get_text())
  boxes.append((b,t.get_text()))
 name='r633fig'+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'export' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
