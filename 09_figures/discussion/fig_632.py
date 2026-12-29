from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.3.2"
import sys,csv,warnings
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt





warnings.filterwarnings('error',message='Glyph .*missing.*')
data=list(csv.reader(open(DATA/'图6-8.csv',encoding='utf-8-sig')))[1:]
assert sum(int(r[1]) for r in data[1:])==int(data[0][1])==1581
mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':9,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False})
for bw in [False]:
 f=plt.figure(figsize=(7.5,4.75),dpi=200)
 g=f.add_axes([0,0,1,1]);g.axis('off');g.set_xlim(0,540);g.set_ylim(342,0)
 ink='#141414' if bw else '#172b2a'
 faint='#c6c6c6' if bw else '#ccd7d5'
 dark='#555555' if bw else '#536562'
 def put(x,y,s,size=9.3,ha='center',bold=False):
  latin=all(ord(z)<128 or z=='−' for z in s)
  return g.text(x,y,s,va='center',ha=ha,size=size,color=ink,fontfamily='Times New Roman' if latin else 'SimSun',weight='bold' if bold and latin else 'regular',bbox=dict(facecolor='white',edgecolor='none',pad=.25))
 def mark(x,y,k):
  col=['#141414','#141414'] if bw else ['#285953','#c72d47']
  fc=('#141414' if bw else '#6fbdb9') if k==0 else 'white'
  g.plot(x,y,marker='o' if k==0 else 'D',mec=col[k],mew=.95 if k==0 else 1.2,ms=6.3 if k==0 else 5.8,mfc=fc,zorder=4,ls='none')
 for i,s in enumerate(['同一回答内直接比较','同一回答内按单元长度分组比较']):
  xx=[111,267][i];mark(xx,13,i);put(xx+10,13,s,10.7,'left')
 X=lambda x:77+(x+2)*34
 def line(x,x2,y,y2,col=dark,lw=.7):
  g.plot([x,x2],[y,y2],lw=lw,color=col,zorder=0)
 line(5,535,30,30)
 put(34,50,'样本',10.4)
 put(213,50,'需求响应占比差（百分点）',10.6)
 put(448,42,'需求响应占比（%）',10.3)
 put(404,59,'含特色词项',9.5)
 put(492,59,'未含特色词项',9.5)
 line(369,527,50,50,faint,.55)
 line(5,535,70,70)
 for i in range(-2,7):
  line(X(i),X(i),70,314,dark if i==0 else faint,1.0 if i==0 else .45)
  put(X(i),327,str(i).replace('-','−'),10)
 for i,r in enumerate(data):
  y=94+49*i
  put(34,y-6,'总体' if i==0 else r[0],10.4,'center',i==0)
  put(34,y+8,'n = '+r[1],9)
  for j in [0,1]:
   v,w,delta=map(float,r[2+j*3:5+j*3])
   assert abs(v-w-delta)<1e-9
   yp=y+(2*j-1)*9.3
   line(X(0),X(delta),yp,yp,'#57817e' if j==0 else '#b46b76',1.4)
   mark(X(delta),yp,j)
   put(X(delta)+(7 if delta>=0 else -7),yp,f'{delta:+.2f}'.replace('-','−'),10.4,'left' if delta>=0 else 'right',i==0)
   for xx,value in [(404,v),(492,w)]:
    mark(xx-22,yp,j)
    put(xx+6,yp,f'{value:.2f}',10.7,bold=i==0)
  line(5,535,y+24,y+24,dark if i in (0,4) else faint,.72 if i in (0,4) else .48)
 f.canvas.draw()
 boxes=[]
 for t in g.texts:
  b=t.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,t.get_text()
  for p,q in boxes:assert not b.overlaps(p),(q,t.get_text())
  boxes.append((b,t.get_text()))
 name='r632fig'+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'export' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
