"""Q4 初筛及语境排除。后续复核、修订结果保存在 q4_hits，统计检验读取该定稿。"""
import re, json
from pathlib import Path

cn='大连 沈阳 济南 上海 西安 杭州 哈尔滨 长春 成都 北京 厦门 南京 武汉 青岛 宁波 天津 广州 重庆 深圳'.split()
en="Dalian Shenyang Jinan Shanghai Xi'an Hangzhou Harbin Changchun Chengdu Beijing Xiamen Nanjing Wuhan Qingdao Ningbo Tianjin Guangzhou Chongqing Shenzhen".split()
town={**dict(zip(cn,cn)),**dict(zip([x.lower() for x in en],cn)),'xian':'西安','xi’an':'西安','xi-an':'西安'}
cityre=re.compile('|'.join(cn)+r'|(?<![a-z])(?:'+'|'.join(x for x in town if x.isascii() or '’' in x)+r')(?![a-z])',re.I)
boundary=re.compile(r'[\n。！？!?；;]+|(?<!\d)\.(?=\s|[A-Z][a-z])|(?<=\d)\.(?=\s+[A-Z])')
bad=re.compile(r"\b(?:nationally|nationwide|countrywide|china.wide|across china|throughout china|national (?:average|polic|level|figures|data)|china[’']s|if you|you should|please evaluate|check whether|look for|search results|i (?:cannot|could not|did not)|compared (?:with|to)|unlike|e\.g\.)|全国|中国的|如果你|建议查|请评估|搜索结果|无法核实|无从判断|相比|未找到|未检索|https?://",re.I)
claim=re.compile(r'\b(?:is|are|was|were|has|have|had|can|cannot|remain\w*|include\w*|offers?|faces?|operates?|hosts?|run[s]?|serves?|supports?|provides?|tends?|lack\w*|usually|often|typically|generally|strong|good|limited|high|low|poor|well|many|most|major|available|common|wide\w*|extensive|important|higher|lower|rare|easy|difficult|frequent|concentrated|no|not|more|less|[a-z]{4,}(?:ed|ing|ates|izes))\b|\d{2}|有|是|为|达|缺|设|供|较|多|少|完善|便|可|覆盖|建|位于|集中|形成|存在|强|提升|丰富|依托|配备|举办|依赖|推出|面临|普遍|明显|限制|风险|不足|难|均|高|低|便利|主要|包括|发达|规模',re.I)
# Only intentional morphological stems; other English keys have a right boundary.
stems=set('segregat separat connectiv discontinu fragment injur illumina harass symphon biennal cent disabilit peripher archaeolog consulat embass employ recruit manufactur commut registrat licens incubat subsid financ cowork co-work mentor bureaucr redevelop regenerat revitali repurpos underutil discriminat elder disab rehabilitat affordab surg neuro oncolog orthop laparoscop disparit touris gastronom inequal incinerat recycl delegat certif biomed biotech'.split())
def lex(a):
 p=[]
 for w in sorted(set(a.split(',')),key=lambda t:(-len(t),t)):
  s=re.escape(w).replace(r'\ ',r'[-‑–\s]+').replace(r'\-',r'[-‑–\s]')
  if w.isascii():
   if w=='surg':s=r'surg(?:ery|eon|eries|ical|ically)s?'
   elif w=='cent':s=r'cent(?:er|re)s?'
   elif w.split()[-1] in stems:s+=r'[a-z]*'
   else:s+=r'(?:s|es|ed|ing|al|ly)?'
   s=r'(?<![a-z0-9])'+s+r'(?![a-z0-9])'
  p.append(s)
 return re.compile('|'.join(p),re.I)
# Additional required evidence for a predicate implied by a concept name.
guards={
'末班地铁':'last|clos|end|stop|finish|cease|hours|until|末班|停运|结束|收车',
'电动车冲突|交叉口冲突|机动车混行':'conflict|danger|risk|hazard|mix|shar|interact|aggress|speed|safety|unsafe|crowd|碰|混|冲突|危险|风险|抢|快|挤|安全',
'违停占道':'block|obstruct|encroach|occup|illeg|intrud|in the lane|占道|堵|占用|违停|侵占',
'坡度制约|冰雪风险':'restrict|limit|challeng|danger|difficult|risk|hazard|slip|impact|reduc|affect|问题|难|风险|影响|危险|限制|湿滑',
'轨道延时':'metro|subway|rail|train|地铁|轨道','站内安检|站点照明|值守人员':'station|metro|subway|bus|platform|站|地铁|公交',
'美术展览':'exhib|gallery|biennal|展|美术馆','影视放映':'festival|screen|cinema|放映|电影节|影展',
'节假日集中':'peak|concentrat|busy|surge|cluster|高峰|集中|密集',
'登记服务':'regist|licen|注册|执照','语言要求':'require|need|fluency|fluent|proficien|barrier|constraint|essential|limit|要求|能力|门槛|障碍|需要',
'城市更新':'urban|district|neighbo|land|city|area|zone|site|build|park|城市|城镇|片区|街区|地块|区|园',
'全国参照':'local|municipal|compared|benchmark|reference|本地|全市|参考|参照',
'调查口径|在校生口径|缺少本地数据':'unemploy|jobless|employment rate|失业|就业率',
'工资差距':'gap|differ|dispar|less|lower|unequal|差|不平等|低于','招聘歧视':'discrimin|bias|unequal|prefer|歧视|偏见|不平等|偏好',
'外籍资格':'eligib|qualif|access|cover|availab|资格|享受|适用|获得|使用|覆盖',
'托育负担':'burden|pressure|cost|barrier|responsib|difficult|负担|压力|困难|成本|障碍',
'外语导引':'guid|sign|map|inform|tour|导|标识|地图','外围距离':'access|distance|far|travel|time|minute|hour|reach|long|距|远|交通|车程|分钟|小时|到达',
'接驳专线':'shuttle|bus|transport|专线|接驳','优良天数':'day|天|日','夜间管控':'control|regulat|restrict|ban|limit|enforce|管制|限制|规定|管理|禁止|监管',
'国际知名度':'brand|rank|reput|recogn|known|famous|visibil|influence|re[nw]own|profile|prominen|prestig|index|形象|品牌|著名|知名|声誉|排名|影响力|名气|闻名|指数',
'旅游品牌':'touris|visitor|travel|旅游|游客','教育声誉':'rank|reput|prestig|recogn|知名|声誉|排名',
'国际交通':'airport|flight|airline|port\\b|aviation|rail|train|shipping|maritime|cruise|cargo|机场|航|港|铁路|班列|邮轮|货运',
'目的地数|客运量|举办规模':'\\d|million|thousand|dozens|hundreds|数量|多个|万|百|数十',
'国际活动':'expo\\b|event|fair|exhibit|conference|congress|convention|forum|summit|championship|marathon|festival|活动|展览|博览|论坛|会议|峰会|赛事|节',
'青年培训':'youth|young|student|graduate|early.career|apprentice|青年|年轻|学生|毕业|学徒',
'企业合作':'partner|cooperat|joint|collaborat|industry.link|合作|联合|共建|校企',
'高级技能':'high.skill|advanced|speciali|expert|technical|industry|vocational|engineer|高技|高级|专业|技术|职业|工程师',
'语言培训':'language|mandarin|hsk|语言|汉语|中文培训',
'补贴资助':'grant|subsid|incentive|financial aid|补贴|奖励|资助',
}
def prepare(dic):
 axes={}
 for j,v in dic.items():
  key=v['subject']
  if key not in axes:axes[key]=(lex(key),[])
  parts=v['name'].split('·')
  rules=[re.compile(p,re.I) for names,p in guards.items() if set(parts)&set(names.split('|'))]
  axes[key][1].append((j,lex(v['aliases']),rules))
 return list(axes.values())
def code2(s,c,axes):
 out={};rank={};last=None;i=0
 for b in list(boundary.finditer(s))+[None]:
  l=i;r=i=b.end() if b else len(s)
  while l<r and s[l].isspace():l+=1
  v=s[l:r];towns={town[m.group().lower()] for m in cityre.finditer(v)}
  if towns:last=l if towns=={c} else None
  if bad.search(v):last=None;continue
  if last is None or r-last>760 or l-last>480 or not 22<=len(v)<=530 or v.rstrip().endswith((':','：','?','？')) or not claim.search(v):continue
  for topic,tests in axes:
   tags=list(topic.finditer(v))
   if not tags:continue
   for j,attr,rules in tests:
    for x in attr.finditer(v):
     for y in tags:
      a=min(x.start(),y.start());e=max(x.end(),y.end())
      gap=max(x.start(),y.start())-min(x.end(),y.end())
      if gap>56 or gap<0 and x.span()!=y.span() and not (x.start()<=y.start() and x.end()>=y.end()):continue
      if gap<0 and not re.search(r'pm2|recycl|master|phd|doctoral|硕士|博士|自行车道|夜班公交|夜间公交|回收利用|细颗粒|高技能|高级技能|民族节|艺术节|专科医院|口袋公园|bike lane|night bus|police |high.skilled|world heritage|food waste|ethnic festival|国际门诊',x.group(),re.I):continue
      if re.search(r'[,，]\s*(?:but|while|whereas|although|但|而)|[|。；]|\t',v[a:e],re.I):continue
      if any(not rule.search(v) for rule in rules):continue
      z=(int(l!=last),max(gap,0),r-l,l)
      if j not in rank or z<rank[j]:rank[j]=z;out[j]=[last,l,r]
 return out


def candidates(text, city, dimension):
    path = Path(__file__).resolve().parents[1]/"03_representation/02_distinctiveness/coding/concept_rules.json"
    bag = json.loads(path.read_text(encoding="utf-8"))
    axes = prepare({k:v for k,v in bag.items() if k.startswith(dimension+"-")})
    return code2(text, city, axes)
