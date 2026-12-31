from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.2.2"

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import sys,warnings,csv




warnings.filterwarnings('error',message='Glyph .*missing.*')
data=list(csv.reader(open(DATA/'图6-5.csv',encoding='utf-8-sig')))[1:]
assert [(r[0],int(r[1]),r[2]) for r in data] == [(t,n,k) for t,n in [('整体推荐',41),('具体需求推荐',295)] for k in ('前五位','第六位及以后','未入选')]
for bw in (False,):
 ink='#181818' if bw else '#182c2b'
 rule='#555555' if bw else '#476360'
 grid='#d4d4d4' if bw else '#cbd8d6'
 mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':10,'text.color':ink,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False,'axes.unicode_minus':False})
 f=plt.figure(figsize=(7.28,3.15));g=f.add_axes([0,0,1,1]);g.axis('off')
 g.set_xlim(0,524.16);g.set_ylim(226.8,0)
 def text(x,y,s,size=10,**kw):
  return g.text(x,y,s,va='center',ha=kw.pop('ha','center'),size=size,fontfamily='Times New Roman'if s.isascii()else 'SimSun',color=ink,**kw)
 def mark(x,y,i):
  fills=['white',ink]if bw else ['#6fbdb9','#c72d47']
  g.plot([x],[y],marker=['o','D'][i],markersize=[7.1,6.3][i],markeredgewidth=.95,markeredgecolor=ink if bw else ['#245c58','#882137'][i],markerfacecolor=fills[i],linestyle='none',zorder=4)
 for i,x in enumerate([145,273]):
  mark(x,13,i);text(x+10,13,data[i*3][0]+'（'+data[i*3][1]+'份）',10.3,ha='left')
 for j,x in enumerate([75,311]):
  w=202;step=10
  text(x+w/2,39,['（a）共用站点的平均占比（%）','（b）共用网页的平均占比（%）'][j],10.8)
  for a in range(6):
   pos=x+w*a/5
   g.plot([pos]*2,[55,195],color=grid if a else rule,linewidth=.55)
   text(pos,207,str(a*step),10.5)
  for y in [101.5,148.5]:
   g.plot([x,x+w],[y]*2,color=grid,lw=.52,dashes=(3,3))
  g.plot([x,x+w],[195]*2,color=rule,lw=.75)
  for h,y in enumerate([78,125,172]):
   if not j:text(x-8,y,data[h][2],10,ha='right')
   for i in range(2):
    v=100*float(data[i*3+h][4+j])
    xx=x+w*v/(step*5);yy=y+(-9 if i==0 else 9)
    mark(xx,yy,i)
    align='right'if v>step*4.1 else 'left'
    text(xx+(-7 if align=='right' else 7),yy,f'{v:.2f}',10.8,ha=align,bbox=dict(facecolor='white',edgecolor='none',pad=.15))
 f.canvas.draw()
 boxes=[]
 for t in g.texts:
  b=t.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,t.get_text()
  for k,m in boxes:assert not b.overlaps(k),(m,t.get_text())
  boxes.append((b,t.get_text()))
 name='图6-5'+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'export' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
