from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.3.1"
import sys,csv,warnings
import numpy as np
from decimal import Decimal, ROUND_HALF_UP
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle





warnings.filterwarnings('error',message='Glyph .*missing.*')
rows=list(csv.reader(open(DATA/'图6-7.csv',encoding='utf-8-sig')))[1:]
C=list(dict.fromkeys(r[0]for r in rows)); A=list(dict.fromkeys(r[1] for r in rows))
D={(r[0],r[1]):list(map(float,r[2:])) for r in rows}
assert len(D)==209 and len(C)==19 and len(A)==11
assert np.isfinite(list(D.values())).all() and np.abs(list(D.values())).max()<=80
annotated={pair for pair,v in D.items() if max(map(abs,v))>=20}
mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':9,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False})
for bw in [False]:
 f=plt.figure(figsize=(7.5,5.85),dpi=200);g=f.add_axes([0,0,1,1]);g.axis('off');g.set_xlim(0,540);g.set_ylim(421.2,0)
 def put(x,y,t,sz,ha='center',bold=False):
  return g.text(x,y,t,va='center',ha=ha,fontsize=sz,fontfamily='Times New Roman' if t.replace('−','-').isascii()else 'SimSun',weight='bold' if bold else 'normal',color='#131313' if bw else '#142725')
 def tint(v):
  target=np.array(mpl.colors.to_rgb(('#a4a4a4'if v<0 else '#bcbcbc')if bw else ('#c72d47' if v<0 else '#6fbdb9')))
  return 1-(1-target)*(abs(v)/80)**.72*(.69 if v<0 and not bw else 1)
 def cell(x,y,w,h,v):
  g.add_patch(Rectangle((x,y),w,h,facecolor=tint(v),edgecolor='#c6c6c6' if bw else '#c0cecb',lw=.28))
 w=25.8;h=13.72;left=44.5
 for k,top in enumerate([0,194]):
  yt=top+36
  put(270,top+9,['（a）入选率差值','（b）优先推荐率差值'][k],11.2)
  for j,c in enumerate(C):
   put(left+(j+.5)*w,top+26.5,c,8.45)
  for i,a in enumerate(A):
   y=yt+i*h
   put(left-4,y+h*.5,a,9.1,'right')
   for j,c in enumerate(C):
    x=left+j*w;v=D[c,a][k]
    cell(x,y,w,h,v)
    if (c,a) in annotated or 'full' in sys.argv:
     label = format(Decimal(str(round(v,9))).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP),'+.1f').replace('-','−') if abs(v)>.05 else '0'
     put(x+w*.5,y+h*.5,label,8.7,bold=abs(v)>=20)
 for i,v in enumerate(range(-80,81,20)):
  cell(143+i*28,394,28,8,v)
  put(157+i*28,410,format(v,'+d').replace('-','−') if v else '0',8.5)
 put(136,398,'降低',9,'right');put(411,398,'提高',9)
 put(532,398,'单位为百分点',8.6,'right')
 f.canvas.draw()
 boxes=[]
 for t in g.texts:
  b=t.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,t.get_text()
  for p,q in boxes:assert not b.overlaps(p),(q,t.get_text())
  boxes.append((b,t.get_text()))
 name='图6-7'+('_完整数值' if 'full' in sys.argv else '')+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'export' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
