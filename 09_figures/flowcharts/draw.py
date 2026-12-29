from pathlib import Path
import sys, json,re,math,warnings
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,Polygon
from matplotlib.font_manager import FontProperties as FP
from matplotlib.textpath import TextToPath
from matplotlib.lines import Line2D
from xml.etree import ElementTree as ET
warnings.filterwarnings("error",message="Glyph.*")
mpl.rcParams.update({'svg.fonttype':'path','pdf.fonttype':42,'axes.unicode_minus':False})
d=Path(__file__).resolve().parent
raw=json.loads((d/'captions.json').read_text('utf8'))
W=146/25.4*72;C=W/2
for folder in ['PNG','SVG','校对']:(d.parent/folder).mkdir(exist_ok=True)
mx=ET.Element('mxfile',host='app.diagrams.net')
def init(num):
 global n,nodes,edges,boxes,texts,lines,bottom,lab,root,draw,check
 n=num;src=raw[n]['src']
 nodes=dict(re.findall(r'([A-Z])[\[{]"([^"]+)"',src))
 edges=re.findall(r'^([A-Z])[^\n]*?-->\s*(?:\|([^|]+)\| )?([A-Z])',src,re.M)
 boxes={};texts=[];lines=[];bottom=3;lab=[];check=[]
 root=ET.SubElement(ET.SubElement(ET.SubElement(mx,'diagram',name='图'+n),'mxGraphModel',grid='0',page='0'),'root')
 ET.SubElement(root,'mxCell',id='0');ET.SubElement(root,'mxCell',id='1',parent='0')
def node(k,s=None,x=C,w=348,h=None,y=None,kind=0,big=11.5,fs=10.5):
 global bottom
 if s is None:s=nodes[k]
 if y is None:y=bottom
 if k in nodes:
  assert re.sub(r'\s|\*','',s)==re.sub(r'\s','',nodes[k]),(k,s,nodes[k])
 ss=s.split('\n');sizes=[big if a.startswith('*') else fs for a in ss]
 delta=[x+4.0 for x in sizes]
 h=h or sum(delta)+11
 boxes[k]=(x,w,y,h,kind)
 top=y+(h-sum(delta))/2
 for a,z,dy in zip(ss,sizes,delta):
  b=a.startswith('*');a=a.lstrip('*')
  texts.append((x,top+dy/2,a,z,b,w-8,k))
  top+=dy
 bottom=max(bottom,y+h)
def row(keys,vals=None,gap=17,width=404,center=C,sep=12,h=None,kind=0,fs=10.5,big=11.5):
 global bottom
 vals=vals or [nodes[k] for k in keys]
 assert len(vals)==len(keys)
 y=bottom+gap if bottom>3 else 3
 h=h or max(sum((big if a.startswith('*') else fs)+4 for a in s.split('\n'))for s in vals)+11
 w=(width-sep*(len(keys)-1))/len(keys)
 for i,(k,s)in enumerate(zip(keys,vals)):
  node(k,s,center-width/2+w/2+i*(w+sep),w,h,y,kind,big,fs)
def single(k,s=None,**kw):row(k,[s or nodes[k]],width=kw.pop('width',352),**kw)
def pos(k,side='b',off=0):
 x,w,y,h,t=boxes[k]
 return {'b':(x+off,y+h),'t':(x+off,y),'l':(x-w/2,y+h/2+off),'r':(x+w/2,y+h/2+off)}[side]
def path(*pts,arrow=True,dash=False):
 lines.append((pts,arrow,dash))
def link(a,b,off=0,off2=0,bend=.5,dash=False):
 x,y=pos(a,'b',off);u,v=pos(b,'t',off2);h=y+(v-y)*bend
 assert v-y>=7,(n,a,b,v-y)
 if abs(u-x)<.01:path((x,y),(u,v),dash=dash)
 else:path((x,y),(x,h),(u,h),(u,v),dash=dash)
 check.append((a,b))
def chain(s):
 for i,j in zip(s,s[1:]):link(i,j)
def fork(a,bs,bend=.42):
 for b in bs:link(a,b,bend=bend)
def join(aa,b):
 a0=max(pos(a)[1]for a in aa);v=pos(b,'t')[1];j=(a0+v)*.5
 for a in aa:link(a,b,bend=(j-pos(a)[1])/(v-pos(a)[1]))
def cap(x,y,s,z=10.5):
 lab.append(s);texts.append((x,y,s,z,False,402,'@'))
def tags(aa,s):
 for k,t in zip(aa,s):
  x,y=pos(k,'t');cap(x,y-12,t)
def autolink():
 for a,t,b in edges:
  if (a,b) not in check:link(a,b)
def cell(x,y,w,h,txt,style):
 a=ET.SubElement(root,'mxCell',id=str(len(root)),vertex='1',parent='1',value=txt,style=style)
 ET.SubElement(a,'mxGeometry',{'as':'geometry','x':str(x*4/3),'y':str(y*4/3),'width':str(w*4/3),'height':str(h*4/3)})
def render():
 if nodes:
  assert set(nodes)==set(boxes),(n,nodes.keys(),boxes.keys())
  assert sorted(check)==sorted((a,b)for a,t,b in edges),(n,edges,check)
  assert sorted(lab)==sorted(t for a,t,b in edges if t),(n,lab)
 if len(sys.argv)>1 and n not in sys.argv:return
 H=bottom+3
 fig=plt.figure(figsize=(W/72,H/72),dpi=144,facecolor='white')
 ax=fig.add_axes([0,0,1,1],xlim=(0,W),ylim=(H,0));ax.set_axis_off()
 for pts,arr,ds in lines:
  col='#777777' if ds else '#484848'
  p=list(pts)
  if arr:
   x,y=p[-1];u,v=p[-2];a=math.atan2(y-v,x-u);dx,dy=math.cos(a),math.sin(a)
   p[-1]=(x-4*dx,y-4*dy)
   ax.add_patch(Polygon([(x-.45*dx,y-.45*dy),(x-5*dx+2*dy,y-5*dy-2*dx),(x-5*dx-2*dy,y-5*dy+2*dx)],fc=col,ec='none'))
  ax.add_line(Line2D(*zip(*p),color=col,lw=.57,ls=(0,(3.5,2.6))if ds else '-',solid_capstyle='butt',solid_joinstyle='round'))
  a=ET.SubElement(root,'mxCell',id=str(len(root)),edge='1',parent='1',style='endArrow='+('block' if arr else 'none')+';endSize=5;strokeWidth=0.8;strokeColor='+col+';dashed='+str(int(ds))+';')
  g=ET.SubElement(a,'mxGeometry',{'as':'geometry','relative':'1'})
  for point,tag in [(pts[0],'sourcePoint'),(pts[-1],'targetPoint')]:ET.SubElement(g,'mxPoint',{'as':tag,'x':str(point[0]*4/3),'y':str(point[1]*4/3)})
  if len(pts)>2:
   ar=ET.SubElement(g,'Array',{'as':'points'})
   for x,y in pts[1:-1]:ET.SubElement(ar,'mxPoint',x=str(x*4/3),y=str(y*4/3))
 for k,(x,w,y,h,t) in boxes.items():
  fc=['#ffffff','#f3f3f3','#fafafa','#ffffff'][t];ec=['#797979','#515151','#666666','none'][t]
  ax.add_patch(FancyBboxPatch((x-w/2,y),w,h,boxstyle='round,pad=0,rounding_size=3.5',facecolor=fc,edgecolor=ec,lw=.52,zorder=3))
  cell(x-w/2,y,w,h,'','rounded=1;absoluteArcSize=1;arcSize=9;strokeWidth=0.7;strokeColor='+ec+';fillColor='+fc+';')
 objs=[]
 for x,y,s,z,b,lim,k in texts:
  prop=FP(fname='C:/Windows/Fonts/'+('msyhbd.ttc' if b else 'simsun.ttc'),size=z)
  a=ax.text(x,y,s,ha='center',va='center',fontproperties=prop,color='#151515',zorder=6,bbox={'ec':'none','fc':'white','pad':1.6}if k=='@' else None)
  objs.append((a,lim,k))
 fig.canvas.draw()
 for a,lim,k in objs:
  e=a.get_window_extent();width=e.width/2;x,y=a.get_position();fs=a.get_fontsize()
  if width>lim or x-width/2<0 or x+width/2>W:print('WIDE',n,k,a.get_text(),round(width,1),round(lim,1),flush=True)
  z=width+5;h=fs+3.6
  cell(x-z/2,y-h/2,z,h,a.get_text(),'text;align=center;verticalAlign=middle;whiteSpace=nowrap;spacing=0;strokeColor=none;fillColor='+('#ffffff' if k=='@' else 'none')+';fontColor=#151515;fontFamily='+('Microsoft YaHei;fontStyle=1' if 'msyh' in a.get_fontproperties().get_file() else 'SimSun')+';fontSize='+str(round(fs*4/3,2))+';')
 for folder,ext,dpi in [('校对','png',135),('PNG','png',600),('SVG','svg',600)]:
  fig.savefig(d.parent/folder/('图'+n+'.'+ext),dpi=dpi,facecolor='white')
 plt.close(fig)
 print(n,len(boxes),round(H*25.4/72,1),'mm',flush=True)
init('1-1')
def main(k,t,**kw):single(k,t,center=196,width=kw.pop('width',374),**kw)
main('a','*理论依据与评价框架\n城市国际传播评价　　生成式推荐　　国际人才的城市信息需求',kind=1)
main('b','*研究设计与数据采集\n19 座城市　　4 种系统　　12 种受众条件　　9 个维度')
main('c','2,400 个标准化问题　　19,200 份首轮回答及其信源',kind=3,h=21,gap=12,width=270)
row('de',['*开放式推荐（960 份）\nQ1 整体推荐　Q2 分维度推荐\n生成式可见性　　生成式推荐性','*指定城市评价（18,240 份）\nQ3 整体评价　Q4 分维度评价\n生成式表征性　　来源支撑性'],gap=19,width=384,center=196,kind=2,h=67)
main('f','*内容分析与指标测量\n内容编码与信度检验　　4 项一级指标　　12 项二级指标',gap=20)
main('g','*城市综合评价与排名分析\n极差标准化　　熵权赋权　　线性加总　　稳健性检验')
main('h','*城市表现比较与原始材料分析\n结构性差异　　推荐机会　　信源与信息重组　　跨文化适配')
main('i','*城市国际传播对策建议\n传播监测　　议题布局　　信源建设　　跨文化表达　　核验反馈')
main('j','*研究结论与展望',kind=1,width=202,h=29)
chain('abc');fork('c','de');join('de','f');chain('fghij')
x,y=pos('c','r');u,v=pos('h','r')
path((x,y),(404,y),(404,v),(u,v),dash=True)
cap(404,(y+v)/2,'\n'.join('回查原始回答与信源'))
render()


def head(k='A',**kw):single(k,'*'+nodes[k],kind=1,**kw)
def end(k,**kw):single(k,'*'+nodes[k],kind=1,**kw)
def merge50(a,b,c):
 x,y=pos(c,'t')
 for k,dx in [(a,-92),(b,92)]:
  link(k,c,off2=dx,bend=.22)
  cap(x+dx,y-13,'50%')
init('4-1')
head();single('B')
row('CD',kind=2,gap=22);single('E',gap=22)
row('FG',gap=22);row('HI',['*'+nodes[k] for k in 'HI'],kind=1)
autolink();render()
init('4-2')
row('AB',['*'+nodes[k]for k in 'AB'],kind=1)
row('CD')
row('EG',['九个维度入选率的算术平均值','*分维度生成式提及率'],center=257,width=303,gap=30)
single('F','*整体生成式提及率',kind=1,center=145,width=260,gap=36)
chain('AC');chain('BD');fork('D','EG')
for k,off in [('C',-87),('E',33.25)]:link(k,'F',off2=off,bend=.2);cap(145+off,pos('F','t')[1]-14,'50%')
render()
init('4-4')
head();row('BC',gap=22);single('D',gap=22);single('E','*两路标签一致？',kind=2,width=148)
row('FG',gap=36);tags('FG',['是','否'])
join('BC','D');fork('E','FG',.24)
single('H',gap=22);single('I');end('J',width=380)
autolink();render()
init('4-5')
row('AE',['*'+nodes[k] for k in 'AE'],kind=1,big=11)
row('BF');row('CG')
row('DH',['以 3,330 个词项分别识别两批回答','在本维度内核对概念表述与主题关系'])
single('I',gap=22);single('J');end('K')
autolink();render()
init('4-6')
head();single('B');single('C');single('D',kind=2)
row('EF',['*Q3 取两批交集\n（404 个城市与词项组合）','*Q4 逐维筛选\n（272 个城市与概念组合）'],gap=22)
row('GH',['各城词项数除以 32，再乘 100','各城概念数除以本维最高数，再乘 100'])
single('I',center=C+104,width=196)
end('J',gap=36)
merge50('G','I','J');autolink();render()
init('4-7')
head();single('B');row('CD',gap=20);single('E',gap=20);single('F');single('G','*比较两项初评的绝对分差',kind=2)
row('HIJ',['保留原分\n（419,786）','取均值\n（295,117）','GLM-5.3 独立补评\n（137,442）'],gap=37)
tags('HIJ',['同分','相差 1 分','相差至少 2 分']);fork('G','HIJ',.22)
single('K',center=295,width=222)
row('LM',['取最接近两项的均值\n（105,501）','取三项中位数\n（31,941）'],width=234,center=295,gap=36,sep=8)
tags('LM',['最小分差唯一','最小分差并列']);fork('K','LM',.22)
end('N',gap=25,width=386)
for k,x in zip('HILM',[68.6,126,234.5,355.5]):
 if k in 'HI':link(k,'N',off2=(pos(k)[0] if k=='H' else x)-C,bend=.077)
 else:link(k,'N',off2=pos(k)[0]-C)
autolink();render()
init('4-8')
head();row('BC',gap=22);single('D',gap=22)
row('EF',['正向语气词占总词数的百分比\n（tone_pos）','负向语气词占总词数的百分比\n（tone_neg）'],gap=22)
single('G',kind=2,gap=22);row('HI',gap=21);single('J',center=C+104,width=196);end('K',gap=35)
merge50('H','J','K');autolink();render()
init('4-9')
head();single('B');row('CD',gap=22);single('E',gap=22)
row('FG',gap=39,kind=2);tags('FG',['标签一致且双方均非低置信度','标签不同或任一方为低置信度'])
fork('E','FG',.24)
single('H','各批次抽查约 5%，\n仅作质量检查',width=118,center=66,gap=23)
node('I','*确定计分标签',x=257,w=216,h=40,y=boxes['H'][2],kind=2)
link('F','H',off=-37,dash=True);link('F','I',off=37,off2=-49);link('G','I',off2=54)
row('JK',gap=23);single('L','*'+nodes['L'],gap=22,kind=1)
autolink();render()
init('4-12')
head();single('B');single('C');single('D','*'+nodes['D'],kind=2)
row('EFG',['*来源权威性：\n发布主体可赋档','*来源多样性：\n发布主体可分类','*来源时新性：\n内容具有时间敏感性\n且日期可核实'],gap=23,sep=9,kind=2)
row('HIJ',['按裁定或保留的\n暂定档位赋分','计算各类主体\n所占份额','按资料年龄计算\n时新性得分'],sep=9)
row('KLM',sep=9);single('N',gap=22);single('O')
single('P','*来源权威性和来源时新性取加权均值，来源多样性按汇总份额计算',kind=1,width=393,big=11)
autolink();render()
init('4-14')
head();single('B');single('C');single('D');single('E');single('F',kind=2);single('G',kind=2);end('H',width=390,big=11)
autolink();render()
init('4-15')
head(width=390)
row('BC',['12 项指标按全局权重加权求和','按一级指标分组，\n分别按组内权重加权求和'],gap=23)
row('DE',['*综合得分\n（加权值 × 100）','*四项分项得分\n（各组加权值 × 100）'],kind=2)
row('FG',gap=21);single('H','分项贡献值 = 分项得分 × 相应一级指标权重\n*综合得分 = 四项贡献值之和',width=348,gap=25,kind=1)
for k,dx in [('D',-1),('E',1)]:
 x,y=pos(k);u,v=pos('H','t')
 path((x-42*dx,y),(x-42*dx,y+10),(u,y+10),(u,v))
 check.append((k,'H'))
autolink();render()



init('6-10')
row('ABC',['*生成式系统\n平台、版本与运行设置','*提问内容\n综合提问与具体议题','*受众情境\n通用或指定来源国'],kind=1,sep=9)
single('D','*按同一需求配对提问，分别开启独立会话\n保留提问原文、运行条件、回答全文及所列链接',gap=23)
row('EF',['*开放式推荐\n记录名单范围、入选情况与位次\n摘录城市间的比较理由','*指定城市评价\n识别城市特色、受益人群与适用条件\n核对具体陈述与所引资料'],kind=2,gap=23,h=66)
single('G','*按系统和受众情境比较，复测异常变化\n核对版本和名单长度，区分同题波动与反复出现的差异',gap=23)
single('H','*形成待核查事项清单\n列明问题情境、原文依据、承办单位与复查事项',kind=1)
join('ABC','D');fork('D','EF');join('EF','G');link('G','H');render()
init('6-11')
row('ABC',['*人才咨询\n当事人要作何选择\n哪些条件会改变决定','*生成式回答\n系统给出哪些理由\n哪些问题仍未回答','*本地资料\n现有服务覆盖哪些人\n哪些条件有据可查'],kind=1,sep=9,h=64)
single('D','*围绕同一信息需求核实信息缺口\n对照当事人需要的条件、回答中的说明与当地实际供给',gap=23)
row('EFG',['*需求尚未证实\n了解当事人的顾虑\n再决定是否立题','*已有服务缺少说明\n按决策期限和影响\n选定议题并编写样稿','*服务确有限制\n说明现有服务范围\n将需求转交业务部门'],kind=2,gap=23,sep=9,h=64)
single('H','*请目标读者带着原问题查阅样稿\n能否比较备选方案、判断适用条件并查到具体办理方式',kind=1,gap=23)
join('ABC','D');fork('D','EFG');join('EFG','H');render()
init('6-13')
single('A','*两份回答均提及陕西历史博物馆、护照和微信',width=402,kind=1)
row('BC',['*面向马来西亚人才的回答','*面向巴西人才的回答'],gap=20,kind=3)
fork('A','BC')
y=bottom+6
for x,k,t,dy in [(26,'D','护照',0),(26,'E','微信',53),(237,'F','护照',0),(237,'G','微信',53)]:
 node(k,t,x=x,w=39,h=26,y=y+dy+8,kind=2)
node('H','*陕西历史博物馆\n可使用护照\n通过微信预约门票',x=137,w=126,h=95,y=y)
node('I','*西安碑林博物馆\n可用护照预约、入馆',x=342,w=130,h=42,y=y,big=11)
node('J',"*LoveXi'an 微信小程序\n提供就医、住房等信息",x=342,w=130,h=42,y=y+53,big=11)
for k in 'DE':
 x,v=pos(k,'r');u,z=pos('H','l')
 path((x,v),(59,v),(59,z),(u,z))
for k,t in [('F','I'),('G','J')]:path(pos(k,'r'),pos(t,'l'))
row('KL',['*同一句话交代证件和预约渠道\n可辨认陕西历史博物馆的预约方式','*两项说明分别指向不同服务\n无法据此确定陕西历史博物馆的\n预约方式'],gap=20,kind=1,big=11)
link('H','K',off=pos('K','t')[0]-137);link('J','L',off=pos('L','t')[0]-342)
render()
init('6-14')
row('AB',['*监测发现的具体疑点','*国际人才提交的反馈'],width=348,kind=1)
single('C','*逐条核对回答与原始资料\n核对回答生成时的资料版本、数值、统计对象与适用条件',gap=22)
row('DEF',['*有依据支持\n记录证据及适用范围\n保留原有表述，\n归档备查','*确认存在偏差\n定位偏差出现的环节\n确定需要修订或\n反馈的内容','*依据不足或相互冲突\n补查资料或请主管部门\n确认，取得新证据后\n重新核验'],gap=24,kind=2,width=384,sep=8,big=11,h=78)
row('GH',['*城市发布的资料有误或已失效\n业务部门修订原始资料及外语版本\n标明适用时间，通知相关转载方','*原始资料准确，回答转述有误\n传播部门向平台提交原句与原始依据\n说明差异，附上建议更正的表述'],gap=24,width=384,big=11,h=65)
single('I','*按原提问条件复查，另用相近问法检查\n区分准确转述、原偏差重现、新偏差、未再提及及依据变化',gap=24)
single('J','*告知处理结果，更新问题清单，未解决事项继续跟进',kind=1)
join('AB','C');fork('C','DEF');fork('E','GH');join('GH','I');link('I','J')
for a,b,side,x in [('J','A','l',4),('F','C','r',W-4)]:
 p=pos(a,side);t=pos(b,side);path(p,(x,p[1]),(x,t[1]),t,dash=True)
render()
if len(sys.argv)==1:ET.ElementTree(mx).write(d.parent/'全套流程图.drawio',encoding='utf-8',xml_declaration=True)
