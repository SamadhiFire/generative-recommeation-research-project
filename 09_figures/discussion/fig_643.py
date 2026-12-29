from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.4.3"
from pathlib import Path
import csv,sys,warnings

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle




warnings.filterwarnings("error",message="Glyph .*missing.*")
mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':10,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False,'hatch.linewidth':.55})
def csvdata(s):return list(csv.reader((DATA/('图6-12'+s+'.csv')).open(encoding='utf-8-sig')))[1:]
a=csvdata('a');b=csvdata('b')
assert [sum(int(r[i])for r in a)for i in (1,2,3)]==[256,87,169]
assert [[int(v) for v in r[1:3]] for r in b]==[[0,15],[1,33]]
for bw in (False,):
 W,H=576,264
 f=plt.figure(figsize=(W/72,H/72),dpi=150)
 g=f.add_axes([0,0,1,1]);g.set(xlim=(0,W),ylim=(H,0));g.axis('off')
 ink='#171717'if bw else '#1c2929'
 line='#3e3e3e'if bw else '#314644'
 grid='#d4d4d4'if bw else '#c8d4d0'
 colors=['#bcbcbc','#eeeeee','#e5e5e5','#bebebe']if bw else ['#6fbdb9','#f9d286','#ea8a49','#6fbdb9']
 def put(x,y,s,size=10.2,align='center'):
  g.text(x,y,s,ha=align,va='center',color=ink,fontsize=size,fontfamily='Times New Roman'if s.isascii()else 'SimSun',zorder=6)
 def bar(x,y,w,h,k):
  if w>0:g.add_patch(Rectangle((x,y-h/2),w,h,facecolor=colors[k],edgecolor=line,hatch=['','///','...',''][k],lw=.64,zorder=3))
 put(153,13,'（a）同一城市门户下具体网址的重合情况',11.3)
 put(443,13,'（b）南京两所高校网页在回答中的出现情况',11.3)
 for x,c,v in [(32,0,'至少共用一个网址'),(172,1,'无共同网址'),(338,2,'开放式推荐'),(456,3,'指定城市评价')]:
  bar(x,36,15,9,c);put(x+20,36,v,10,'left')
 for l,step,ticks in [(37,1.83,[0,30,60,90]),(395,4.2,[0,10,20,30,40])]:
  for v in ticks:
   x=l+step*v
   g.plot([x,x],[68,222],color=grid if v else line,lw=.54,zorder=1)
   put(x,233,str(v),10)
  g.plot([l,l+step*ticks[-1]],[222,222],color=line,lw=.65)
 put(119,253,'回答配对数（对）',10.3)
 put(479,253,'回答数（份）',10.3)
 for j,w in enumerate(['共用','未共用','合计']):put(221+32*j,58,w,9.25)
 g.plot([210,298],[68,68],lw=.55,color=grid);g.plot([210,298],[222,222],lw=.55,color=grid)
 for i,(town,n,v,k,_) in enumerate(a):
  y=68+(i+.5)*154/6
  put(29,y,town,10.3,'right')
  bar(37,y,int(v)*1.83,15,0);bar(37+int(v)*1.83,y,int(k)*1.83,15,1)
  for j,s in enumerate([v,k,n]):put(221+32*j,y,s,10.6)
 for i,row in enumerate(b):
  y=68+(i+.5)*154/2
  put(384,y,['两所学院\n网站','两校主域及\n全部子域'][i],10.4,'right')
  if i:g.plot([315,565],[145]*2,color=grid,lw=.55,ls=(0,(2,3)))
  for j,vv in enumerate(row[1:3]):
   yy=y-11+j*22
   bar(395,yy,int(vv)*4.2,16,j+2)
   put(400+int(vv)*4.2,yy,vv,11,'left')
 g.plot([306]*2,[4,259],color=grid,lw=.66)
 f.canvas.draw()
 
 boxes=[]
 for t in g.texts:
  bb=t.get_window_extent(f.canvas.get_renderer())
  assert bb.x0>0 and bb.y0>0 and bb.x1<f.bbox.width and bb.y1<f.bbox.height,t.get_text()
  for p,q in boxes:assert not bb.overlaps(p),(q,t.get_text())
  boxes.append((bb,t.get_text()))
 name='r643fig'
 for ext in (['png','pdf','svg']if 'final' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
