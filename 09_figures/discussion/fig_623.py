from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.2.3"

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import sys,warnings,csv




warnings.filterwarnings('error',message='Glyph .*missing.*')
data=list(csv.reader(open(DATA/'图6-6.csv',encoding='utf-8-sig')))[1:]
assert all(sorted(int(r[i])for r in data)==list(range(1,11))for i in range(1,4))
for bw in (False,):
 ink='#181818' if bw else '#172c2a'
 rule='#555555' if bw else '#3d5553'
 mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':10,'text.color':ink,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False,'axes.unicode_minus':False})
 f=plt.figure(figsize=(7.28,4.64));g=f.add_axes([0,0,1,1]);g.axis('off')
 g.set_xlim(0,524.16);g.set_ylim(334.08,0)
 def text(x,y,s,size=10.8,**kw):
  return g.text(x,y,s,va='center',ha=kw.pop('ha','center'),size=size,fontfamily='Times New Roman'if s.isascii() or '−' in s else 'SimSun',color=kw.pop("color",ink),**kw)
 def line(x,z,y,w,d):
  col={1:'#111111'if bw else '#6fbdb9',-1:'#262626'if bw else '#c72d47',0:'#999999'}[d]
  lw={1:2,-1:1.55,0:.95}[d]
  style={1:'-',-1:(0,(4.4,2.3)),0:'-'}[d]
  seg,=g.plot([x,z],[y,w],lw=lw,c=col,ls=style,solid_capstyle='butt',zorder=2 if d!=1 else 3)
  if d==1:seg.set_path_effects([pe.Stroke(linewidth=4.4,foreground='white'),pe.Normal()])
  if d:
   g.plot([z],[w],marker='^'if d==1 else 'v',ms=5.8,mec=ink if bw else ('#316763'if d==1 else '#972038'),mew=.6,mfc=('white'if d==1 else ink) if bw else col,linestyle='none',zorder=4)
  else:g.plot([z],[w],marker='o',ms=3.7,color=col,linestyle='none',zorder=4)
 for x,d,s in [(105,1,'位次上升'),(220,-1,'位次下降'),(335,0,'位次不变')]:
  line(x,x+27,15,15,d);text(x+36,15,s,10,ha='left')
 xs=[69,258,450]
 for x,t in zip(xs,['调查公布名次','回答转述名次','最终推荐位次']):text(x,44,t,11.6)
 exact=sum(int(a)==int(b) for c,a,b,z,d in data)
 changed=sum(int(b)!=int(z) for c,a,b,z,d in data)
 assert exact==len(data)==10 and changed==7
 text(164,44,f'{exact} 城同序',10,color='#465754')
 text(354,44,f'{changed} 城变动',10,color='#465754')
 for y,lw in [(29,.9),(58,.56),(327,.95)]:g.plot([6,518],[y,y],lw=lw,c=rule)
 def pos(i):return 73+26.6*(i-1)
 for c,a,b,z,d in data:
  a,b,z,d=map(int,(a,b,z,d))
  assert a==b and b-z==d
  for x,i in zip(xs,[a,b,z]):
   text(x-7,pos(i),str(i),11.6,ha='right')
   text(x+1,pos(i),c,11.1,ha='left')
   if x==xs[-1] and d: text(x+37,pos(i),('+' if d>0 else '−')+str(abs(d)),10.3,ha='left')
  g.plot([xs[0]+36,xs[1]-34],[pos(a)]*2,lw=.75,color='#b3bdbb',zorder=1)
  line(xs[1]+36,xs[2]-34,pos(b),pos(z),(d>0)-(d<0))
 f.canvas.draw()
 boxes=[]
 for t in g.texts:
  b=t.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,t.get_text()
  for k,m in boxes:assert not b.overlaps(k),(m,t.get_text())
  boxes.append((b,t.get_text()))
 name='图6-6'+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'export' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
