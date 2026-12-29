from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/"08_discussion/6.2.1"
import csv,sys,warnings
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
import numpy as np





warnings.filterwarnings('error',message='Glyph .*missing.*')
rows=list(csv.reader(open(DATA/'图6-4.csv',encoding='utf-8-sig')))
v=np.array([r[1:]for r in rows[1:-1]],int)
assert v.shape==(9,10) and v.max()==24 and sum(map(int,rows[-1][1:]))==727
for bw in (False,):
 ink='#171717'if bw else '#132826'
 rule='#505050' if bw else '#395350'
 mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':10,'text.color':ink,'axes.grid':False,'pdf.fonttype':42,'svg.fonttype':'path','savefig.bbox':None,'figure.autolayout':False,'axes.unicode_minus':False})
 palette=['#ffffff','#eee','#d2d2d2','#b5b5b5','#989898'] if bw else ['#ffffff','#f9f6df','#ede29f','#b4cda5','#6fbdb9']
 cm=LinearSegmentedColormap.from_list('count',list(zip([0,.10,.32,.60,1],palette)),N=256)
 f=plt.figure(figsize=(7.28,5.0))
 g=f.add_axes([0,0,1,1]);g.axis('off')
 g.set_xlim(0,524.16);g.set_ylim(360,0)
 def txt(x,y,v,size=10,**kw):
  v=str(v)
  return g.text(x,y,v,va='center',ha=kw.pop('ha','center'),size=size,fontfamily='Times New Roman'if v.isascii()else 'SimSun',color=ink,**kw)
 def line(y,lw=.62,cl=rule):
  g.plot([5,519],[y,y],color=cl,lw=lw)
 left=145;w=37.4
 txt(7,15,'列出该站点的回答数（份）',9.7,ha='left')
 for i in range(192):g.add_patch(Rectangle((143+i,10),1.06,8,fc=cm((i+.5)/192),ec='none'))
 g.add_patch(Rectangle((143,10),192,8,ec='#808080',fc='none',lw=.35))
 txt(135,14.5,'0');txt(346,14.5,'24')
 
 txt(390,14.8,'下划线标示各列最高值',9.6,ha='left')
 line(28,.98)
 txt(75,39,'信源站点')
 for j,q in enumerate(rows[0][1:]):txt(left+(j+.5)*w,39,q,9.2 if len(q)<4 else 8.6)
 line(50)
 labels=['上海市政府英文门户','深圳市政府网站','维基百科英文版','来华医疗服务网站','中国旅游信息网站','交通与发展政策研究所','生态环境部网站','北京市人民政府外事办公室','留学资讯网站']
 for i,r in enumerate(rows[1:-1]):
  y=50+31*i
  txt(8,y+9.5,labels[i],9.7,ha='left');txt(8,y+21.5,r[0],9,ha='left')
  for j,b in enumerate(v[i]):
   x=left+(j+.5)*w
   g.add_patch(Rectangle((x-w/2,y),w,31,fc=cm(b/24),ec='white',lw=.6))
   hi=b==max(v[:,j])
   txt(x,y+15.3,b,10.8,weight='bold' if hi else 'normal')
   if hi:g.plot([x-7,x+7],[y+22]*2,lw=.84,color=ink)
  if i<8:line(y+31,.32,'#d1d1d1')
 for j in range(2,10):g.plot([left+j*w]*2,[50,329],lw=.26,color='#d0d0d0')
 g.add_patch(Rectangle((5,329),514,23,fc='#eee'if bw else '#edf5f3',ec='none'))
 line(329,.75);line(352,1.05)
 for x in [left,left+w]:g.plot([x,x],[28,352],color=rule,lw=.54)
 txt(7,341,'有链接的回答数（份）',9.5,ha='left')
 for j,n in enumerate(rows[-1][1:]):txt(left+(j+.5)*w,340.5,n,10.4)
 f.canvas.draw()
 
 boxes=[]
 for v0 in g.texts:
  b=v0.get_window_extent(f.canvas.get_renderer())
  assert b.x0>0 and b.y0>0 and b.x1<f.bbox.width and b.y1<f.bbox.height,v0.get_text()
  for k,m in boxes:assert not b.overlaps(k),(m,v0.get_text())
  boxes.append((b,v0.get_text()))
 name='r621fig'+('_print'if bw else '')
 for ext in (['png','pdf','svg'] if 'final' in sys.argv else ['png']):f.savefig(name+'.'+ext,dpi=600,facecolor='white')
 plt.close(f)
